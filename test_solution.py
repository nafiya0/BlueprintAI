from agents.requirements_extractor import RequirementsExtractor
from agents.gap_finder import GapFinder
from agents.solution_designer import SolutionDesigner


# STEP 1: Create Agent 1

requirements_agent = RequirementsExtractor()


# STEP 2: Client description

client_description = """
We run an online shopping business.

Customers frequently contact our support team
about order status, refunds and product availability.

Our support team spends too much time answering
repetitive questions.

We want an AI-powered solution to reduce this workload.
"""


# STEP 3: Extract requirements

print("\n========== AGENT 1: REQUIREMENTS EXTRACTOR ==========\n")

requirements = requirements_agent.extract_requirements(
    client_description
)

print(requirements.model_dump_json(indent=4))


# STEP 4: Create Agent 2

gap_agent = GapFinder()


# STEP 5: Identify missing information

print("\n========== AGENT 2: GAP FINDER ==========\n")

gap_analysis = gap_agent.analyze_gaps(requirements)

print(gap_analysis.model_dump_json(indent=4))


# STEP 6: Create Agent 3

solution_agent = SolutionDesigner()


# STEP 7: Design the solution

print("\n========== AGENT 3: SOLUTION DESIGNER ==========\n")

solution_design = solution_agent.design_solution(
    requirements,
    gap_analysis
)


# STEP 8: Display the recommendation

print("\n========== BLUEPRINTAI SOLUTION DESIGN ==========\n")

print(solution_design.model_dump_json(indent=4))