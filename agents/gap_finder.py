import os
import json
import re

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, Field, ValidationError
from typing import Literal

load_dotenv()


class ClarificationQuestion(BaseModel):
    question: str
    priority: Literal["High", "Medium", "Low"]
    reason: str
    related_area: str
    impact_if_unanswered: str


class GapAnalysis(BaseModel):
    critical_gaps: list[str] = Field(default_factory=list)
    clarification_questions: list[ClarificationQuestion] = Field(
        default_factory=list
    )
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


class GapFinder:

    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing from .env")

        self.client = genai.Client(api_key=api_key)
        self.model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    def get_system_prompt(self):
        return """
You are a senior business analyst.

Identify missing, unclear, conflicting or incomplete requirements.

Rules:
- Focus on gaps that could affect solution design or implementation.
- Prioritize critical business and technical uncertainties.
- Ask clear questions that the client can answer.
- Avoid questions already answered in the requirements.
- Do not invent missing information.
- Return valid JSON only.
"""

    def analyze_gaps(self, requirements):

        requirements_json = requirements.model_dump_json()

        prompt = f"""
Analyze these extracted requirements:

{requirements_json}

Identify:
1. Critical gaps.
2. Important clarification questions.
3. Overall readiness for solution design.

Return JSON using exactly this structure:

{{
    "critical_gaps": [],
    "clarification_questions": [
        {{
            "question": "string",
            "priority": "High",
            "reason": "string",
            "related_area": "string",
            "impact_if_unanswered": "string"
        }}
    ],
    "readiness_summary": "string"
}}

Return no more than 6 important clarification questions.
Use only High, Medium or Low for priority.
Keep explanations concise.
Return JSON only.
"""

        try:
            response = self.client.interactions.create(
                model=self.model,
                input=prompt,
                system_instruction=self.get_system_prompt()
            )

            cleaned_json = clean_json_response(response.output_text)
            data = json.loads(cleaned_json)

            return GapAnalysis.model_validate(data)

        except (json.JSONDecodeError, ValidationError, ValueError) as error:
            raise ValueError(
                f"Gap Finder returned invalid output: {error}"
            ) from error

        except Exception as error:
            raise RuntimeError(
                f"Gap Finder failed: {error}"
            ) from error
        