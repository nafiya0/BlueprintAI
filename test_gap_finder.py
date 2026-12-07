from agents.requirements_extractor import RequirementsExtractor
from agents.gap_finder import GapFinder


# Step 1: Create the first agent

requirements_agent = RequirementsExtractor()


# Step 2: Provide the client description

client_description = """
We run an online shopping business.

Customers frequently contact our support team
about order status, refunds and product availability.

Our support team spends too much time answering
repetitive questions.

We want an AI-powered solution to reduce this workload.
"""


# Step 3: Extract requirements

print("\nAGENT 1: REQUIREMENTS EXTRACTOR")

requirements = requirements_agent.extract_requirements(
    client_description
)

print(requirements.model_dump_json(indent=4))


# Step 4: Create the second agent

gap_agent = GapFinder()


# Step 5: Identify missing information

print("\nAGENT 2: GAP FINDER")

gap_analysis = gap_agent.analyze_gaps(requirements)


# Step 6: Display the final output

print("\nBLUEPRINTAI - GAP ANALYSIS\n")

print(gap_analysis.model_dump_json(indent=4))