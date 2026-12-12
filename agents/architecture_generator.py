import os
import json
import re

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, ValidationError

from agents.solution_designer import SolutionDesign

load_dotenv()


# --------------------------------------------------
# 1. PYDANTIC MODELS
# --------------------------------------------------

class ArchitectureComponent(BaseModel):
    name: str
    responsibility: str
    technology_options: list[str]
    inputs: list[str]
    outputs: list[str]


class ArchitectureConnection(BaseModel):
    source: str
    target: str
    data_flow: str


class ArchitectureDesign(BaseModel):
    architecture_overview: str
    components: list[ArchitectureComponent]
    connections: list[ArchitectureConnection]
    data_flow_steps: list[str]
    security_considerations: list[str]
    mermaid_diagram: str
    design_assumptions: list[str]
    unresolved_dependencies: list[str]


def clean_json_response(response_text):
    """Remove markdown fences and common JSON formatting mistakes."""
    text = str(response_text or "").strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)

    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("No JSON object found in Gemini response.")

    text = text[start:end + 1]
    text = re.sub(r",\s*([}\]])", r"\1", text)
    return text


def _mermaid_label(value):
    """Make a short, single-line label safe for a Mermaid node."""
    label = re.sub(r"\s+", " ", str(value or "")).strip()
    label = label.replace('"', "'")
    label = label.replace("`", "'")
    label = label.replace("[", "(").replace("]", ")")
    label = label.replace("{", "(").replace("}", ")")
    label = label.replace("|", " / ")
    return label[:90] or "Unnamed component"


def build_mermaid_diagram(components, connections):
    """Build Mermaid syntax from validated architecture data, not model syntax."""
    if not components:
        return 'flowchart TD\n    N0["Architecture components not provided"]'

    lines = ["flowchart TD"]
    name_to_id = {}

    for index, component in enumerate(components):
        node_id = f"N{index}"
        name = component.name if hasattr(component, "name") else component.get("name", "")
        name_to_id[str(name).strip().casefold()] = node_id
        lines.append(f'    {node_id}["{_mermaid_label(name)}"]')

    for connection in connections or []:
        if hasattr(connection, "source"):
            source = connection.source
            target = connection.target
        else:
            source = connection.get("source", "")
            target = connection.get("target", "")

        source_id = name_to_id.get(str(source).strip().casefold())
        target_id = name_to_id.get(str(target).strip().casefold())

        if source_id and target_id and source_id != target_id:
            lines.append(f"    {source_id} --> {target_id}")

    # If the model supplied no usable connections, show a simple ordered flow.
    if len(lines) == len(components) + 1 and len(components) > 1:
        for index in range(len(components) - 1):
            lines.append(f"    N{index} --> N{index + 1}")

    return "\n".join(lines)


# --------------------------------------------------
# 2. ARCHITECTURE GENERATOR AGENT
# --------------------------------------------------

