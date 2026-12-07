import os
import streamlit as st

# Load Streamlit Community Cloud secrets into environment variables
# so the existing agents can read them with os.getenv().
try:
    if "GEMINI_API_KEY" in st.secrets:
        os.environ["GEMINI_API_KEY"] = str(st.secrets["GEMINI_API_KEY"])
    if "GEMINI_MODEL" in st.secrets:
        os.environ["GEMINI_MODEL"] = str(st.secrets["GEMINI_MODEL"])
except Exception:
    # Local development can continue using the project's .env file.
    pass
import streamlit.components.v1 as components
import pandas as pd
import json
import re
import html
import io
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pipeline import BlueprintPipeline

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    KeepTogether, HRFlowable
)


# ============================================================
# PROJECT HISTORY STORAGE (EMBEDDED IN APP.PY)
# ============================================================

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECTS_DIR = Path(__file__).resolve().parent / "project_history"


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _json_safe(value: Any) -> Any:
    """Convert Pydantic models and nested objects into JSON-safe values."""
    if hasattr(value, "model_dump"):
        return _json_safe(value.model_dump(mode="json"))
    if hasattr(value, "dict") and callable(value.dict):
        try:
            return _json_safe(value.dict())
        except Exception:
            pass
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(item) for item in value]
    if hasattr(value, "isoformat") and callable(value.isoformat):
        try:
            return value.isoformat()
        except Exception:
            pass
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _project_path(project_id: str) -> Path:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", str(project_id))
    if not safe_id:
        raise ValueError("Invalid project ID.")
    return PROJECTS_DIR / f"{safe_id}.json"


def save_project(
    project_name: str,
    original_description: str,
    updated_description: str,
    results: Any,
    generation_count: int = 1,
    clarification_history: list | None = None,
    project_id: str | None = None,
) -> str:
    """Create or update a saved project and return its stable ID."""
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    project_id = project_id or uuid.uuid4().hex
    path = _project_path(project_id)
    created_at = _now()

    existing = {}
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            existing = {}

    payload = {
        "project_id": project_id,
        "project_name": str(project_name).strip() or "Untitled project",
        "original_description": str(original_description or ""),
        "updated_description": str(updated_description or ""),
        "results": _json_safe(results),
        "generation_count": int(generation_count or 1),
        "clarification_history": _json_safe(clarification_history or []),
        "created_at": existing.get("created_at", created_at),
        "updated_at": created_at,
    }

    temporary_path = path.with_suffix(".tmp")
    temporary_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary_path.replace(path)
    return project_id


def list_projects() -> list[dict]:
    """Return lightweight project metadata, newest update first."""
    if not PROJECTS_DIR.exists():
        return []

    projects = []
    for path in PROJECTS_DIR.glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            projects.append({
                "project_id": data.get("project_id", path.stem),
                "project_name": data.get("project_name", "Untitled project"),
                "created_at": data.get("created_at", ""),
                "updated_at": data.get("updated_at", ""),
                "generation_count": data.get("generation_count", 1),
            })
        except (json.JSONDecodeError, OSError):
            continue

    return sorted(
        projects,
        key=lambda item: item.get("updated_at", ""),
        reverse=True,
    )


def load_project(project_id: str) -> dict | None:
    """Load a complete project record by ID."""
    path = _project_path(project_id)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or "results" not in data:
            return None
        return data
    except (json.JSONDecodeError, OSError):
        return None


def delete_project(project_id: str) -> bool:
    """Delete a saved project. Returns True if a file was removed."""
    path = _project_path(project_id)
    if not path.exists():
        return False
    path.unlink()
    return True


# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="BlueprintAI | Solution Architect Copilot",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
# SESSION STATE
# ============================================================

