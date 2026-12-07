from pipeline import BlueprintPipeline


client_description = """
We are an e-commerce company.

We want to develop an AI-powered customer support assistant
that can answer customer questions about orders, shipping,
returns and refunds.

The assistant should connect with our existing e-commerce
backend and customer support platform.

It should reduce the workload of customer support employees
and improve customer satisfaction.

We have not yet finalised our backend technology,
helpdesk platform or monthly customer query volume.
"""


def show_progress(message, progress):

    print(f"\n[{progress}%] {message}")


if __name__ == "__main__":

    pipeline = BlueprintPipeline()

    results = pipeline.run_pipeline(
        client_description,
        progress_callback=show_progress
    )

    print("\n========== BLUEPRINT GENERATED ==========")

    print("\nQUALITY SCORE:")
    print(results["review"].overall_quality_score)

    print("\nREVIEW STATUS:")
    print(results["review"].review_status)

    print("\nRECOMMENDED SOLUTION:")
    print(
        results["solution"]
        .recommended_solution
        .solution_type
    )

    print("\nOVERALL RISK:")
    print(results["risk_assessment"].overall_risk_level)

    print("\nCONSISTENCY CHECKS:")

    for check in results["consistency_checks"]:

        print(f"\n{check['check']}")
        print(f"Status: {check['status']}")
        print(f"Details: {check['details']}")

    print("\n=========================================")