class ArchitectureGenerator:

    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY is missing. Check your .env file."
            )

        self.model = os.getenv(
            "GEMINI_MODEL",
            "gemini-3.5-flash-lite"
        )
        self.client = genai.Client(api_key=api_key)

    def get_system_prompt(self):
        return """
You are a senior AI Solutions Architect.
Create a practical architecture from the supplied solution design.

Rules:
- Design an implementation-oriented architecture, not a generic list of systems.
- Derive the architecture from the actual business capabilities and workflows
  in the supplied solution design. Do not reuse a fixed component checklist.
- Separate logical responsibilities clearly. Depending on the project, consider
  user interfaces, application/business logic, identity and access, data storage,
  domain modules, external integrations, notifications, reporting and operations.
- Represent important capabilities as components when they have distinct
  responsibilities or interfaces. For example, include inventory management,
  order management, delivery management, payment handling, notifications or
  analytics only when the requirements call for them.
- Do not omit a required capability merely because it could live inside a
  monolith. Show it as a logical module where that makes its responsibility
  and interactions clearer.
- Do not split every module into a separately deployed service. Recommend a
  modular monolith for a small or early-stage system unless scale, team,
  deployment or reliability needs justify distributed services.
- Choose a sensible level of detail: usually 5-10 logical components for a
  multi-feature business application, fewer for a genuinely simple solution,
  and more only when justified by distinct requirements.
- For every component, explain its concrete responsibility, technology options,
  inputs and outputs using project-specific terms.
- Show meaningful, directional connections. Explain the data, event, API call
  or status change exchanged on each connection. Component names in
  connections must exactly match component names.
- Describe end-to-end workflows in order, including validation, persistence,
  external responses, status updates and notifications where relevant.
- Explain important failure paths: timeouts, rejected payments, unavailable
  integrations, failed synchronization, duplicate events and retry exhaustion.
  Include safe fallback, reconciliation or human intervention where appropriate.
- Identify external systems and trust boundaries, especially payment,
  identity, messaging, maps, delivery and legacy integrations.
- Treat technology choices as options, not confirmed client infrastructure.
- Do not invent APIs, credentials, databases, vendors or existing systems.
- Clearly label assumptions and unresolved dependencies instead of presenting
  them as confirmed facts.
- Include practical security controls such as authentication, authorization,
  least privilege, encryption, secret management, input validation and audit
  logging where relevant.
- Include operational design where relevant: structured logs, monitoring,
  alerts, backups, restore testing, health checks and recovery procedures.
- Keep descriptions concise but specific enough that a developer can understand
  what each component does and how the system works.
- Return valid JSON only, using exactly the requested fields.
- The mermaid_diagram field can contain a simple flowchart, but it will
  be regenerated from the validated components and connections.
"""

    def generate_architecture(self, solution_design: SolutionDesign):
        try:
            solution_json = solution_design.model_dump_json()

            prompt = f"""
Create a practical technical architecture from this solution design.

SOLUTION DESIGN:
{solution_json}

Return one JSON object with exactly these fields:

{{
  "architecture_overview": "string",
  "components": [
    {{
      "name": "string",
      "responsibility": "string",
      "technology_options": ["string"],
      "inputs": ["string"],
      "outputs": ["string"]
    }}
  ],
  "connections": [
    {{
      "source": "exact component name",
      "target": "exact component name",
      "data_flow": "string"
    }}
  ],
  "data_flow_steps": ["string"],
  "security_considerations": ["string"],
  "mermaid_diagram": "flowchart TD",
  "design_assumptions": ["string"],
  "unresolved_dependencies": ["string"]
}}

Architecture quality requirements:
- Derive components from this project's features and business workflows. Do
  not force a predetermined architecture or include irrelevant components.
- Use a suitable number of logical components: generally 5-10 for a
  multi-feature application, fewer for a simple solution, and more only when
  justified by distinct responsibilities.
- Check that every major functional requirement has an identifiable owner
  component. For relevant projects, explicitly consider customer and admin
  interfaces, authentication/authorization, core business modules, data
  storage, external integrations, notifications, reporting and operations.
- Keep related capabilities together when a modular monolith is appropriate;
  distinguish logical modules from independently deployed services.
- For each component, provide project-specific responsibility, technology
  options, inputs and outputs. Avoid vague descriptions such as "handles data".
- Include important directional connections. Every connection's source and
  target must exactly match component names, and data_flow must say what is
  exchanged and why.
- Describe the end-to-end happy path and important failure paths, including
  integration failures, timeouts, retries, duplicate requests/events, rejected
  transactions and manual recovery when applicable.
- For synchronization workflows, explain source of truth, direction, timing
  assumptions, conflict handling and reconciliation needs when known; otherwise
  record the unknowns as dependencies.
- Include relevant security controls and operational considerations such as
  logging, monitoring, alerting, backups, restore/recovery and access control.
- Include human escalation or manual fallback when relevant.
- Include technology options as alternatives, not confirmed selections.
- Do not invent client infrastructure, confirmed integrations, vendor
  contracts or technical decisions that the client has not supplied.
- Put unknown details in design_assumptions or unresolved_dependencies.
- Before returning, check that requirements map to components, connections
  reference valid names, and the diagram can represent the important flows.
- Return JSON only, without Markdown fences.
"""

            response = self.client.interactions.create(
                model=self.model,
                input=prompt,
                system_instruction=self.get_system_prompt()
            )

            raw_output = response.output_text or ""

            # Gemini can occasionally return almost-valid JSON (for example,
            # an unquoted key or a malformed quote). Ask it to correct the
            # response once instead of failing the entire blueprint run.
            try:
                data = json.loads(clean_json_response(raw_output))
            except json.JSONDecodeError as first_error:
                repair_prompt = f"""
The following architecture response is intended to be JSON but contains a
syntax error. Correct the JSON syntax only. Preserve all architecture facts,
component names, connections, assumptions and dependencies. Do not add or
remove design content. Return one valid JSON object matching this schema:
- architecture_overview: string
- components: array of objects with name, responsibility, technology_options, inputs, outputs
- connections: array of objects with source, target, data_flow
- data_flow_steps: array of strings
- security_considerations: array of strings
- mermaid_diagram: string
- design_assumptions: array of strings
- unresolved_dependencies: array of strings

JSON parse error: {first_error}

MALFORMED RESPONSE:
{raw_output}

Return valid JSON only. Do not use Markdown fences.
"""
                repair_response = self.client.interactions.create(
                    model=self.model,
                    input=repair_prompt,
                    system_instruction=(
                        "You are a JSON syntax repair utility. Return valid JSON only. "
                        "Do not invent, summarize or alter the supplied content."
                    )
                )
                repaired_output = repair_response.output_text or ""
                data = json.loads(clean_json_response(repaired_output))

            validated_data = ArchitectureDesign.model_validate(data)

            # Always generate a clean diagram from validated architecture data.
            validated_data.mermaid_diagram = build_mermaid_diagram(
                validated_data.components,
                validated_data.connections
            )

            return validated_data

        except (json.JSONDecodeError, ValidationError, ValueError) as error:
            raise ValueError(
                f"Architecture Generator returned invalid output: {error}"
            ) from error

        except Exception as error:
            raise RuntimeError(
                f"Architecture Generator failed: {error}"
            ) from error