DEFAULTS = {
    "blueprint_results": None,
    "project_name": "",
    "original_description": "",
    "updated_description": "",
    "clarification_history": [],
    "generation_count": 0,
    "active_project_id": None,
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ============================================================
# DARK GLASSMORPHISM THEME
# ============================================================

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display:ital@0;1&family=Manrope:wght@400;500;600;700;800&display=swap');

    :root {
        --bg: #080d1c;
        --panel: #111a31;
        --panel2: #151f3b;
        --line: rgba(148,163,184,.16);
        --text: #edf2ff;
        --muted: #9aa8c7;
        --purple: #8b5cf6;
        --pink: #ec4899;
        --blue: #38bdf8;
    }

    html, body, [class*="css"] {
        font-family: 'Manrope', sans-serif;
    }

    .stApp {
        background:
          radial-gradient(circle at 12% 5%, rgba(99,102,241,.18), transparent 28%),
          radial-gradient(circle at 88% 12%, rgba(236,72,153,.12), transparent 25%),
          linear-gradient(135deg, #080d1c 0%, #0b1226 55%, #10152d 100%);
        color: var(--text);
    }

    [data-testid="stHeader"] {
        background: rgba(8,13,28,.75);
    }

    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0c1429 0%, #101a34 100%);
        border-right: 1px solid var(--line);
    }

    [data-testid="stSidebar"] * {
        color: #dce5ff;
    }

    .block-container {
        max-width: 1500px;
        padding-top: 2rem;
        padding-bottom: 3rem;
    }

    h1, h2, h3 {
        font-family: 'DM Serif Display', Georgia, serif !important;
        color: #f4f6ff !important;
        letter-spacing: -.35px;
    }

    p, label, li, [data-testid="stMarkdownContainer"] {
        color: #d4def5;
    }

    .hero {
        padding: 30px 34px;
        border: 1px solid rgba(167,139,250,.28);
        border-radius: 24px;
        background:
          radial-gradient(circle at 85% 15%, rgba(236,72,153,.30), transparent 32%),
          radial-gradient(circle at 15% 90%, rgba(124,58,237,.30), transparent 38%),
          linear-gradient(115deg, rgba(22,18,55,.98), rgba(66,36,115,.94) 58%, rgba(91,33,92,.92));
        box-shadow: 0 18px 55px rgba(0,0,0,.24);
        margin-bottom: 26px;
    }

    .hero h1 {
        font-size: 38px;
        margin: 0 0 6px 0;
        color: white !important;
    }

    .hero p {
        color: #e3e9ff;
        margin: 5px 0;
    }

    .eyebrow {
        color: #c4b5fd !important;
        text-transform: uppercase;
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 2px;
    }

    .metric-card {
        background: linear-gradient(145deg, rgba(25,36,67,.96), rgba(16,25,49,.96));
        border: 1px solid rgba(148,163,184,.18);
        border-radius: 18px;
        padding: 18px 20px;
        min-height: 116px;
        box-shadow: 0 10px 28px rgba(0,0,0,.16);
    }

    .metric-label {
        color: #9eacce;
        font-size: 12px;
        margin-bottom: 9px;
    }

    .metric-value {
        color: #f8faff;
        font-family: 'Manrope', sans-serif;
        font-size: 27px;
        font-weight: 700;
        line-height: 1.2;
    }

    .metric-sub {
        color: #9eacce;
        font-size: 11px;
        margin-top: 7px;
    }

    .glass-card {
        background: rgba(17,26,49,.82);
        border: 1px solid rgba(148,163,184,.16);
        border-radius: 18px;
        padding: 20px;
        margin-bottom: 15px;
        box-shadow: 0 10px 28px rgba(0,0,0,.12);
    }

    .pill {
        display: inline-block;
        padding: 5px 11px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 700;
        background: rgba(139,92,246,.18);
        color: #c4b5fd;
        border: 1px solid rgba(139,92,246,.3);
    }

    .small-muted {
        color: #9aa8c7;
        font-size: 12px;
    }

    div[data-testid="stTextInput"] input,
    div[data-testid="stTextArea"] textarea {
        background: #111a31 !important;
        color: #f4f6ff !important;
        border: 1px solid rgba(148,163,184,.25) !important;
        border-radius: 12px !important;
    }

    div[data-testid="stButton"] button,
    div[data-testid="stFormSubmitButton"] button {
        background: linear-gradient(100deg, #7c3aed, #db2777);
        color: white;
        border: 0;
        border-radius: 12px;
        font-weight: 700;
        min-height: 43px;
        box-shadow: 0 7px 22px rgba(124,58,237,.22);
    }

    div[data-testid="stButton"] button:hover,
    div[data-testid="stFormSubmitButton"] button:hover {
        border: 1px solid rgba(255,255,255,.35);
        color: white;
        filter: brightness(1.1);
    }

    button[data-baseweb="tab"] {
        color: #aebbd8 !important;
        font-weight: 600;
    }

    button[data-baseweb="tab"][aria-selected="true"] {
        color: #d8b4fe !important;
    }

    /* Expander cards: keep both the header and body dark, with readable text. */
    [data-testid="stExpander"] {
        background: #111a31 !important;
        border: 1px solid rgba(148,163,184,.24) !important;
        border-radius: 12px !important;
        overflow: hidden;
    }

    /* Expander heading is darker; expanded content keeps the original panel colour. */
    [data-testid="stExpander"] details {
        background: #151f3b !important;
        color: #f4f6ff !important;
    }

    [data-testid="stExpander"] details > summary {
        background: #0d1730 !important;
        color: #f4f6ff !important;
        border-radius: 10px !important;
    }

    [data-testid="stExpander"] details > summary p,
    [data-testid="stExpander"] details > summary span,
    [data-testid="stExpander"] details > summary svg,
    [data-testid="stExpander"] details > summary div {
        color: #f4f6ff !important;
        fill: #f4f6ff !important;
    }

    [data-testid="stExpander"] [data-testid="stMarkdownContainer"],
    [data-testid="stExpander"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stExpander"] [data-testid="stMarkdownContainer"] li {
        color: #e6edff !important;
    }

    .readiness-summary {
        background: #151f3b !important;
        color: #e6edff !important;
        border: 1px solid rgba(148,163,184,.22);
        border-radius: 12px;
        padding: 16px 18px;
        line-height: 1.7;
        margin: 8px 0 20px 0;
    }

    .readiness-summary * {
        color: #e6edff !important;
    }

    /* Dark, readable export/download button. */
    div[data-testid="stDownloadButton"] button {
        background: linear-gradient(100deg, #39266f, #6b285f) !important;
        color: #ffffff !important;
        border: 1px solid rgba(196,181,253,.45) !important;
        border-radius: 12px !important;
        font-weight: 700 !important;
        min-height: 45px;
        box-shadow: 0 7px 22px rgba(0,0,0,.22);
    }

    div[data-testid="stDownloadButton"] button:hover {
        background: linear-gradient(100deg, #4c3290, #87336f) !important;
        color: #ffffff !important;
        border-color: rgba(255,255,255,.55) !important;
    }

    div[data-testid="stDownloadButton"] button p,
    div[data-testid="stDownloadButton"] button span,
    div[data-testid="stDownloadButton"] button svg {
        color: #ffffff !important;
        fill: #ffffff !important;
    }

    [data-testid="stDataFrame"] {
        border: 1px solid rgba(148,163,184,.16);
        border-radius: 12px;
        overflow: hidden;
    }

    hr {
        border-color: rgba(148,163,184,.16);
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# PROFESSIONAL PDF REPORT GENERATION
# ============================================================

def pdf_safe(value):
    """Convert nested agent output into clean, readable text for PDF."""
    value = _json_safe(value)
    if value is None or value == "":
        return "Not provided"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, dict):
        parts = []
        for key, item in value.items():
            label = str(key).replace("_", " ").title()
            parts.append(f"<b>{html.escape(label)}:</b> {pdf_safe(item)}")
        return "<br/>".join(parts)
    if isinstance(value, (list, tuple, set)):
        if not value:
            return "Not provided"
        return "<br/>".join(f"• {pdf_safe(item)}" for item in value)
    return html.escape(str(value)).replace("\n", "<br/>")


def build_blueprint_pdf(project_name, generation_count, results):
    """Build a concise, structured PDF containing decision-relevant findings."""
    data = _json_safe(results or {})
    requirements = data.get("requirements", {}) or {}
    gaps = data.get("gap_analysis", {}) or {}
    solution = data.get("solution", {}) or {}
    architecture = data.get("architecture", {}) or {}
    estimation = data.get("estimation", {}) or {}
    risks = data.get("risk_assessment", {}) or {}
    review = data.get("review", {}) or {}
    recommended = solution.get("recommended_solution", {}) or {}

    buffer = io.BytesIO()
    navy = colors.HexColor("#172554")
    purple = colors.HexColor("#6D4AFF")
    pale = colors.HexColor("#EEF2FF")
    ink = colors.HexColor("#1F2937")
    muted = colors.HexColor("#64748B")
    line = colors.HexColor("#D8DEEA")

    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        rightMargin=18*mm, leftMargin=18*mm,
        topMargin=19*mm, bottomMargin=18*mm,
        title=f"{project_name} - Solution Blueprint",
        author="BlueprintAI",
    )
    base = getSampleStyleSheet()
    styles = {
        "title": ParagraphStyle("BPTitle", parent=base["Title"], fontName="Helvetica-Bold", fontSize=23, leading=28, textColor=navy, alignment=TA_LEFT, spaceAfter=5),
        "subtitle": ParagraphStyle("BPSubtitle", parent=base["Normal"], fontSize=9, leading=13, textColor=muted, spaceAfter=12),
        "section": ParagraphStyle("BPSection", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=13, leading=17, textColor=navy, spaceBefore=13, spaceAfter=7, keepWithNext=True),
        "sub": ParagraphStyle("BPSub", parent=base["Heading3"], fontName="Helvetica-Bold", fontSize=9.5, leading=13, textColor=purple, spaceBefore=7, spaceAfter=3, keepWithNext=True),
        "body": ParagraphStyle("BPBody", parent=base["BodyText"], fontName="Helvetica", fontSize=8.6, leading=12.5, textColor=ink, spaceAfter=5),
        "small": ParagraphStyle("BPSmall", parent=base["BodyText"], fontSize=7.5, leading=10, textColor=muted),
        "bullet": ParagraphStyle("BPBullet", parent=base["BodyText"], fontSize=8.3, leading=11.5, leftIndent=10, firstLineIndent=-7, textColor=ink, spaceAfter=3),
    }
    story = []

    def para(value, style="body"):
        text = pdf_safe(value)
        if text == "Not provided":
            return None
        return Paragraph(text, styles[style])

    def add_section(title):
        story.append(Paragraph(html.escape(title), styles["section"]))
        story.append(HRFlowable(width="100%", thickness=0.7, color=line, spaceAfter=6))

    def add_field(label, value):
        item = para(value)
        if item:
            story.append(Paragraph(f"<b>{html.escape(label)}:</b>", styles["body"]))
            story.append(item)

    def add_list(title, items, limit=7, detail_keys=None):
        if not isinstance(items, list) or not items:
            return
        story.append(Paragraph(html.escape(title), styles["sub"]))
        for item in items[:limit]:
            if isinstance(item, dict):
                if detail_keys:
                    selected = {k: item.get(k) for k in detail_keys if item.get(k) not in (None, "", [])}
                    text = selected if selected else item
                else:
                    text = item
            else:
                text = item
            story.append(Paragraph("• " + pdf_safe(text), styles["bullet"]))
        if len(items) > limit:
            story.append(Paragraph(f"{len(items) - limit} additional item(s) omitted for brevity.", styles["small"]))

    # Cover / executive snapshot
    story.append(Paragraph("BLUEPRINTAI", ParagraphStyle("Brand", parent=styles["small"], fontName="Helvetica-Bold", textColor=purple, fontSize=9, spaceAfter=7)))
    story.append(Paragraph(html.escape(str(project_name or "Untitled Project")), styles["title"]))
    story.append(Paragraph("Solution Architecture & Delivery Blueprint", styles["subtitle"]))
    story.append(Paragraph(f"Generated {datetime.now().strftime('%d %B %Y')}  ·  Version {int(generation_count or 1)}", styles["small"]))
    story.append(Spacer(1, 10))

    score = review.get("overall_quality_score", review.get("score", review.get("quality_score", "N/A")))
    snapshot = [
        ["QUALITY SCORE", "REVIEW STATUS", "OVERALL RISK", "READINESS"],
        [str(score) + (" / 100" if str(score).isdigit() else ""), str(review.get("review_status", "N/A")), str(risks.get("overall_risk_level", "N/A")), str(review.get("implementation_readiness", "N/A"))],
    ]
    table = Table(snapshot, colWidths=[42*mm, 42*mm, 42*mm, 42*mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), navy), ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("BACKGROUND", (0,1), (-1,1), pale), ("TEXTCOLOR", (0,1), (-1,1), ink),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"), ("FONTNAME", (0,1), (-1,1), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 7.5), ("LEADING", (0,0), (-1,-1), 10),
        ("ALIGN", (0,0), (-1,-1), "CENTER"), ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING", (0,0), (-1,-1), 8), ("BOTTOMPADDING", (0,0), (-1,-1), 8),
        ("BOX", (0,0), (-1,-1), 0.6, line), ("INNERGRID", (0,0), (-1,-1), 0.4, line),
    ]))
    story.append(table)

    summary = review.get("executive_summary") or gaps.get("readiness_summary")
    if summary:
        add_section("Executive Summary")
        story.append(para(summary))

    add_section("1. Business Requirements")
    for key, label in [
        ("business_goal", "Business goal"), ("business_problem", "Business problem"),
        ("stakeholders", "Key stakeholders"), ("functional_requirements", "Functional requirements"),
        ("technical_requirements", "Technical requirements"), ("constraints", "Constraints"),
        ("success_metrics", "Success metrics"),
    ]:
        value = requirements.get(key)
        if value:
            add_field(label, value)

    add_section("2. Discovery & Clarifications")
    if gaps.get("readiness_summary"):
        add_field("Readiness summary", gaps.get("readiness_summary"))
    add_list("Critical gaps", gaps.get("critical_gaps", []), limit=6)
    add_list("Priority clarification questions", gaps.get("clarification_questions", []), limit=6,
             detail_keys=["question", "priority", "reason", "impact_if_unanswered"])

    add_section("3. Recommended Solution")
    add_field("Solution", recommended.get("solution_name"))
    add_field("Solution type", recommended.get("solution_type"))
    add_field("Description", recommended.get("description"))
    add_field("Rationale", recommended.get("reasoning"))
    add_field("Recommendation confidence", solution.get("recommendation_confidence"))
    add_list("Core capabilities / workflow", recommended.get("workflow_steps", []), limit=7)
    add_list("Key benefits", recommended.get("benefits", []), limit=5)
    add_list("Important limitations / prerequisites", (recommended.get("limitations", []) or []) + (recommended.get("prerequisites", []) or []), limit=6)

    add_section("4. High-Level Architecture")
    add_field("Architecture overview", architecture.get("architecture_overview"))
    components_list = architecture.get("components", [])
    add_list("Main components", components_list, limit=9,
             detail_keys=["name", "component_name", "purpose", "description", "technology", "responsibility"])
    add_list("Key data-flow steps", architecture.get("data_flow_steps", []), limit=7)
    add_list("Security considerations", architecture.get("security_considerations", []), limit=6)
    if architecture.get("unresolved_dependencies"):
        add_list("Unresolved dependencies", architecture.get("unresolved_dependencies", []), limit=5)

    add_section("5. Delivery Estimate")
    for key, label in [
        ("project_complexity", "Project complexity"), ("total_development_effort", "Estimated development effort"),
        ("estimated_mvp_timeline", "MVP timeline"), ("estimated_full_project_timeline", "Full project timeline"),
        ("estimated_total_cost", "Estimated total cost"), ("estimation_confidence", "Estimation confidence"),
    ]:
        if estimation.get(key) not in (None, "", []):
            add_field(label, estimation.get(key))
    add_list("Major development phases", estimation.get("development_phases", []), limit=7,
             detail_keys=["phase", "name", "description", "duration", "effort"])
    add_list("Cost assumptions / caveats", estimation.get("cost_assumptions", []), limit=5)

    add_section("6. Risk Assessment")
    add_field("Overall risk level", risks.get("overall_risk_level"))
    add_field("Top risk summary", risks.get("top_risk_summary"))
    add_list("Priority risks", risks.get("risks", []), limit=8,
             detail_keys=["risk_id", "category", "title", "description", "likelihood", "impact", "severity", "mitigation_strategy", "owner_role"])
    add_list("Recommended risk actions", risks.get("recommended_actions", []), limit=6)

    add_section("7. Quality Review & Next Steps")
    add_field("Review status", review.get("review_status"))
    add_field("Implementation readiness", review.get("implementation_readiness"))
    add_field("Reviewer summary", review.get("executive_summary"))
    add_list("Strengths", review.get("strengths", []), limit=5)
    add_list("Important review issues", review.get("issues", []), limit=7,
             detail_keys=["issue_id", "category", "severity", "description", "recommended_fix"])
    add_list("Recommended improvements", review.get("recommended_improvements", []), limit=6)
    add_list("Outstanding information", review.get("missing_information", []), limit=5)

    story.append(Spacer(1, 14))
    story.append(HRFlowable(width="100%", thickness=0.7, color=line, spaceAfter=6))
    story.append(Paragraph("Prepared by BlueprintAI · AI Solution Architect Copilot", styles["small"]))
    story.append(Paragraph("Estimates and architecture recommendations are preliminary and should be validated with project stakeholders before implementation.", styles["small"]))

    def page_footer(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(muted)
        canvas.drawString(18*mm, 10*mm, "CONFIDENTIAL · SOLUTION BLUEPRINT")
        canvas.drawRightString(A4[0] - 18*mm, 10*mm, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=page_footer, onLaterPages=page_footer)
    buffer.seek(0)
    return buffer.getvalue()


# ============================================================
# UTILITIES
# ============================================================

def to_dict(value):
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if isinstance(value, dict):
        return value
    return value


def get_data(results, key, default=None):
    if not results:
        return default
    value = results.get(key, default)
    return to_dict(value)


def show_list(items, empty_message="No information available yet."):
    if not items:
        st.caption(empty_message)
        return
    for item in items:
        if isinstance(item, dict):
            label = item.get("name") or item.get("title") or item.get("question") or ""
            detail = item.get("description") or item.get("data_flow") or ""
            if label:
                st.markdown(f"**{label}**")
            if detail:
                st.write(detail)
            for k, v in item.items():
                if k not in {"name", "title", "question", "description", "data_flow"}:
                    st.markdown(f"- **{k.replace('_', ' ').title()}:** {v}")
        else:
            st.markdown(f"• {item}")


def show_fields(data, skip=None):
    if not isinstance(data, dict):
        st.write(data)
        return
    skip = set(skip or [])
    for key, value in data.items():
        if key in skip:
            continue
        title = key.replace("_", " ").title()
        if isinstance(value, list):
            with st.expander(title, expanded=True):
                show_list(value)
        elif isinstance(value, dict):
            with st.expander(title, expanded=True):
                show_fields(value)
        else:
            st.markdown(f"**{title}**")
            st.write(value if value not in (None, "") else "Not provided")


def metric_card(label, value, sub="", icon="✦"):
    st.markdown(
        f"""
        <div class="metric-card">
          <div class="metric-label">{icon} &nbsp; {label}</div>
          <div class="metric-value">{value}</div>
          <div class="metric-sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def risk_badge(level):
    palette = {
        "Critical": ("#fca5a5", "rgba(220,38,38,.18)"),
        "High": ("#fdba74", "rgba(234,88,12,.18)"),
        "Medium": ("#fde68a", "rgba(202,138,4,.18)"),
        "Low": ("#86efac", "rgba(22,163,74,.18)"),
    }
    fg, bg = palette.get(level, ("#cbd5e1", "rgba(148,163,184,.15)"))
    return f'<span style="color:{fg};background:{bg};padding:4px 10px;border-radius:20px;font-size:11px;font-weight:700">{level}</span>'


def render_architecture_visual(architecture):
    # Render a dependable architecture visual using native HTML/CSS (no Mermaid CDN).
    architecture = to_dict(architecture) or {}
    raw_components = architecture.get("components", [])
    raw_connections = architecture.get("connections", [])

    component_items = []
    for item in raw_components:
        item = to_dict(item)
        if isinstance(item, dict):
            name = html.escape(str(item.get("name", "Component")))
            responsibility = html.escape(str(item.get("responsibility", "")))
            component_items.append((name, responsibility))

    if not component_items:
        st.info("Architecture components are not available to draw yet.")
        return

    nodes_html = []
    for index, (name, responsibility) in enumerate(component_items, start=1):
        nodes_html.append(
            f'''<div class="arch-node">
                  <div class="arch-node-index">COMPONENT {index}</div>
                  <div class="arch-node-title">{name}</div>
                  <div class="arch-node-description">{responsibility}</div>
                </div>'''
        )

    connection_items = []
    for item in raw_connections:
        item = to_dict(item)
        if isinstance(item, dict):
            source = html.escape(str(item.get("source", "Component")))
            target = html.escape(str(item.get("target", "Component")))
            flow = html.escape(str(item.get("data_flow", "")))
            connection_items.append(
                f'''<div class="arch-connection">
                      <span class="arch-endpoint">{source}</span>
                      <span class="arch-arrow">→</span>
                      <span class="arch-endpoint">{target}</span>
                      <span class="arch-flow">{flow}</span>
                    </div>'''
            )

    connections_html = "".join(connection_items)
    if not connections_html:
        connections_html = (
            '<div class="arch-empty">No explicit connections were supplied. '
            'The components are shown in their generated order.</div>'
        )

    visual_html = f'''<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
* {{ box-sizing: border-box; }}
body {{ margin: 0; padding: 12px; background: #0e1830; color: #edf2ff;
       font-family: Arial, sans-serif; }}
.arch-wrap {{ border: 1px solid #29385c; border-radius: 16px; padding: 20px;
              background: linear-gradient(145deg, #111a31, #151f3b); }}
.arch-title {{ color: #c4b5fd; text-transform: uppercase; letter-spacing: 1.5px;
               font-size: 11px; font-weight: 700; margin-bottom: 16px; }}
.arch-nodes {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
               gap: 14px; align-items: stretch; }}
.arch-node {{ min-height: 125px; padding: 16px; border-radius: 12px;
              border: 1px solid #7052bd; background: #202b4c;
              box-shadow: 0 8px 20px rgba(0,0,0,.18); }}
.arch-node-index {{ color: #c4b5fd; font-size: 10px; font-weight: 700;
                    letter-spacing: 1.2px; margin-bottom: 9px; }}
.arch-node-title {{ color: #ffffff; font-size: 15px; font-weight: 700;
                    line-height: 1.35; overflow-wrap: anywhere; }}
.arch-node-description {{ color: #cbd5e1; font-size: 12px; line-height: 1.5;
                          margin-top: 8px; overflow-wrap: anywhere; }}
.arch-connections-title {{ margin: 22px 0 10px; color: #c4b5fd; font-size: 12px;
                           font-weight: 700; letter-spacing: 1px; text-transform: uppercase; }}
.arch-connection {{ display: flex; align-items: center; flex-wrap: wrap; gap: 9px;
                    padding: 11px 13px; margin-top: 8px; border-radius: 10px;
                    background: #0d1730; border: 1px solid #29385c; }}
.arch-endpoint {{ color: #f1f5f9; font-size: 12px; font-weight: 700; }}
.arch-arrow {{ color: #c084fc; font-size: 20px; font-weight: 700; }}
.arch-flow {{ color: #aebbd8; font-size: 11px; flex-basis: 100%; }}
.arch-empty {{ color: #aebbd8; font-size: 12px; padding: 12px;
               background: #0d1730; border-radius: 10px; }}
</style>
</head>
<body>
  <div class="arch-wrap">
    <div class="arch-title">System components</div>
    <div class="arch-nodes">{''.join(nodes_html)}</div>
    <div class="arch-connections-title">Component connections and data flow</div>
    {connections_html}
  </div>
</body>
</html>'''
    components.html(visual_html, height=min(950, max(300, 205 + len(component_items) * 18 + len(connection_items) * 65)), scrolling=True)


def get_review_score(review):
    try:
        # The CriticReviewer model currently returns `score`.
        # Keep the other names as fallbacks for older saved results.
        value = review.get(
            "score",
            review.get("quality_score", review.get("overall_quality_score", 0)),
        )
        return max(0, min(100, int(value)))
    except (TypeError, ValueError, AttributeError):
        return 0


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:
    st.markdown(
        """
        <div style="padding:10px 4px 18px 4px">
          <div style="font-size:28px;font-weight:700;font-family:'DM Serif Display'">
            🏗️ Blueprint<span style="color:#c084fc">AI</span>
          </div>
          <div class="small-muted">AI Solution Architect Copilot</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.divider()
    st.markdown("### PROJECT HISTORY")
    saved_projects = list_projects()

    if not saved_projects:
        st.caption("Your saved projects will appear here.")
    else:
        st.caption(f"{len(saved_projects)} saved project(s)")
        for saved_project in saved_projects:
            project_id = saved_project["project_id"]
            project_label = saved_project.get("project_name", "Untitled project")
            updated_label = saved_project.get("updated_at", "")
            history_col, delete_col = st.columns([5, 1])
            with history_col:
                if st.button(
                    f"📁 {project_label}",
                    key=f"load_project_{project_id}",
                    use_container_width=True,
                    help=f"Open project · Last updated: {updated_label}",
                ):
                    loaded = load_project(project_id)
                    if loaded:
                        st.session_state.blueprint_results = loaded.get("results")
                        st.session_state.project_name = loaded.get("project_name", "Untitled project")
                        st.session_state.original_description = loaded.get("original_description", "")
                        st.session_state.updated_description = loaded.get("updated_description", "")
                        st.session_state.generation_count = loaded.get("generation_count", 1)
                        st.session_state.clarification_history = loaded.get("clarification_history", [])
                        st.session_state.active_project_id = loaded.get("project_id")
                        st.rerun()
                    else:
                        st.error("This saved project could not be opened.")
            with delete_col:
                if st.button("🗑️", key=f"delete_project_{project_id}", help="Delete this saved project"):
                    delete_project(project_id)
                    if st.session_state.active_project_id == project_id:
                        for state_key, default_value in DEFAULTS.items():
                            st.session_state[state_key] = default_value
                    st.rerun()

    if st.session_state.blueprint_results:
        if st.button("💾 Save current project", key="manual_save_project", use_container_width=True):
            saved_id = save_project(
                project_name=st.session_state.project_name,
                original_description=st.session_state.original_description,
                updated_description=st.session_state.updated_description,
                results=st.session_state.blueprint_results,
                generation_count=st.session_state.generation_count,
                clarification_history=st.session_state.clarification_history,
                project_id=st.session_state.active_project_id,
            )
            st.session_state.active_project_id = saved_id
            st.success("Project saved.")
            st.rerun()

    st.divider()
    st.markdown("### WORKSPACE")
    nav_items = [
        "✦ New Blueprint",
        "▦ Project Overview",
        "◈ Architecture",
        "⚠ Risk & Review",
    ]
    for item in nav_items:
        st.markdown(
            f"<div style='padding:9px 10px;margin:4px 0;border-radius:9px;background:rgba(139,92,246,.08);color:#dbeafe'>{item}</div>",
            unsafe_allow_html=True,
        )
    st.divider()
    st.divider()
    st.caption("Powered by Gemini · Streamlit · Python")
    if st.session_state.blueprint_results:
        st.success("Blueprint ready")
        st.caption(f"Project: {st.session_state.project_name}")
        st.caption(f"Generated: {st.session_state.generation_count} time(s)")
        if st.button("＋ Start a new project", use_container_width=True):
            for key, value in DEFAULTS.items():
                st.session_state[key] = value
            st.rerun()


# ============================================================
# HERO
# ============================================================

st.markdown(
    """
    <div class="hero">
      <div class="eyebrow">AI-POWERED SOLUTION DESIGN WORKSPACE</div>
      <h1>🏗️ BlueprintAI</h1>
      <p style="font-size:17px;font-weight:600">From business challenge to intelligent solution blueprint.</p>
      <p>A refined workspace for turning business challenges into clear solution designs, architecture plans, delivery estimates and actionable risk insights.</p>
    </div>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# PROJECT INPUT
# ============================================================

st.markdown("##  Create a new blueprint")
st.caption("Start with a clear business problem. You can enrich the blueprint later by answering clarification questions.")

with st.form("project_form", clear_on_submit=False):
    project_name = st.text_input(
        "PROJECT NAME",
        placeholder="e.g. AI Customer Support Assistant",
    )
    client_description = st.text_area(
        "CLIENT BUSINESS REQUIREMENTS",
        placeholder="Describe the business problem, objectives, users, current systems, constraints and expected outcomes...",
        height=150,
    )
    generate = st.form_submit_button("  Generate solution blueprint", use_container_width=True)

if generate:
    if not project_name.strip() or not client_description.strip():
        st.error("Please enter both a project name and the client requirements.")
    else:
        progress = st.progress(0)
        status = st.empty()

        def progress_callback(message, percent):
            progress.progress(max(0, min(100, int(percent))))
            status.markdown(f"<span style='color:#c4b5fd'>✦ {html.escape(str(message))}</span>", unsafe_allow_html=True)

        try:
            pipeline = BlueprintPipeline()
            with st.spinner("BlueprintAI is preparing your solution blueprint..."):
                output = pipeline.run_pipeline(
                    client_description,
                    progress_callback=progress_callback,
                )
            st.session_state.blueprint_results = output
            st.session_state.project_name = project_name.strip()
            st.session_state.original_description = client_description
            st.session_state.updated_description = client_description
            st.session_state.clarification_history = []
            st.session_state.generation_count = 1
            st.session_state.active_project_id = save_project(
                project_name=st.session_state.project_name,
                original_description=client_description,
                updated_description=client_description,
                results=output,
                generation_count=1,
                clarification_history=[],
                project_id=st.session_state.active_project_id,
            )
            progress.progress(100)
            status.success("Blueprint generated successfully.")
            st.rerun()
        except Exception as exc:
            st.error(f"Blueprint generation failed: {exc}")


# ============================================================
# RESULTS DASHBOARD
# ============================================================

results = st.session_state.blueprint_results

if not results:
    st.markdown(
        """
        <div class="glass-card">
          <div style="font-size:18px;font-weight:700;color:#f8fafc">Welcome to your solution workspace</div>
          <p style="color:#9aa8c7;margin-bottom:16px">Your generated blueprint will appear here, with project insights, architecture, estimates and risk intelligence.</p>
          <span class="pill">SOLUTION DESIGN</span>
          &nbsp; <span class="pill">END-TO-END BLUEPRINT</span>
          &nbsp; <span class="pill">AI QUALITY REVIEW</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
else:
    requirements = get_data(results, "requirements", {}) or {}
    gaps = get_data(results, "gap_analysis", {}) or {}
    solution = get_data(results, "solution", {}) or {}
    architecture = get_data(results, "architecture", {}) or {}
    estimation = get_data(results, "estimation", {}) or {}
    risks_data = get_data(results, "risk_assessment", {}) or {}
    review = get_data(results, "review", {}) or {}
    checks = results.get("consistency_checks", [])

    if not isinstance(review, dict):
        review = {}
    if not isinstance(risks_data, dict):
        risks_data = {}
    if not isinstance(solution, dict):
        solution = {}
    if not isinstance(estimation, dict):
        estimation = {}
    if not isinstance(architecture, dict):
        architecture = {}
    if not isinstance(gaps, dict):
        gaps = {}
    if not isinstance(requirements, dict):
        requirements = {}

    recommended = solution.get("recommended_solution", {}) or {}
    if not isinstance(recommended, dict):
        recommended = {}

    score = get_review_score(review)
    review_status = review.get("review_status", "Not available")
    risk_level = risks_data.get("overall_risk_level", "Not available")
    readiness = review.get("implementation_readiness", "Not available")
    effort = estimation.get("total_development_effort", "Not available")
    mvp = estimation.get("estimated_mvp_timeline", "Not available")

    st.markdown("## 📊 Project intelligence")
    st.caption(f"PROJECT / {st.session_state.project_name.upper()}")

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        metric_card("QUALITY SCORE", f"{score}<span style='font-size:14px;color:#9aa8c7'> / 100</span>", "Critic & Reviewer", "◉")
    with m2:
        metric_card("REVIEW STATUS", review_status, "Blueprint validation", "✧")
    with m3:
        metric_card("OVERALL RISK", risk_level, "Risk Analyst assessment", "⚠")
    with m4:
        metric_card("READINESS", readiness, "Implementation readiness", "◈")

    st.markdown("<br>", unsafe_allow_html=True)
    summary = review.get("executive_summary", "No executive summary available.")
    st.markdown(
        f"<div class='glass-card'><div class='eyebrow'>EXECUTIVE SUMMARY</div><div style='color:#dbe5ff;line-height:1.7'>{html.escape(str(summary))}</div></div>",
        unsafe_allow_html=True,
    )

    tab_overview, tab_requirements, tab_gaps, tab_clarify, tab_solution, tab_arch, tab_est, tab_risk, tab_review = st.tabs(
        ["Overview", "Requirements", "Gap Analysis", "Clarifications", "Solution Design", "Architecture", "Estimation", "Risk Assessment", "Critic Review"]
    )

    # --------------------------------------------------------
    # OVERVIEW
    # --------------------------------------------------------
    with tab_overview:
        st.markdown("### Solution snapshot")
        a, b = st.columns([1.25, 1])
        with a:
            st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
            st.markdown("**Recommended solution**")
            st.markdown(f"### {recommended.get('solution_name', 'Solution not specified')}")
            st.write(recommended.get("description", "No description available."))
            st.markdown(f"<span class='pill'>{html.escape(str(recommended.get('solution_type', 'Not specified')))}</span>", unsafe_allow_html=True)
            st.markdown("</div>", unsafe_allow_html=True)
        with b:
            st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
            st.markdown("**Delivery snapshot**")
            st.markdown(f"**Complexity:** {estimation.get('project_complexity', 'Not available')}")
            st.markdown(f"**Development effort:** {effort}")
            st.markdown(f"**MVP timeline:** {mvp}")
            st.markdown(f"**Full project:** {estimation.get('estimated_full_project_timeline', 'Not available')}")
            st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("### Quality signal")
        c1, c2 = st.columns([1, 2])
        with c1:
            st.markdown(
                f"""
                <div class="glass-card" style="text-align:center">
                  <div style="font-size:48px;font-weight:700;color:#c4b5fd;font-family:'DM Serif Display'">{score}</div>
                  <div class="small-muted">OUT OF 100</div>
                  <div style="margin-top:10px">{risk_badge(review_status)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with c2:
            st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
            st.write("**Key strengths**")
            show_list(review.get("strengths", []))
            st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("### Cross-agent consistency")
        if checks:
            for check in checks:
                check = to_dict(check)
                if isinstance(check, dict):
                    title = check.get("check_name", check.get("name", "Consistency check"))
                    state = check.get("status", "Information")
                    detail = check.get("details", check.get("message", ""))
                    icon = "✅" if str(state).lower() in ("passed", "pass", "success") else "⚠️"
                    with st.expander(f"{icon} {title} — {state}", expanded=True):
                        st.write(detail)
                else:
                    st.write(check)
        else:
            st.caption("No separate consistency-check report was returned by the pipeline.")

    # --------------------------------------------------------
    # REQUIREMENTS
    # --------------------------------------------------------
    with tab_requirements:
        st.markdown("### Extracted business requirements")
        for key, title in [
            ("business_goal", "Business goal"),
            ("business_problem", "Business problem"),
            ("stakeholders", "Stakeholders"),
            ("functional_requirements", "Functional requirements"),
            ("technical_requirements", "Technical requirements"),
            ("constraints", "Constraints"),
            ("success_metrics", "Success metrics"),
            ("assumptions", "Assumptions"),
            ("missing_information", "Missing information"),
        ]:
            value = requirements.get(key)
            with st.expander(title, expanded=True):
                if isinstance(value, list):
                    show_list(value)
                elif value:
                    st.write(value)
                else:
                    st.caption("Not specified in the client brief.")

    # --------------------------------------------------------
    # GAP ANALYSIS
    # --------------------------------------------------------
    with tab_gaps:
        st.markdown("### Discovery gaps")
        readiness_text = gaps.get("readiness_summary", "No readiness summary available.")
        st.markdown(
            f"<div class='readiness-summary'>{html.escape(str(readiness_text))}</div>",
            unsafe_allow_html=True,
        )
        st.markdown("**Critical gaps**")
        show_list(gaps.get("critical_gaps", []))
        st.markdown("**Questions requiring client input**")
        questions = gaps.get("clarification_questions", [])
        for i, q in enumerate(questions):
            q = to_dict(q)
            if not isinstance(q, dict):
                st.write(q)
                continue
            with st.expander(f"{q.get('priority', 'Medium')} priority · {q.get('question', f'Question {i+1}')}", expanded=True):
                st.write(q.get("reason", ""))
                st.markdown(f"**Related area:** {q.get('related_area', 'Not specified')}")
                st.markdown(f"**Impact if unanswered:** {q.get('impact_if_unanswered', 'Not specified')}")

    # --------------------------------------------------------
    # CLARIFICATIONS
    # --------------------------------------------------------
    with tab_clarify:
        st.markdown("### Client clarification centre")
        st.caption("Answer the open questions and regenerate the blueprint with the additional information.")
        questions = gaps.get("clarification_questions", [])
        if not questions:
            st.success("No clarification questions were returned by the Gap Finder.")
        else:
            with st.form("clarification_form"):
                answers = []
                for i, q in enumerate(questions):
                    q = to_dict(q)
                    if not isinstance(q, dict):
                        continue
                    question = q.get("question", f"Question {i+1}")
                    st.markdown(f"**{i+1}. {question}**")
                    st.caption(f"Priority: {q.get('priority', 'Medium')} · {q.get('related_area', '')}")
                    answer = st.text_area("Client answer", key=f"client_answer_{i}", height=85, placeholder="Enter the client's answer...")
                    answers.append({"question": question, "answer": answer.strip()})
                    st.markdown("---")
                update = st.form_submit_button("↻ Update blueprint using answers", use_container_width=True)

            if update:
                completed = [x for x in answers if x["answer"]]
                if not completed:
                    st.warning("Enter at least one answer before updating.")
                else:
                    new_description = st.session_state.updated_description + "\n\nCLIENT CLARIFICATIONS:\n"
                    for item in completed:
                        new_description += f"\nQuestion: {item['question']}\nClient answer: {item['answer']}\n"
                    prog = st.progress(0)
                    msg = st.empty()

                    def clarification_progress(message, percent):
                        prog.progress(max(0, min(100, int(percent))))
                        msg.info(message)

                    try:
                        pipeline = BlueprintPipeline()
                        with st.spinner("Regenerating all seven agents..."):
                            new_results = pipeline.run_pipeline(new_description, progress_callback=clarification_progress)
                        st.session_state.blueprint_results = new_results
                        st.session_state.updated_description = new_description
                        st.session_state.clarification_history.extend(completed)
                        st.session_state.generation_count += 1
                        st.session_state.active_project_id = save_project(
                            project_name=st.session_state.project_name,
                            original_description=st.session_state.original_description,
                            updated_description=new_description,
                            results=new_results,
                            generation_count=st.session_state.generation_count,
                            clarification_history=st.session_state.clarification_history,
                            project_id=st.session_state.active_project_id,
                        )
                        prog.progress(100)
                        st.success("Blueprint updated with the client's answers.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not update blueprint: {exc}")

        if st.session_state.clarification_history:
            st.markdown("### Previously submitted answers")
            for i, item in enumerate(st.session_state.clarification_history, 1):
                with st.expander(f"Clarification {i}", expanded=True):
                    st.markdown(f"**Question:** {item['question']}")
                    st.success(item["answer"])

    # --------------------------------------------------------
    # SOLUTION DESIGN
    # --------------------------------------------------------
    with tab_solution:
        st.markdown("### Recommended solution")
        st.markdown(f"## {recommended.get('solution_name', 'Solution')}")
        st.write(recommended.get("description", ""))
        st.markdown(f"<span class='pill'>{html.escape(str(recommended.get('solution_type', 'Not specified')))}</span>", unsafe_allow_html=True)
        st.markdown(f"**Recommendation confidence:** {solution.get('recommendation_confidence', 'Not available')}")
        for key in ["reasoning", "architecture_components", "workflow_steps", "data_requirements", "benefits", "limitations", "prerequisites"]:
            value = recommended.get(key)
            with st.expander(key.replace("_", " ").title(), expanded=True):
                if isinstance(value, list):
                    show_list(value)
                elif value:
                    st.write(value)
                else:
                    st.caption("Not available.")
        with st.expander("Alternatives considered", expanded=True):
            show_list(solution.get("alternatives_considered", []))

    # --------------------------------------------------------
    # ARCHITECTURE
    # --------------------------------------------------------
    with tab_arch:
        st.markdown("### System architecture")
        st.write(architecture.get("architecture_overview", "No architecture overview available."))
        diagram = architecture.get("mermaid_diagram", "")
        if diagram:
            st.markdown("#### Architecture visual")
            if "```" in diagram:
                diagram = re.sub(r"^```(?:mermaid)?\s*|\s*```$", "", diagram.strip(), flags=re.IGNORECASE)
            render_architecture_visual(architecture)
            with st.expander("View Mermaid source", expanded=True):
                st.code(diagram, language="mermaid")
        else:
            st.info("Displaying the architecture from its validated components and connections.")
            render_architecture_visual(architecture)

        st.markdown("#### Architecture components")
        components_list = architecture.get("components", [])
        for i, component in enumerate(components_list):
            component = to_dict(component)
            if isinstance(component, dict):
                with st.expander(f"{i+1}. {component.get('name', 'Component')}", expanded=True):
                    st.write(component.get("responsibility", ""))
                    st.markdown("**Technology options**")
                    show_list(component.get("technology_options", []))
                    st.markdown("**Inputs**")
                    show_list(component.get("inputs", []))
                    st.markdown("**Outputs**")
                    show_list(component.get("outputs", []))

        for key in ["connections", "data_flow_steps", "security_considerations", "design_assumptions", "unresolved_dependencies"]:
            with st.expander(key.replace("_", " ").title(), expanded=True):
                show_list(architecture.get(key, []))

    # --------------------------------------------------------
    # ESTIMATION
    # --------------------------------------------------------
    with tab_est:
        st.markdown("### Delivery plan & estimation")
        c1, c2, c3 = st.columns(3)
        with c1:
            metric_card("PROJECT COMPLEXITY", estimation.get("project_complexity", "N/A"), "AI-generated assessment", "◈")
        with c2:
            metric_card("TOTAL EFFORT", effort, "Estimated development effort", "◷")
        with c3:
            metric_card("MVP TIMELINE", mvp, "Indicative duration", "▦")

        phases = estimation.get("development_phases", [])
        if phases:
            st.markdown("#### Development phases")
            phase_rows = []
            for phase in phases:
                phase = to_dict(phase)
                if isinstance(phase, dict):
                    phase_rows.append({
                        "Phase": phase.get("phase_name", ""),
                        "Description": phase.get("description", ""),
                        "Estimated hours": phase.get("estimated_hours", ""),
                        "Duration": phase.get("estimated_duration", ""),
                    })
            if phase_rows:
                st.dataframe(pd.DataFrame(phase_rows), use_container_width=True, hide_index=True)

        team = estimation.get("required_team", [])
        if team:
            st.markdown("#### Suggested project team")
            rows = []
            for role in team:
                role = to_dict(role)
                if isinstance(role, dict):
                    rows.append({
                        "Role": role.get("role", ""),
                        "Responsibility": role.get("responsibility", ""),
                        "Involvement": role.get("estimated_involvement", ""),
                    })
            if rows:
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        costs = estimation.get("cost_breakdown", [])
        if costs:
            st.markdown("#### Cost breakdown")
            rows = []
            for cost in costs:
                cost = to_dict(cost)
                if isinstance(cost, dict):
                    rows.append({
                        "Category": cost.get("category", ""),
                        "Estimated cost": cost.get("estimated_cost", ""),
                        "Explanation": cost.get("explanation", ""),
                    })
            if rows:
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        st.markdown(f"**Estimated total cost:** {estimation.get('estimated_total_cost', 'Not available')}")
        for key in ["cost_assumptions", "cost_saving_recommendations", "unresolved_information"]:
            with st.expander(key.replace("_", " ").title(), expanded=True):
                show_list(estimation.get(key, []))
        st.warning("Estimates are preliminary AI-generated planning ranges, not vendor quotations or guaranteed delivery commitments. Validate them with project stakeholders.")

    # --------------------------------------------------------
    # RISK ASSESSMENT
    # --------------------------------------------------------
    with tab_risk:
        st.markdown("### Risk intelligence")
        st.markdown(f"Overall project risk: {risk_badge(risk_level)}", unsafe_allow_html=True)
        st.write(risks_data.get("top_risk_summary", "No risk summary available."))
        risk_items = risks_data.get("risks", [])
        if risk_items:
            risk_counts = {}
            for item in risk_items:
                item = to_dict(item)
                level = item.get("severity", "Unknown") if isinstance(item, dict) else "Unknown"
                risk_counts[level] = risk_counts.get(level, 0) + 1
            chart_df = pd.DataFrame({"Risk severity": list(risk_counts.keys()), "Count": list(risk_counts.values())}).set_index("Risk severity")
            st.markdown("#### Risk distribution")
            st.bar_chart(chart_df, use_container_width=True)

            st.markdown("#### Identified risks")
            for i, item in enumerate(risk_items):
                item = to_dict(item)
                if not isinstance(item, dict):
                    st.write(item)
                    continue
                title = item.get("title", f"Risk {i+1}")
                severity = item.get("severity", "Unknown")
                with st.expander(f"{item.get('risk_id', '')} · {title} · {severity}", expanded=True):
                    st.markdown(f"**Severity:** {risk_badge(severity)}", unsafe_allow_html=True)
                    st.markdown(f"**Category:** {item.get('category', 'N/A')}")
                    st.markdown(f"**Likelihood:** {item.get('likelihood', 'N/A')}  |  **Impact:** {item.get('impact', 'N/A')}")
                    st.write(item.get("description", ""))
                    st.markdown("**Mitigation**")
                    st.write(item.get("mitigation_strategy", ""))
                    st.markdown("**Contingency**")
                    st.write(item.get("contingency_plan", ""))
                    st.caption(f"Owner: {item.get('owner_role', 'Not assigned')}")
        else:
            st.success("No risks were returned.")
        with st.expander("Recommended actions", expanded=True):
            show_list(risks_data.get("recommended_actions", []))
        with st.expander("Unresolved information", expanded=True):
            show_list(risks_data.get("unresolved_information", []))

    # --------------------------------------------------------
    # CRITIC REVIEW
    # --------------------------------------------------------
    with tab_review:
        st.markdown("### Independent blueprint review")
        st.markdown(
            f"""
            <div class="glass-card">
              <div class="eyebrow">OVERALL QUALITY SCORE</div>
              <div style="font-family:'DM Serif Display';font-size:54px;font-weight:700;color:#c4b5fd">{score}<span style="font-size:18px;color:#9aa8c7"> / 100</span></div>
              <div style="height:9px;background:#263452;border-radius:20px;overflow:hidden;margin-top:10px">
                <div style="height:9px;width:{score}%;background:linear-gradient(90deg,#7c3aed,#ec4899);border-radius:20px"></div>
              </div>
              <div style="margin-top:14px;color:#aebbd8">Status: {html.escape(str(review_status))} &nbsp; · &nbsp; Readiness: {html.escape(str(readiness))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("**Executive summary**")
        st.write(review.get("executive_summary", "Not available."))
        st.markdown("**Strengths**")
        show_list(review.get("strengths", []))
        issues = review.get("issues", [])
        st.markdown("#### Review issues")
        if issues:
            for i, issue in enumerate(issues):
                issue = to_dict(issue)
                if isinstance(issue, dict):
                    with st.expander(f"{issue.get('issue_id', '')} · {issue.get('severity', '')} · {issue.get('category', '')}", expanded=True):
                        st.write(issue.get("description", ""))
                        st.markdown(f"**Affected agent:** {issue.get('affected_agent', 'N/A')}")
                        st.markdown(f"**Recommended fix:** {issue.get('recommended_fix', 'N/A')}")
        else:
            st.success("No issues were identified by the reviewer.")
        for key in ["consistency_check", "missing_information", "recommended_improvements"]:
            with st.expander(key.replace("_", " ").title(), expanded=True):
                show_list(review.get(key, []))

    # --------------------------------------------------------
    # DOWNLOAD PROFESSIONAL PDF REPORT
    # --------------------------------------------------------
    st.divider()
    st.markdown("### Export your solution blueprint")
    st.caption("Download a concise, professionally formatted PDF containing the key requirements, solution, architecture, estimates, risks and review findings.")

    try:
        pdf_bytes = build_blueprint_pdf(
            project_name=st.session_state.project_name,
            generation_count=st.session_state.generation_count,
            results=results,
        )
        safe_filename = re.sub(r"[^a-zA-Z0-9_-]+", "_", st.session_state.project_name.strip()).strip("_").lower() or "blueprint"
        st.download_button(
            "⬇ Download Solution Blueprint (PDF)",
            data=pdf_bytes,
            file_name=f"{safe_filename}_solution_blueprint.pdf",
            mime="application/pdf",
            use_container_width=True,
            type="primary",
        )
    except Exception as export_error:
        st.error(f"Could not create the PDF report: {export_error}")

st.markdown(
    """
    <div style="text-align:center;padding:25px 0 5px 0;color:#71809f;font-size:11px">
      BLUEPRINTAI · AI SOLUTION ARCHITECT COPILOT
    </div>
    """,
    unsafe_allow_html=True,
)

