import os
import json
import re

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, ValidationError
from typing import Literal

load_dotenv()


# ==========================================
# 1. RISK DATA MODELS
# ==========================================

class Risk(BaseModel):

    risk_id: str

    category: Literal[
        "Technical",
        "Security",
        "AI/Model",
        "Operational",
        "Financial",
        "Compliance",
        "Performance",
        "Integration",
        "Other"
    ]

    title: str
    description: str

    likelihood: Literal["Low", "Medium", "High"]

    impact: Literal["Low", "Medium", "High"]

    severity: Literal[
        "Low",
        "Medium",
        "High",
        "Critical"
    ]

    mitigation_strategy: str
    contingency_plan: str
    owner_role: str


class RiskAssessment(BaseModel):

    overall_risk_level: Literal[
        "Low",
        "Medium",
        "High",
        "Critical"
    ]

    risks: list[Risk]

    top_risk_summary: str

    recommended_actions: list[str]

    unresolved_information: list[str]

    assessment_confidence: Literal[
        "Low",
        "Medium",
        "High"
    ]


# ==========================================
# 2. RISK ANALYST AGENT
# ==========================================

class RiskAnalyst:

    def __init__(self):

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY not found in .env file."
            )

        self.model = os.getenv(
            "GEMINI_MODEL",
            "gemini-3.5-flash-lite"
        )

        self.client = genai.Client(api_key=api_key)

    # ======================================
    # 3. SYSTEM PROMPT
    # ======================================

    def get_system_prompt(self):

        return """
        You are an experienced AI Solutions Architect
        and Enterprise Risk Analyst.

        Your responsibility is to identify risks in a
        proposed software or AI solution.

        Analyse these categories:

        1. Technical
        2. Security
        3. AI/Model
        4. Operational
        5. Financial
        6. Compliance
        7. Performance
        8. Integration

        For every risk, provide:

        - Unique risk ID
        - Risk category
        - Risk title
        - Clear description
        - Likelihood: Low, Medium or High
        - Impact: Low, Medium or High
        - Severity: Low, Medium, High or Critical
        - Mitigation strategy
        - Contingency plan
        - Responsible owner role

        IMPORTANT RULES:

        1. Identify realistic risks based on the supplied
           requirements, solution and architecture.

        2. Use ONLY these exact category values:

           Technical
           Security
           AI/Model
           Operational
           Financial
           Compliance
           Performance
           Integration
           Other

        3. Do not invent existing systems, technologies,
           policies or infrastructure.

        4. Clearly identify uncertainty.

        5. Do not present assumptions as confirmed facts.

        6. Consider the project's cost and timeline estimates.

        7. Give practical mitigation strategies.

        8. Prioritise risks that could seriously affect
           project success.

        9. If information is missing, include it under
           unresolved_information.

        10. Assessment confidence must reflect how much
            information is actually available.

        11. Return ONLY valid JSON.
            Do not include Markdown or explanations outside JSON.
        """

    # ======================================
    # 4. NORMALISE CATEGORY NAMES
    # ======================================

    def normalize_categories(self, data):

        category_mapping = {

            "Security and privacy": "Security",
            "Security & privacy": "Security",
            "Privacy": "Security",
            "Data privacy": "Security",

            "AI and model-related risks": "AI/Model",
            "AI and model": "AI/Model",
            "AI-related": "AI/Model",
            "Model": "AI/Model",
            "AI": "AI/Model",

            "Technical and integration": "Technical",

            "Operations": "Operational",
            "Operational risks": "Operational",

            "Cost": "Financial",
            "Financial risks": "Financial",

            "Legal": "Compliance",
            "Regulatory": "Compliance",

            "Performance risks": "Performance",

            "Integration risks": "Integration"
        }

        allowed_categories = [
            "Technical",
            "Security",
            "AI/Model",
            "Operational",
            "Financial",
            "Compliance",
            "Performance",
            "Integration",
            "Other"
        ]

        for risk in data.get("risks", []):

            if not isinstance(risk, dict):
                continue

            category = str(
                risk.get("category", "")
            ).strip()

            if category in category_mapping:

                risk["category"] = category_mapping[category]

            elif category not in allowed_categories:

                risk["category"] = "Other"

        return data

    # ======================================
    # 5. CLEAN GEMINI JSON RESPONSE
    # ======================================

    def clean_json_response(self, raw_response):

        if not raw_response:
            raise ValueError(
                "Gemini returned an empty response."
            )

        cleaned = raw_response.strip()

        # Remove Markdown code fences.
        cleaned = re.sub(
            r"^```(?:json)?\s*",
            "",
            cleaned,
            flags=re.IGNORECASE
        )

        cleaned = re.sub(
            r"\s*```$",
            "",
            cleaned
        )

        cleaned = cleaned.strip()

        # Extract the JSON object.
        start = cleaned.find("{")
        end = cleaned.rfind("}")

        if start == -1 or end == -1 or end < start:

            raise ValueError(
                "No JSON object found in Gemini response."
            )

        cleaned = cleaned[start:end + 1]

        # Remove trailing commas before closing braces/brackets.
        cleaned = re.sub(
            r",\s*([}\]])",
            r"\1",
            cleaned
        )

        return cleaned

    # ======================================
    # 6. ASSESS PROJECT RISKS
    # ======================================

    def assess_risks(
        self,
        requirements,
        gap_analysis,
        solution_design,
        architecture,
        estimation
    ):

        prompt = f"""
        Analyse the project and prepare a comprehensive
        risk assessment.

        PROJECT REQUIREMENTS:

        {requirements.model_dump_json(indent=2)}


        GAP ANALYSIS:

        {gap_analysis.model_dump_json(indent=2)}


        SOLUTION DESIGN:

        {solution_design.model_dump_json(indent=2)}


        SYSTEM ARCHITECTURE:

        {architecture.model_dump_json(indent=2)}


        PROJECT ESTIMATION:

        {estimation.model_dump_json(indent=2)}


        Return a JSON object with exactly these top-level fields:

        - overall_risk_level
        - risks
        - top_risk_summary
        - recommended_actions
        - unresolved_information
        - assessment_confidence

        Each risk must contain:

        - risk_id
        - category
        - title
        - description
        - likelihood
        - impact
        - severity
        - mitigation_strategy
        - contingency_plan
        - owner_role

        IMPORTANT:

        - Use only the allowed category values.
        - Use Low, Medium or High for likelihood and impact.
        - Use Low, Medium, High or Critical for severity.
        - Do not invent confirmed infrastructure or policies.
        - Include missing information in unresolved_information.
        - Return valid JSON only.
        - Use double quotes for all keys and string values.
        - Do not include comments.
        - Do not include trailing commas.
        - Do not use Markdown code fences.
        """

        try:

            response = self.client.interactions.create(
                model=self.model,
                input=prompt,
                system_instruction=self.get_system_prompt()
            )

            raw_response = response.output_text

            cleaned_response = self.clean_json_response(
                raw_response
            )

            try:

                data = json.loads(cleaned_response)

            except json.JSONDecodeError as error:

                raise ValueError(
                    f"Risk Analyst returned invalid JSON: {error}"
                ) from error

            if not isinstance(data, dict):

                raise ValueError(
                    "Risk Analyst response must be a JSON object."
                )

            # Normalize category names.
            data = self.normalize_categories(data)

            # Validate the complete risk assessment.
            assessment = RiskAssessment.model_validate(data)

            return assessment

        except ValidationError as error:

            raise ValueError(
                f"Risk Analyst response does not match "
                f"the required schema: {error}"
            ) from error

        except Exception as error:

            raise RuntimeError(
                f"Risk Analyst failed: {error}"
            ) from error
