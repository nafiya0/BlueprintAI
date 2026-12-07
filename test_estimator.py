from agents.requirements_extractor import RequirementsExtractor
from agents.gap_finder import GapFinder
from agents.solution_designer import SolutionDesigner
from agents.architecture_generator import ArchitectureGenerator
from agents.estimator import CostEffortEstimator


client_description = """
An e-commerce company receives a large number of repetitive
customer support questions.

Customers frequently ask about:

1. Order status
2. Refund information
3. Product availability

The company wants an AI-powered solution to reduce
the workload of its customer support team.

The system should answer routine questions and escalate
complex queries to human support agents.
"""


# --------------------------------------------------
# AGENT 1
# --------------------------------------------------

print("\n========== AGENT 1: REQUIREMENTS EXTRACTOR ==========\n")

requirements_agent = RequirementsExtractor()

requirements = requirements_agent.extract_requirements(
    client_description
)

print(requirements.model_dump_json(indent=4))


# --------------------------------------------------
# AGENT 2
# --------------------------------------------------

print("\n========== AGENT 2: GAP FINDER ==========\n")

gap_agent = GapFinder()

gap_analysis = gap_agent.analyze_gaps(requirements)

print(gap_analysis.model_dump_json(indent=4))


# --------------------------------------------------
# AGENT 3
# --------------------------------------------------

print("\n========== AGENT 3: SOLUTION DESIGNER ==========\n")

solution_agent = SolutionDesigner()

solution_design = solution_agent.design_solution(
    requirements,
    gap_analysis
)

print(solution_design.model_dump_json(indent=4))


# --------------------------------------------------
# AGENT 4
# --------------------------------------------------

print("\n========== AGENT 4: ARCHITECTURE GENERATOR ==========\n")

architecture_agent = ArchitectureGenerator()

architecture = architecture_agent.generate_architecture(
    solution_design
)

print(architecture.model_dump_json(indent=4))


# --------------------------------------------------
# AGENT 5
# --------------------------------------------------

print("\n========== AGENT 5: COST AND EFFORT ESTIMATOR ==========\n")

estimator_agent = CostEffortEstimator()

estimation = estimator_agent.estimate_project(
    solution_design,
    architecture
)

print("\n========== BLUEPRINTAI PROJECT ESTIMATION ==========\n")

print(estimation.model_dump_json(indent=4))


# --------------------------------------------------
# FINAL RESULT
# --------------------------------------------------

print("\n========== ALL FIVE AGENTS COMPLETED SUCCESSFULLY ==========")