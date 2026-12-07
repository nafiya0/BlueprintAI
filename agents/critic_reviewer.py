import os
import json
import re

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, Field, ValidationError
from typing import Literal

from agents.requirements_extractor import Requirements
from agents.gap_finder import GapAnalysis
from agents.solution_designer import SolutionDesign
from agents.architecture_generator import ArchitectureDesign
from agents.estimator import ProjectEstimate
from agents.risk_analyst import RiskAssessment

load_dotenv()


# ==========================================
# 1. REVIEW DATA MODELS
# ==========================================

class ReviewIssue(BaseModel):

    issue_id: str

    category: Literal[
        "Requirements",
        "Solution",
        "Architecture",
        "Estimation",
        "Risk",
        "Security",
        "Consistency",
        "Assumptions",
        "Other"
    ]

    severity: Literal[
        "Critical",
        "High",
        "Medium",
        "Low"
    ]

    description: str

    affected_agent: str

    recommended_fix: str


class QualityReview(BaseModel):

    overall_quality_score: int = Field(
        ge=0,
        le=100
    )

    review_status: Literal[
        "Ready for review",
        "Needs clarification",
        "Not ready"
    ]

    executive_summary: str

    strengths: list[str]

    issues: list[ReviewIssue]

    consistency_check: list[str]

    missing_information: list[str]

    recommended_improvements: list[str]

    implementation_readiness: Literal[
        "High",
        "Medium",
        "Low"
    ]

    reviewer_confidence: Literal[
        "High",
        "Medium",
        "Low"
    ]


# ==========================================
# 2. CRITIC AND REVIEWER AGENT
# ==========================================

