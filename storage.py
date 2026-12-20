"""
storage.py — Local JSON persistence for the Budget & Leftover-Time Study Planner.

Handles reading and writing tasks to a local `planner_data.json` file.
If the JSON file is missing or corrupted, it recovers gracefully instead of crashing.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

# Save planner_data.json right next to this script so it works from any directory
DATA_FILE = Path(__file__).resolve().parent / "planner_data.json"

DEFAULT_DATA: dict[str, Any] = {"tasks": []}

# Sensible defaults when difficulty is chosen
DIFFICULTY_DEFAULT_MINUTES: dict[str, int] = {
    "Easy": 25,
    "Medium": 45,
    "Hard": 60,
}


def _empty_data() -> dict[str, Any]:
    """Return a fresh copy of the default data structure."""
    return {"tasks": []}


def _sanitize_task(raw: Any) -> dict[str, Any] | None:
    """Validate and normalize a single task dict from JSON. Returns None if unusable."""
    if not isinstance(raw, dict):
        return None

    name = str(raw.get("name", "")).strip()
    if not name:
        return None

    difficulty = raw.get("difficulty", "Medium")
    if difficulty not in DIFFICULTY_DEFAULT_MINUTES:
        difficulty = "Medium"

    priority = raw.get("priority", "Medium")
    if priority not in ("Low", "Medium", "High"):
        priority = "Medium"

    try:
        estimated_minutes = int(raw.get("estimated_minutes", DIFFICULTY_DEFAULT_MINUTES[difficulty]))
        estimated_minutes = max(5, min(estimated_minutes, 600))
    except (TypeError, ValueError):
        estimated_minutes = DIFFICULTY_DEFAULT_MINUTES[difficulty]

    return {
        "id": str(raw.get("id") or uuid.uuid4().hex[:8]),
        "name": name,
        "deadline": str(raw.get("deadline") or datetime.now().date().isoformat()),
        "difficulty": difficulty,
        "priority": priority,
        "estimated_minutes": estimated_minutes,
        "done": bool(raw.get("done", False)),
        "created_at": str(raw.get("created_at") or datetime.now().isoformat(timespec="seconds")),
    }


def load_data(filepath: Path = DATA_FILE) -> tuple[dict[str, Any], str | None]:
    """
    Load planner data from JSON.

    Returns:
        (data, warning_message)
        - If the file doesn't exist yet, returns empty data and no warning.
        - If the file is corrupted or malformed, returns empty data and a friendly warning
          so the UI can notify the user without crashing.
    """
    if not filepath.exists():
        return _empty_data(), None

    try:
        raw_text = filepath.read_text(encoding="utf-8").strip()
        if not raw_text:
            return _empty_data(), None

        parsed = json.loads(raw_text)
    except (json.JSONDecodeError, OSError):
        return (
            _empty_data(),
            "Heads up: `planner_data.json` looked corrupted or unreadable, so we started fresh. "
            "Adding or saving a task will write a clean file.",
        )

    # Expect a dict with a "tasks" list (also tolerate a bare list just in case)
    if isinstance(parsed, dict) and isinstance(parsed.get("tasks"), list):
        raw_tasks = parsed["tasks"]
    elif isinstance(parsed, list):
        raw_tasks = parsed
    else:
        return (
            _empty_data(),
            "Heads up: `planner_data.json` had an unexpected format, so we loaded an empty task list.",
        )

    clean_tasks = []
    skipped = 0
    for item in raw_tasks:
        clean = _sanitize_task(item)
        if clean is not None:
            clean_tasks.append(clean)
        else:
            skipped += 1

    warning = None
    if skipped > 0:
        warning = f"Skipped {skipped} malformed task entry/entries in `planner_data.json`."

    return {"tasks": clean_tasks}, warning


def save_data(data: dict[str, Any], filepath: Path = DATA_FILE) -> bool:
    """Save planner data to JSON with readable formatting. Returns True on success."""
    try:
        filepath.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return True
    except OSError:
        return False


def add_task(
    name: str,
    deadline: str,
    difficulty: str = "Medium",
    priority: str = "Medium",
    estimated_minutes: int | None = None,
    filepath: Path = DATA_FILE,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Create a new task, append it to local JSON storage, and return (new_task, all_tasks)."""
    data, _ = load_data(filepath)

    minutes = (
        estimated_minutes
        if estimated_minutes is not None
        else DIFFICULTY_DEFAULT_MINUTES.get(difficulty, 45)
    )

    new_task = {
        "id": uuid.uuid4().hex[:8],
        "name": name.strip(),
        "deadline": deadline,
        "difficulty": difficulty,
        "priority": priority,
        "estimated_minutes": max(5, int(minutes)),
        "done": False,
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }

    data["tasks"].append(new_task)
    save_data(data, filepath)
    return new_task, data["tasks"]


def toggle_task_done(task_id: str, filepath: Path = DATA_FILE) -> list[dict[str, Any]]:
    """Flip the `done` flag for a task by ID and save."""
    data, _ = load_data(filepath)
    for task in data["tasks"]:
        if task["id"] == task_id:
            task["done"] = not task["done"]
            break
    save_data(data, filepath)
    return data["tasks"]


def delete_task(task_id: str, filepath: Path = DATA_FILE) -> list[dict[str, Any]]:
    """Delete a task by ID and save."""
    data, _ = load_data(filepath)
    data["tasks"] = [task for task in data["tasks"] if task["id"] != task_id]
    save_data(data, filepath)
    return data["tasks"]


def clear_completed_tasks(filepath: Path = DATA_FILE) -> list[dict[str, Any]]:
    """Remove all tasks marked as done and save."""
    data, _ = load_data(filepath)
    data["tasks"] = [task for task in data["tasks"] if not task["done"]]
    save_data(data, filepath)
    return data["tasks"]
