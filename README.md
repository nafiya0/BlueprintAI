# BlueprintAI — AI Solution Architect Copilot

BlueprintAI is an AI-powered solution architecture assistant that turns a business idea or project description into a structured solution blueprint. It uses a multi-agent workflow powered by Google's Gemini models to help organize requirements, identify gaps, recommend a solution, generate a high-level architecture, estimate delivery effort, assess risks, and review the resulting blueprint.

**Live demo:** https://blueprintai.streamlit.app  
**GitHub repository:** https://github.com/nafiya0/BlueprintAI

> BlueprintAI is a decision-support tool. Its generated requirements, estimates, risks, and architecture are preliminary and should be reviewed with project stakeholders and qualified engineers before implementation.

---

## What it does

Provide a project name and describe the business problem, users, goals, and expected features. BlueprintAI processes the description through seven specialized agents and presents the results in a single workspace.

The generated blueprint can include:

- Structured business and functional requirements
- Technical requirements, constraints, and success metrics
- Missing information and stakeholder clarification questions
- A recommended solution and its rationale
- High-level architecture components and their responsibilities
- Architecture connections, data flows, and a Mermaid diagram
- Development effort, timeline, and cost estimates
- Project risks, impact, and mitigation strategies
- A quality review with findings and recommended next steps
- Cross-agent consistency checks

The application also supports saving and reopening project work, refining a project description through clarification, and exporting a solution blueprint as a PDF.

## Screenshots

### 1. BlueprintAI workspace

The main workspace where users describe a business problem and start generating a solution blueprint.

![BlueprintAI workspace](assets/screenshots/01-home.webp)

### 2. Blueprint overview

A consolidated project intelligence dashboard showing the review status, quality score, overall risk, readiness, and executive summary.

![Blueprint overview](assets/screenshots/02-blueprint-overview.webp)

### 3. Generated solution architecture

The architecture view presents the system components and explains the responsibility of each component.

![Generated solution architecture](assets/screenshots/03-architecture.webp)

### 4. Risk assessment

The risk intelligence view highlights the overall project risk, key concerns, and risk distribution.

![Risk assessment](assets/screenshots/04-risk-assessment.webp)

## Multi-agent workflow

BlueprintAI coordinates seven agents in sequence:

| Agent | Responsibility |
|---|---|
| 1. Requirements Extractor | Converts the project description into structured business, functional, and technical requirements. |
| 2. Gap Finder | Identifies missing information, assumptions, dependencies, and questions that should be clarified. |
| 3. Solution Designer | Recommends a solution approach, core capabilities, and architecture direction. |
| 4. Architecture Generator | Produces architecture components, responsibilities, connections, data flows, and a Mermaid diagram. |
| 5. Cost & Effort Estimator | Estimates development effort, delivery timelines, and indicative costs. |
| 6. Risk Analyst | Identifies project risks, their likelihood and impact, and possible mitigation strategies. |
| 7. Critic Reviewer | Reviews the generated outputs for quality, alignment, gaps, and issues requiring attention. |

The pipeline also runs deterministic consistency checks, including development-effort consistency, solution-to-architecture alignment, diagram availability, connection integrity, requirement coverage heuristics, and component interface completeness.

### Workflow at a glance

```text
Project Description
        |
        v
Requirements Extractor
        |
        v
Gap Finder
        |
        v
Solution Designer
        |
        v
Architecture Generator
        |
        v
Cost & Effort Estimator
        |
        v
Risk Analyst
        |
        v
Critic Reviewer
        |
        v
Consistency Checks
        |
        v
Solution Blueprint + PDF Report
```

## Technology stack

- **Python** — application and agent orchestration
- **Streamlit** — interactive web application
- **Google Gemini API (google-genai)** — LLM-powered agent responses
- **Pydantic** — structured output validation
- **Pandas** — data handling in the application
- **ReportLab** — PDF blueprint generation
- **Mermaid** — architecture diagram representation

## Repository structure

```text
BlueprintAI/
├── agents/
│   ├── requirements_extractor.py
│   ├── gap_finder.py
│   ├── solution_designer.py
│   ├── architecture_generator.py
│   ├── estimator.py
│   ├── risk_analyst.py
│   └── critic_reviewer.py
├── core/
│   └── llm_client.py
├── assets/
│   └── screenshots/
│       ├── 01-home.webp
│       ├── 02-blueprint-overview.webp
│       ├── 03-architecture.webp
│       └── 04-risk-assessment.webp
├── app.py
├── pipeline.py
├── project_history.py
├── requirements.txt
├── test_architecture.py
├── test_critic_reviewer.py
├── test_estimator.py
├── test_gap_finder.py
├── test_gemini.py
├── test_pipeline.py
├── test_requirements.py
├── test_risk_analyst.py
├── test_solution.py
└── .gitignore
```

## Run locally

### 1. Clone the repository

```bash
git clone https://github.com/nafiya0/BlueprintAI.git
cd BlueprintAI
```

### 2. Create and activate a virtual environment

**Windows PowerShell:**

```powershell
python -m venv venv
.\\venv\\Scripts\\Activate.ps1
```

**macOS / Linux:**

```bash
python -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=your_available_gemini_model
```

Use a Gemini model available to your API account. Keep your API key private. Do not commit the `.env` file or place API keys in source code.

For Streamlit Community Cloud, configure `GEMINI_API_KEY` and `GEMINI_MODEL` in the app's Secrets settings instead of committing credentials.

### 5. Start the application

```bash
streamlit run app.py
```

Streamlit will print a local address in the terminal, usually `http://localhost:8501`.

## Example use case

A small delivery business wants a system for assigning orders to delivery staff, tracking delivery status, managing inventory, and reviewing business performance.

BlueprintAI can use this description to produce a structured set of requirements, identify unanswered questions (such as integration needs and offline operation), recommend a solution approach, describe architecture components and data flows, estimate delivery effort, assess risks, and review the generated blueprint.

## Reliability and validation

- Agent execution includes bounded retries for selected temporary Gemini availability and rate-limit errors.
- The LLM client requests JSON responses and validates JSON before passing results to agents.
- Architecture generation includes a syntax-repair attempt when an LLM response cannot be parsed as JSON.
- Pydantic models are used to validate structured agent outputs.
- The pipeline performs deterministic cross-agent checks.

Some checks, especially requirement coverage, use keyword-based heuristics. They are useful for surfacing possible omissions but are not a substitute for semantic review or human validation. Generated estimates and architecture recommendations are indicative, not guarantees.

## Current limitations

- Output quality depends on the completeness and clarity of the project description and the selected Gemini model.
- External integrations, infrastructure choices, compliance needs, and business rules may require stakeholder clarification.
- Automated consistency checks cannot prove that an architecture is complete or correct.
- Cost and timeline estimates depend on assumptions such as region, team composition, scope, and vendor rates.
- Generated blueprints should be reviewed before being used as implementation specifications.

## Future improvements

- Stronger semantic requirement-to-component traceability
- More comprehensive automated contradiction detection across agent outputs
- Additional architecture diagram export formats
- Expanded automated tests and evaluation against a wider set of business scenarios

## Author

Developed as an AI engineering portfolio project to explore LLM integration, multi-agent workflows, structured generation, validation, and practical solution architecture.

---

**Built with Python, Streamlit, and Google Gemini.**