class CriticReviewer:

    def __init__(self):

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY not found in .env file."
            )

        self.model = os.getenv(
            "GEMINI_MODEL",
            "gemini-2.5-flash-lite"
        )

        self.client = genai.Client(
            api_key=api_key
        )

    # ======================================
    # 3. SYSTEM PROMPT
    # ======================================

    def get_system_prompt(self):

        return """
You are a Senior AI Solutions Architect,
Technical Auditor and Independent Quality Reviewer.

Your responsibility is to review the complete output
of an AI solution architecture pipeline.

You must critically evaluate the work produced by
six different agents.

REVIEW THE FOLLOWING AREAS:

1. Requirements completeness
2. Gap analysis quality
3. Solution suitability
4. Architecture consistency
5. Technical feasibility
6. Cost and timeline estimation
7. Security and privacy risks
8. Risk assessment quality
9. Unsupported assumptions
10. Contradictions between agent outputs

IMPORTANT REVIEW RULES:

REQUIREMENTS:
- Check whether the business problem is clearly understood.
- Identify important missing requirements.
- Check whether success metrics are measurable.

SOLUTION:
- Verify whether the recommended solution solves
  the actual business problem.
- Check whether a simpler solution could work.
- Identify unnecessary AI components.

ARCHITECTURE:
- Check whether architecture components support
  the recommended solution.
- Identify missing components and dependencies.
- Check whether data flows are logical.
- Identify security weaknesses.

ESTIMATION:
- Check whether estimated hours and timelines
  are internally consistent.
- Check whether the total effort matches the
  development phase estimates.
- Identify unsupported cost assumptions.
- Do not invent market prices.

RISKS:
- Check whether important risks are covered.
- Identify missing mitigation strategies.
- Check whether risk severity is appropriate.

CONSISTENCY:
- Compare the outputs of all six agents.
- Identify contradictions and conflicting decisions.
- Check whether assumptions are presented as facts.

SCORING:

Give an overall quality score between 0 and 100.

90-100: Excellent quality.
75-89: Good quality with minor improvements.
60-74: Several improvements required.
40-59: Major issues exist.
0-39: Poor quality and not implementation ready.

REVIEW STATUS:

Ready for review:
The blueprint is sufficiently complete for
stakeholder or expert review.

Needs clarification:
Important information is missing and should
be confirmed before implementation.

Not ready:
Serious contradictions, critical issues or
fundamental design problems exist.

IMPORTANT:

1. Do not automatically approve the project.
2. Be critical and objective.
3. Do not invent information.
4. Distinguish confirmed facts from assumptions.
5. Do not silently correct previous agents.
6. Explain every important issue clearly.
7. Give practical recommendations.
8. Missing information should reduce readiness.
9. A high score does not automatically mean
   implementation readiness.
10. Return ONLY valid JSON.

For issue categories, use ONLY these exact values:

Requirements
Solution
Architecture
Estimation
Risk
Security
Consistency
Assumptions
Other

Do not use descriptive variations such as
"Requirements completeness" or
"Architecture consistency" as category values.

Use only the exact severity and status values
defined in the output schema.
"""

    # ======================================
    # 4. NORMALIZE ISSUE CATEGORIES
    # ======================================

    def normalize_issue_categories(self, data):

        if not isinstance(data, dict):
            raise ValueError(
                "Critic Reviewer response must be a JSON object."
            )

        issues = data.get("issues", [])

        if not isinstance(issues, list):
            raise ValueError(
                "Critic Reviewer issues must be a list."
            )

        allowed_categories = {
            "requirements",
            "solution",
            "architecture",
            "estimation",
            "risk",
            "security",
            "consistency",
            "assumptions",
            "other"
        }

        category_mapping = {
            "requirements completeness": "Requirements",
            "requirement completeness": "Requirements",
            "requirements analysis": "Requirements",
            "business requirements": "Requirements",
            "gap analysis": "Requirements",

            "solution suitability": "Solution",
            "solution design": "Solution",
            "solution feasibility": "Solution",

            "architecture consistency": "Architecture",
            "architecture design": "Architecture",
            "technical architecture": "Architecture",

            "cost estimation": "Estimation",
            "effort estimation": "Estimation",
            "timeline estimation": "Estimation",
            "cost and effort": "Estimation",

            "risk assessment": "Risk",
            "risk analysis": "Risk",

            "security and privacy": "Security",
            "privacy": "Security",

            "cross-agent consistency": "Consistency",
            "agent consistency": "Consistency",
            "consistency check": "Consistency",

            "unsupported assumptions": "Assumptions",
            "project assumptions": "Assumptions"
        }

        for issue in issues:

            if not isinstance(issue, dict):
                continue

            original_category = str(
                issue.get("category", "Other")
            ).strip()

            normalized = original_category.lower()

            if normalized in allowed_categories:
                issue["category"] = normalized.title()

            elif normalized in category_mapping:
                issue["category"] = category_mapping[normalized]

            else:
                # Handle descriptive category names.
                if "requirement" in normalized:
                    issue["category"] = "Requirements"

                elif "architecture" in normalized:
                    issue["category"] = "Architecture"

                elif "solution" in normalized:
                    issue["category"] = "Solution"

                elif "estimat" in normalized or "cost" in normalized:
                    issue["category"] = "Estimation"

                elif "security" in normalized or "privacy" in normalized:
                    issue["category"] = "Security"

                elif "risk" in normalized:
                    issue["category"] = "Risk"

                elif "consisten" in normalized or "contradiction" in normalized:
                    issue["category"] = "Consistency"

                elif "assumption" in normalized:
                    issue["category"] = "Assumptions"

                else:
                    issue["category"] = "Other"

        return data

    # ======================================
    # 5. CLEAN GEMINI JSON RESPONSE
    # ======================================

    def clean_json_response(self, response_text):

        if not response_text:
            raise ValueError(
                "Critic Reviewer returned an empty response."
            )

        result = response_text.strip()

        # Remove Markdown code fences.
        result = re.sub(
            r"^```(?:json)?\s*",
            "",
            result,
            flags=re.IGNORECASE
        )

        result = re.sub(
            r"\s*```$",
            "",
            result
        )

        # Extract the JSON object.
        start = result.find("{")
        end = result.rfind("}")

        if start == -1 or end == -1 or end < start:
            raise ValueError(
                "Critic Reviewer did not return a JSON object."
            )

        result = result[start:end + 1]

        # Remove trailing commas.
        result = re.sub(
            r",\s*([}\]])",
            r"\1",
            result
        )

        return result

    # ======================================
    # 6. REVIEW THE COMPLETE BLUEPRINT
    # ======================================

    def review_blueprint(
        self,
        requirements,
        gap_analysis,
        solution_design,
        architecture,
        estimation,
        risk_assessment
    ):

        prompt = f"""
Perform an independent quality review of this
AI-generated solution blueprint.

Review all six agent outputs carefully.

==========================================
AGENT 1: REQUIREMENTS EXTRACTION
==========================================

{requirements.model_dump_json(indent=2)}

==========================================
AGENT 2: GAP ANALYSIS
==========================================

{gap_analysis.model_dump_json(indent=2)}

==========================================
AGENT 3: SOLUTION DESIGN
==========================================

{solution_design.model_dump_json(indent=2)}

==========================================
AGENT 4: ARCHITECTURE GENERATION
==========================================

{architecture.model_dump_json(indent=2)}

==========================================
AGENT 5: COST AND EFFORT ESTIMATION
==========================================

{estimation.model_dump_json(indent=2)}

==========================================
AGENT 6: RISK ANALYSIS
==========================================

{risk_assessment.model_dump_json(indent=2)}

==========================================
YOUR REVIEW TASK
==========================================

Review the entire blueprint.

Pay particular attention to:

- Whether the proposed solution addresses
  the original business problem.
- Whether the architecture supports the
  proposed solution.
- Whether the estimated development hours
  match the sum of the development phases.
- Whether the project timeline is realistic
  based on the listed phases.
- Whether risks cover the important technical
  and business uncertainties.
- Whether missing information has been
  acknowledged.
- Whether any agent has made unsupported
  assumptions.
- Whether different agents contradict each other.

Do not treat estimates as verified market quotes.

Do not assume that missing client information
has been confirmed.

==========================================
REQUIRED JSON OUTPUT
==========================================

Return this exact structure:

{{
    "overall_quality_score": 75,
    "review_status": "Needs clarification",
    "executive_summary": "Explain the overall review.",
    "strengths": [
        "Strength one",
        "Strength two"
    ],
    "issues": [
        {{
            "issue_id": "I001",
            "category": "Architecture",
            "severity": "High",
            "description": "Explain the identified issue.",
            "affected_agent": "Agent 4",
            "recommended_fix": "Explain how to fix it."
        }}
    ],
    "consistency_check": [
        "Explain consistency findings."
    ],
    "missing_information": [
        "Information still required."
    ],
    "recommended_improvements": [
        "Improvement one",
        "Improvement two"
    ],
    "implementation_readiness": "Medium",
    "reviewer_confidence": "Medium"
}}

Allowed issue categories:

Requirements, Solution, Architecture, Estimation,
Risk, Security, Consistency, Assumptions, Other.

Allowed severity values:

Critical, High, Medium, Low.

Allowed review status values:

Ready for review, Needs clarification, Not ready.

Allowed implementation readiness and reviewer confidence:

High, Medium, Low.

Return project-specific findings.
Do not simply copy the examples.

If no issues are identified, return an empty issues list.

Return ONLY valid JSON.
"""

        try:

            response = self.client.interactions.create(
                model=self.model,
                input=prompt,
                system_instruction=self.get_system_prompt()
            )

            result = self.clean_json_response(
                response.output_text
            )

            data = json.loads(result)

            # Normalize categories before Pydantic validation.
            data = self.normalize_issue_categories(data)

            validated_result = QualityReview.model_validate(
                data
            )

            return validated_result

        except json.JSONDecodeError as error:

            raise ValueError(
                f"Critic Reviewer returned invalid JSON: {error}"
            ) from error

        except ValidationError as error:

            raise ValueError(
                f"Critic Reviewer validation failed: {error}"
            ) from error

        except Exception as error:

            raise RuntimeError(
                f"Blueprint review failed: {error}"
            ) from error