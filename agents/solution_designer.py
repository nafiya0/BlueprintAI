import os
import json
import re

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, Field, ValidationError
from typing import Literal

load_dotenv()


SolutionType = Literal[
    "Rule-based automation",
    "AI chatbot",
    "RAG",
    "AI agent with API integrations",
    "Hybrid solution",
    "Traditional software solution",
    "Other"
]


class RecommendedSolution(BaseModel):
    solution_type: SolutionType
    solution_name: str
    description: str
    reasoning: str
    architecture_components: list[str] = Field(default_factory=list)
    workflow_steps: list[str] = Field(default_factory=list)
    data_requirements: list[str] = Field(default_factory=list)
    benefits: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)


class SolutionDesign(BaseModel):
    recommended_solution: RecommendedSolution
    alternatives_considered: list[str] = Field(default_factory=list)
    recommendation_confidence: str
    readiness_summary: str


def clean_json_response(response_text):

    text = response_text.strip()

    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("No JSON object found in Gemini response.")

    text = text[start:end + 1]
    text = re.sub(r",\s*([}\]])", r"\1", text)

    return text


class SolutionDesigner:

    def __init__(self):

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing from .env")

        self.client = genai.Client(api_key=api_key)

        self.model = os.getenv(
            "GEMINI_MODEL",
            "gemini-3.5-flash-lite"
        )

    def get_system_prompt(self):

        return """
You are an experienced AI solution architect.

Recommend a practical technical solution based on the supplied requirements
and gap analysis.

Rules:
- Choose the simplest solution that meets the business needs.
- Do not introduce AI when traditional software is sufficient.
- Consider scalability, security, maintainability and cost.
- Do not assume unavailable infrastructure or data.
- Clearly state prerequisites and limitations.
- Keep the architecture practical and implementation-focused.
- Return valid JSON only.
"""

    def normalize_solution_type(self, data):

        valid_types = {
            "Rule-based automation",
            "AI chatbot",
            "RAG",
            "AI agent with API integrations",
            "Hybrid solution",
            "Traditional software solution",
            "Other"
        }

        solution = data.get("recommended_solution", {})

        value = solution.get("solution_type", "Other")
        value = str(value).strip()

        aliases = {
            "AI agent": "AI agent with API integrations",
            "AI agents with API integration": "AI agent with API integrations",
            "AI agent with API integration": "AI agent with API integrations",
            "Retrieval augmented generation": "RAG",
            "Retrieval-Augmented Generation": "RAG",
            "Rule based automation": "Rule-based automation",
            "Traditional software": "Traditional software solution"
        }

        value = aliases.get(value, value)

        if value not in valid_types:
            value = "Other"

        solution["solution_type"] = value
        data["recommended_solution"] = solution

        return data

    def normalize_alternatives(self, data):

        """
        Convert alternative solution objects into strings.

        Supports both:
        - String alternatives
        - Dictionary/object alternatives
        """

        alternatives = data.get("alternatives_considered", [])

        normalized = []

        for alternative in alternatives:

            if isinstance(alternative, str):

                normalized.append(alternative)

            elif isinstance(alternative, dict):

                solution_type = (
                    alternative.get("solution_type")
                    or alternative.get("name")
                    or alternative.get("type")
                    or "Alternative solution"
                )

                description = (
                    alternative.get("description")
                    or alternative.get("reasoning")
                    or alternative.get("reason")
                    or ""
                )

                if description:
                    normalized.append(
                        f"{solution_type}: {description}"
                    )
                else:
                    normalized.append(str(solution_type))

            else:

                normalized.append(str(alternative))

        data["alternatives_considered"] = normalized

        return data

    def design_solution(self, requirements, gap_analysis):

        requirements_json = requirements.model_dump_json()
        gaps_json = gap_analysis.model_dump_json()

        prompt = f"""
Design a suitable solution using the following information.

REQUIREMENTS:
{requirements_json}

GAP ANALYSIS:
{gaps_json}

Return JSON using exactly this structure:

{{
    "recommended_solution": {{
        "solution_type": "Other",
        "solution_name": "string",
        "description": "string",
        "reasoning": "string",
        "architecture_components": [],
        "workflow_steps": [],
        "data_requirements": [],
        "benefits": [],
        "limitations": [],
        "prerequisites": []
    }},
    "alternatives_considered": [
        "Alternative solution and its explanation"
    ],
    "recommendation_confidence": "High, Medium or Low",
    "readiness_summary": "string"
}}

IMPORTANT:
- alternatives_considered MUST be a list of strings.
- Do not return objects or dictionaries inside alternatives_considered.
- Use only the allowed solution_type values.
- Maximum 6 architecture components.
- Maximum 8 workflow steps.
- Maximum 4 items in benefits, limitations and prerequisites.
- Maximum 3 alternatives.
- Do not invent client infrastructure or data availability.
- Keep explanations concise.
- Return valid JSON only.
"""

        try:

            response = self.client.interactions.create(
                model=self.model,
                input=prompt,
                system_instruction=self.get_system_prompt()
            )

            cleaned_json = clean_json_response(
                response.output_text
            )

            data = json.loads(cleaned_json)

            # Normalize solution type
            data = self.normalize_solution_type(data)

            # Normalize alternatives before validation
            data = self.normalize_alternatives(data)

            return SolutionDesign.model_validate(data)

        except (json.JSONDecodeError, ValidationError, ValueError) as error:

            raise ValueError(
                f"Solution Designer returned invalid output: {error}"
            ) from error

        except Exception as error:

            raise RuntimeError(
                f"Solution Designer failed: {error}"
            ) from error