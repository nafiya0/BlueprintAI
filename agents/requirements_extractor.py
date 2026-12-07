import os
import json
import re

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, Field, ValidationError

load_dotenv()


class Requirements(BaseModel):
    business_goal: str = Field(description="Main business objective")
    business_problem: str = Field(description="Problem being addressed")
    stakeholders: list[str] = Field(default_factory=list)
    functional_requirements: list[str] = Field(default_factory=list)
    technical_requirements: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    success_metrics: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)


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


class RequirementsExtractor:

    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing from .env")

        self.client = genai.Client(api_key=api_key)
        self.model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

    def get_system_prompt(self):
        return """
You are a business requirements analyst.

Extract structured requirements from the client's description.

Rules:
- Understand the actual business objective.
- Separate functional and technical requirements.
- Identify stakeholders, constraints and success metrics.
- Do not invent facts.
- Put unclear or missing details under missing_information.
- Put reasonable assumptions under assumptions.
- Keep every item concise and specific.
- Return valid JSON only.
- Use exactly the requested field names.
"""

    def extract_requirements(self, client_description):

        prompt = f"""
Analyze the following client description and extract requirements.

CLIENT DESCRIPTION:
{client_description}

Return one JSON object with these fields:

{{
    "business_goal": "string",
    "business_problem": "string",
    "stakeholders": [],
    "functional_requirements": [],
    "technical_requirements": [],
    "constraints": [],
    "success_metrics": [],
    "missing_information": [],
    "assumptions": []
}}

Keep the output concise. Do not include markdown or explanations outside JSON.
"""

        try:
            response = self.client.interactions.create(
                model=self.model,
                input=prompt,
                system_instruction=self.get_system_prompt()
            )

            response_text = response.output_text

            cleaned_json = clean_json_response(response_text)
            data = json.loads(cleaned_json)

            return Requirements.model_validate(data)

        except (json.JSONDecodeError, ValidationError, ValueError) as error:
            raise ValueError(
                f"Requirements Extractor returned invalid output: {error}"
            ) from error

        except Exception as error:
            raise RuntimeError(
                f"Requirements Extractor failed: {error}"
            ) from error
