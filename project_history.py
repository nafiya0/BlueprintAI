"""Local JSON storage for BlueprintAI project history."""

from __future__ import annotations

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
