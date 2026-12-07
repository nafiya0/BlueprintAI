from agents.requirements_extractor import RequirementsExtractor
from agents.gap_finder import GapFinder
from agents.solution_designer import SolutionDesigner
from agents.architecture_generator import ArchitectureGenerator
from agents.estimator import CostEffortEstimator
from agents.risk_analyst import RiskAnalyst


# Sample client requirements

client_description = """
We are an e-commerce company.

We want to build an AI-powered customer support
system that can answer customer questions about
orders, refunds, delivery status and product availability.

The system should connect with our existing backend
systems and helpdesk software.

It should support multiple languages and transfer
complex customer queries to human support agents.

Our goal is to reduce customer support workload
and improve customer satisfaction.
"""


print("\n========== AGENT 1: REQUIREMENTS EXTRACTION ==========")

requirements = RequirementsExtractor().extract_requirements(
    client_description
)

print(requirements.model_dump_json(indent=2))


print("\n========== AGENT 2: GAP ANALYSIS ==========")

gap_analysis = GapFinder().analyze_gaps(requirements)

print(gap_analysis.model_dump_json(indent=2))


print("\n========== AGENT 3: SOLUTION DESIGN ==========")

solution = SolutionDesigner().design_solution(
    requirements,
    gap_analysis
)

print(solution.model_dump_json(indent=2))


print("\n========== AGENT 4: ARCHITECTURE GENERATION ==========")

architecture = ArchitectureGenerator().generate_architecture(
    solution
)

print(architecture.model_dump_json(indent=2))


print("\n========== AGENT 5: COST AND EFFORT ESTIMATION ==========")

estimation = CostEffortEstimator().estimate_project(
    solution,
    architecture
)

print(estimation.model_dump_json(indent=2))


print("\n========== AGENT 6: RISK ANALYSIS ==========")

risk_assessment = RiskAnalyst().assess_risks(
    requirements,
    gap_analysis,
    solution,
    architecture,
    estimation
)

print(risk_assessment.model_dump_json(indent=2))


print("\n========== ALL SIX AGENTS COMPLETED SUCCESSFULLY ==========")