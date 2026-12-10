import re
import time

from agents.requirements_extractor import RequirementsExtractor
from agents.gap_finder import GapFinder
from agents.solution_designer import SolutionDesigner
from agents.architecture_generator import ArchitectureGenerator
from agents.estimator import CostEffortEstimator
from agents.risk_analyst import RiskAnalyst
from agents.critic_reviewer import CriticReviewer


class BlueprintPipeline:

    def __init__(self):

        # Initialize all seven agents
        self.requirements_agent = RequirementsExtractor()
        self.gap_agent = GapFinder()
        self.solution_agent = SolutionDesigner()
        self.architecture_agent = ArchitectureGenerator()
        self.estimation_agent = CostEffortEstimator()
        self.risk_agent = RiskAnalyst()
        self.critic_agent = CriticReviewer()

    def notify(self, callback, message, progress):

        if callback:
            callback(message, progress)

    def run_timed_agent(
        self,
        agent_name,
        agent_function,
        start_message,
        progress,
        callback
    ):
        """
        Execute an agent and measure its processing time.
        """

        self.notify(callback, start_message, progress)

        start_time = time.perf_counter()

        # Retry only temporary Gemini overload/service-unavailable errors.
        # Keep retries bounded so a failed request does not leave the user
        # waiting indefinitely.
        result = None
        max_attempts = 3

        for attempt in range(1, max_attempts + 1):
            try:
                result = agent_function()
                break
            except Exception as error:
                message = str(error).lower()
                temporary_error = (
                    "503" in message
                    or "service_unavailable" in message
                    or "unavailable" in message
                    or "429" in message
                    or "resource_exhausted" in message
                )

                if not temporary_error or attempt == max_attempts:
                    raise

                wait_seconds = attempt * 2
                self.notify(
                    callback,
                    f"{agent_name} is temporarily busy. Retrying ({attempt}/{max_attempts - 1})...",
                    progress
                )
                time.sleep(wait_seconds)

        elapsed_time = time.perf_counter() - start_time

        print(
            f"[TIMING] {agent_name}: {elapsed_time:.2f} seconds"
        )

        self.notify(
            callback,
            f"{agent_name} completed in {elapsed_time:.1f} seconds.",
            progress
        )

        return result, elapsed_time

    def extract_number_range(self, text):

        """
        Extract minimum and maximum numbers from text.
        Example: '840 - 1,280 hours'
        """

        if not text:
            return None

        numbers = re.findall(
            r"\d[\d,]*(?:\.\d+)?",
            str(text)
        )

        if not numbers:
            return None

        values = [
            float(number.replace(",", ""))
            for number in numbers
        ]

        if len(values) == 1:
            return values[0], values[0]

        return min(values), max(values)

    def run_consistency_checks(
        self,
        estimation,
        architecture,
        solution
    ):

        checks = []

        estimate_data = estimation.model_dump()

        phases = estimate_data.get("development_phases", [])

        # Check 1: Development phase hours
        phase_min = 0
        phase_max = 0
        valid_phase_hours = True

        for phase in phases:

            hours = self.extract_number_range(
                phase.get("estimated_hours", "")
            )

            if hours is None:
                valid_phase_hours = False
                continue

            phase_min += hours[0]
            phase_max += hours[1]

        total_hours = self.extract_number_range(
            estimate_data.get("total_development_effort", "")
        )

        if total_hours and valid_phase_hours:

            passed = (
                phase_min <= total_hours[1]
                and phase_max >= total_hours[0]
            )

            checks.append({
                "check": "Development effort consistency",
                "status": "Passed" if passed else "Warning",
                "details": (
                    f"Phase hours total approximately "
                    f"{phase_min:.0f}-{phase_max:.0f}; "
                    f"stated total is "
                    f"{total_hours[0]:.0f}-{total_hours[1]:.0f}."
                )
            })

        else:

            checks.append({
                "check": "Development effort consistency",
                "status": "Not checked",
                "details": (
                    "Could not reliably extract all hour estimates."
                )
            })

        # Check 2: Architecture component alignment
        solution_data = solution.model_dump()
        architecture_data = architecture.model_dump()

        solution_components = set(
            component.lower()
            for component in
            solution_data["recommended_solution"]["architecture_components"]
        )

        architecture_components = set(
            component["name"].lower()
            for component in architecture_data["components"]
        )

        missing_components = [
            component
            for component in solution_components
            if not any(
                component in architecture_name
                or architecture_name in component
                for architecture_name in architecture_components
            )
        ]

        checks.append({
            "check": "Solution and architecture alignment",
            "status": (
                "Passed" if not missing_components else "Warning"
            ),
            "details": (
                "All recommended components appear in the architecture."
                if not missing_components
                else (
                    "Some recommended components may need verification: "
                    + ", ".join(missing_components)
                )
            )
        })

        # Check 3: Architecture diagram availability
        diagram = architecture_data.get("mermaid_diagram", "")

        checks.append({
            "check": "Architecture diagram",
            "status": (
                "Passed"
                if "graph" in diagram.lower()
                or "flowchart" in diagram.lower()
                else "Warning"
            ),
            "details": (
                "Architecture diagram code is available."
                if diagram
                else "Architecture diagram is missing."
            )
        })

        return checks

    def run_pipeline(self, client_description, progress_callback=None):

        if not client_description or not client_description.strip():
            raise ValueError(
                "Please provide a client project description."
            )

        results = {}
        timings = {}

        pipeline_start = time.perf_counter()

        try:

            # AGENT 1: REQUIREMENTS EXTRACTION
            requirements, elapsed = self.run_timed_agent(
                "Requirements Extractor",
                lambda: self.requirements_agent.extract_requirements(
                    client_description
                ),
                "Agent 1: Extracting client requirements...",
                10,
                progress_callback
            )

            results["requirements"] = requirements
            timings["requirements_extractor"] = round(elapsed, 2)

            # AGENT 2: GAP ANALYSIS
            gap_analysis, elapsed = self.run_timed_agent(
                "Gap Finder",
                lambda: self.gap_agent.analyze_gaps(requirements),
                "Agent 2: Identifying missing information...",
                25,
                progress_callback
            )

            results["gap_analysis"] = gap_analysis
            timings["gap_finder"] = round(elapsed, 2)

            # AGENT 3: SOLUTION DESIGN
            solution, elapsed = self.run_timed_agent(
                "Solution Designer",
                lambda: self.solution_agent.design_solution(
                    requirements,
                    gap_analysis
                ),
                "Agent 3: Designing the recommended solution...",
                40,
                progress_callback
            )

            results["solution"] = solution
            timings["solution_designer"] = round(elapsed, 2)

            # AGENT 4: ARCHITECTURE GENERATION
            architecture, elapsed = self.run_timed_agent(
                "Architecture Generator",
                lambda: self.architecture_agent.generate_architecture(
                    solution
                ),
                "Agent 4: Generating system architecture...",
                55,
                progress_callback
            )

            results["architecture"] = architecture
            timings["architecture_generator"] = round(elapsed, 2)

            # AGENT 5: COST AND EFFORT ESTIMATION
            estimation, elapsed = self.run_timed_agent(
                "Cost and Effort Estimator",
                lambda: self.estimation_agent.estimate_project(
                    solution,
                    architecture
                ),
                "Agent 5: Estimating project cost and effort...",
                70,
                progress_callback
            )

            results["estimation"] = estimation
            timings["cost_effort_estimator"] = round(elapsed, 2)

            # AGENT 6: RISK ANALYSIS
            risk_assessment, elapsed = self.run_timed_agent(
                "Risk Analyst",
                lambda: self.risk_agent.assess_risks(
                    requirements,
                    gap_analysis,
                    solution,
                    architecture,
                    estimation
                ),
                "Agent 6: Evaluating project risks...",
                82,
                progress_callback
            )

            results["risk_assessment"] = risk_assessment
            timings["risk_analyst"] = round(elapsed, 2)

            # AGENT 7: CRITIC AND REVIEWER
            review, elapsed = self.run_timed_agent(
                "Critic Reviewer",
                lambda: self.critic_agent.review_blueprint(
                    requirements,
                    gap_analysis,
                    solution,
                    architecture,
                    estimation,
                    risk_assessment
                ),
                "Agent 7: Reviewing the complete blueprint...",
                92,
                progress_callback
            )

            results["review"] = review
            timings["critic_reviewer"] = round(elapsed, 2)

            # DETERMINISTIC CONSISTENCY CHECKS
            self.notify(
                progress_callback,
                "Running cross-agent consistency checks...",
                97
            )

            consistency_start = time.perf_counter()

            consistency_checks = self.run_consistency_checks(
                estimation,
                architecture,
                solution
            )

            consistency_elapsed = (
                time.perf_counter() - consistency_start
            )

            results["consistency_checks"] = consistency_checks

            timings["consistency_checks"] = round(
                consistency_elapsed, 2
            )

            # TOTAL EXECUTION TIME
            total_elapsed = time.perf_counter() - pipeline_start

            timings["total_execution_time"] = round(
                total_elapsed, 2
            )

            results["timings"] = timings

            # PRINT EXECUTION SUMMARY
            print("\n========== BLUEPRINTAI EXECUTION TIME ==========")

            for agent_name, duration in timings.items():
                print(f"{agent_name}: {duration:.2f} seconds")

            print(
                f"Total execution time: {total_elapsed:.2f} seconds"
            )

            print("================================================\n")

            self.notify(
                progress_callback,
                f"Blueprint completed in {total_elapsed:.1f} seconds!",
                100
            )

            return results

        except Exception as error:

            raise RuntimeError(
                f"Blueprint generation failed: {str(error)}"
            ) from error