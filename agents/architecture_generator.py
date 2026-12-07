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
- Keep components, connections and data flow consistent.
- Explain responsibilities, technology options, inputs and outputs.
- Treat technology choices as options, not confirmed client infrastructure.
- Do not invent APIs, credentials, databases or existing systems.
- Include security, assumptions and unresolved dependencies.
- Keep descriptions concise and implementation-focused.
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

Requirements:
- Use 3 to 8 logical components where appropriate.
- Connection source and target must exactly match component names.
- Keep all list items concise.
- Include human escalation when relevant.
- Do not invent client infrastructure or confirmed integrations.
- Return JSON only, without Markdown fences.
"""

            response = self.client.interactions.create(
                model=self.model,
                input=prompt,
                system_instruction=self.get_system_prompt()
            )

            data = json.loads(clean_json_response(response.output_text))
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
