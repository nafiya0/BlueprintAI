import os
import json

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, ValidationError

from agents.solution_designer import SolutionDesign
from agents.architecture_generator import ArchitectureDesign

load_dotenv()


# --------------------------------------------------
# 1. PYDANTIC MODELS
# --------------------------------------------------

class DevelopmentPhase(BaseModel):
    phase_name: str
    description: str
    estimated_hours: str
    estimated_duration: str


class TeamRole(BaseModel):
    role: str
    responsibility: str
    estimated_involvement: str


class CostCategory(BaseModel):
    category: str
    estimated_cost: str
    explanation: str


class ProjectEstimate(BaseModel):
    project_complexity: str

    development_phases: list[DevelopmentPhase]

    required_team: list[TeamRole]

    total_development_effort: str

    estimated_mvp_timeline: str

    estimated_full_project_timeline: str

    cost_breakdown: list[CostCategory]

    estimated_total_cost: str

    cost_assumptions: list[str]

    cost_saving_recommendations: list[str]

    estimation_confidence: str

    unresolved_information: list[str]


# --------------------------------------------------
# 2. COST AND EFFORT ESTIMATOR AGENT
# --------------------------------------------------

class CostEffortEstimator:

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

    # --------------------------------------------------
    # 3. SYSTEM PROMPT
    # --------------------------------------------------

    def get_system_prompt(self):

        return """
You are an experienced IT Project Manager and Technology
Cost Estimation Specialist.

Your task is to estimate the development effort, timeline,
team requirements, and approximate implementation costs
for a proposed software or AI solution.

IMPORTANT RULES:

1. Analyse the recommended solution and architecture.
2. Break the project into realistic development phases.
3. Estimate development hours for each phase.
4. Identify the required team roles.
5. Estimate the MVP and full implementation timelines.
6. Break costs into meaningful categories.
7. Explain all assumptions behind the estimates.
8. Provide approximate cost ranges, not guaranteed prices.
9. Do not invent exact vendor pricing.
10. Do not assume that the client has existing paid subscriptions.
11. Identify missing information that could change the estimates.
12. Clearly communicate uncertainty.
13. Consider development, testing, deployment and maintenance.
14. Suggest practical ways to reduce costs.

When estimating costs:

- Use the currency and region only if they are explicitly known.
- If currency or region is unknown, state that clearly.
- Separate one-time development costs from recurring costs.
- Do not present speculative prices as verified market prices.
- Use ranges wherever possible.
- If information is insufficient, explain why.

Return ONLY valid JSON.

Follow this exact structure:

{
    "project_complexity": "Low, Medium, High, or Very High",
    "development_phases": [
        {
            "phase_name": "Phase name",
            "description": "Phase description",
            "estimated_hours": "Estimated hours or range",
            "estimated_duration": "Estimated duration"
        }
    ],
    "required_team": [
        {
            "role": "Team role",
            "responsibility": "Role responsibility",
            "estimated_involvement": "Estimated involvement"
        }
    ],
    "total_development_effort": "Total estimated hours",
    "estimated_mvp_timeline": "MVP timeline",
    "estimated_full_project_timeline": "Full project timeline",
    "cost_breakdown": [
        {
            "category": "Cost category",
            "estimated_cost": "Approximate range",
            "explanation": "Cost explanation"
        }
    ],
    "estimated_total_cost": "Approximate total range",
    "cost_assumptions": [
        "Assumption"
    ],
    "cost_saving_recommendations": [
        "Recommendation"
    ],
    "estimation_confidence": "High, Medium, or Low",
    "unresolved_information": [
        "Missing information"
    ]
}
"""

    # --------------------------------------------------
    # 4. GENERATE ESTIMATION
    # --------------------------------------------------

    def estimate_project(
        self,
        solution_design: SolutionDesign,
        architecture: ArchitectureDesign
    ):

        try:

            solution_json = solution_design.model_dump_json(
                indent=2
            )

            architecture_json = architecture.model_dump_json(
                indent=2
            )

            prompt = f"""
Analyse the following solution design and architecture.

SOLUTION DESIGN:

{solution_json}


SYSTEM ARCHITECTURE:

{architecture_json}


Generate a realistic project estimation.

Include:

1. Project complexity.
2. Development phases.
3. Estimated hours for each phase.
4. Required team roles.
5. Total development effort.
6. MVP implementation timeline.
7. Full project implementation timeline.
8. Cost breakdown.
9. Estimated total cost.
10. Cost assumptions.
11. Cost-saving recommendations.
12. Estimation confidence.
13. Unresolved information.

IMPORTANT:

The client has not provided a confirmed budget,
technology vendor selection, usage volume, or infrastructure details.

Do not invent these details.

Use reasonable illustrative ranges and explicitly state
the assumptions behind them.

Separate one-time and recurring costs wherever possible.

If the currency or geographical market is unknown,
state that the estimate requires confirmation.

Return only valid JSON.
"""

            response = self.client.interactions.create(
                model=self.model,
                input=prompt,
                system_instruction=self.get_system_prompt()
            )

            response_text = response.output_text.strip()

            # Remove Markdown fences
            if response_text.startswith("```json"):
                response_text = response_text[7:]

            elif response_text.startswith("```"):
                response_text = response_text[3:]

            if response_text.endswith("```"):
                response_text = response_text[:-3]

            response_text = response_text.strip()

            data = json.loads(response_text)

            validated_data = ProjectEstimate.model_validate(data)

            return validated_data

        except json.JSONDecodeError as error:

            raise ValueError(
                f"Estimator returned invalid JSON: {error}"
            )

        except ValidationError as error:

            raise ValueError(
                f"Estimation validation failed: {error}"
            )

        except Exception as error:

            raise RuntimeError(
                f"Cost and Effort Estimator failed: {error}"
            )
        