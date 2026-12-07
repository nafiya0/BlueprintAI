from agents.requirements_extractor import RequirementsExtractor

# Create the Requirements Extractor agent
extractor = RequirementsExtractor()

# Sample business problem
client_description = """
We run an online shopping business.

Customers frequently contact our support team to ask
about order status, refunds and product availability.

Our support team spends too much time answering
repetitive questions.

We want to build an AI-powered solution that can
automatically answer customer questions and reduce
the workload of our support team.
"""

# Extract requirements
print("\nAnalysing client requirements...\n")

requirements = extractor.extract_requirements(client_description)

# Display results
print("=" * 60)
print("BLUEPRINTAI - REQUIREMENTS ANALYSIS")
print("=" * 60)

print(requirements.model_dump_json(indent=4))