"""
planner.py — Rule-based leftover-time scheduler, budget check, & Gemini AI study coach.

Phase 2 + Phase 3:
- Sorts pending tasks by deadline urgency, priority, and energy fit
- Builds a strict time-blocked mini-schedule that NEVER overflows available minutes
- Handles oversized tasks with partial "Make a dent in ..." blocks
- Inserts automatic "Chill break" slots between study blocks
- Handles `free time = 0`, missing task names, and bad numbers gracefully
- Checks planned coffee/snacks/printing spend against remaining budget
- Optional Gemini API (`google-genai`) study coach with full error fallback
  (missing key, bad key, quota limit, no internet, or malformed response)
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta
from typing import Any

# Weight tables (kept simple and transparent so you can explain them in your presentation)
PRIORITY_SCORE: dict[str, int] = {
    "High": 20,
    "Medium": 10,
    "Low": 0,
}

# Energy-level fit:
# - High energy -> push Hard tasks earlier while your brain is fresh
# - Medium energy -> balanced groove starting with Medium tasks
# - Low energy -> easy quick wins first to build momentum without burning out
ENERGY_DIFFICULTY_SCORE: dict[str, dict[str, int]] = {
    "High": {"Hard": 25, "Medium": 12, "Easy": 0},
    "Medium": {"Medium": 18, "Hard": 12, "Easy": 6},
    "Low": {"Easy": 25, "Medium": 10, "Hard": 0},
}

CHILL_BREAK_IDEAS: list[str] = [
    "Grab water, stretch your shoulders, look away from the screen.",
    "Stand up, walk around the room, let your brain buffer.",
    "Quick snack or water refill—try not to fall into a 40-min TikTok hole.",
    "Roll your neck, blink a few times, shake out the stress.",
]

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"


def _safe_task_name(task: dict[str, Any]) -> str:
    """Return a clean task name, never KeyErroring if `name` is missing or empty."""
    raw_name = task.get("name")
    if raw_name is None:
        return "Untitled task"
    cleaned = str(raw_name).strip()
    return cleaned if cleaned else "Untitled task"


def _safe_minutes(task: dict[str, Any], default: int = 30) -> int:
    """Safely parse `estimated_minutes`, falling back to 30 min on bad/non-numeric values."""
    try:
        return max(5, int(task.get("estimated_minutes", default)))
    except (TypeError, ValueError):
        return default


def _parse_deadline(deadline_str: Any, fallback_today: date) -> date:
    """Safely parse an ISO date string; falls back to a week out if unreadable."""
    try:
        return date.fromisoformat(str(deadline_str))
    except (TypeError, ValueError):
        return fallback_today + timedelta(days=7)


def _urgency_score(days_left: int) -> int:
    """Map days until deadline to an urgency score (sooner = higher priority)."""
    if days_left < 0:
        return 100  # Overdue
    if days_left == 0:
        return 90  # Due today
    if days_left == 1:
        return 75  # Due tomorrow
    if days_left <= 3:
        return 55
    if days_left <= 7:
        return 35
    return 15


def _format_clock(dt: datetime) -> str:
    """Format a datetime as a clean 12-hour clock string (cross-platform on Windows)."""
    return dt.strftime("%I:%M %p").lstrip("0")


def score_task(task: dict[str, Any], energy: str = "Medium", today: date | None = None) -> int:
    """Compute a priority score combining deadline urgency, priority, and energy fit."""
    ref_today = today or date.today()
    due = _parse_deadline(task.get("deadline", ""), ref_today)
    days_left = (due - ref_today).days

    urgency = _urgency_score(days_left)
    priority_pts = PRIORITY_SCORE.get(task.get("priority", "Medium"), 10)
    energy_table = ENERGY_DIFFICULTY_SCORE.get(energy, ENERGY_DIFFICULTY_SCORE["Medium"])
    energy_pts = energy_table.get(task.get("difficulty", "Medium"), 10)

    return urgency + priority_pts + energy_pts


def sort_tasks_for_tonight(
    tasks: list[dict[str, Any]],
    energy: str = "Medium",
    today: date | None = None,
) -> list[dict[str, Any]]:
    """
    Filter to unfinished tasks and order them for tonight's session.

    Urgent deadlines always surface first; among similarly urgent tasks,
    energy level determines whether harder tasks or quick warm-ups go first.
    """
    ref_today = today or date.today()
    pending = [t for t in tasks if isinstance(t, dict) and not t.get("done", False)]

    def sort_key(task: dict[str, Any]) -> tuple[int, date, int, str]:
        score = score_task(task, energy=energy, today=ref_today)
        due = _parse_deadline(task.get("deadline", ""), ref_today)
        mins = _safe_minutes(task)
        # On low energy, prefer shorter tasks on tie; on high energy, tackle longer ones first
        duration_tie = mins if energy == "Low" else -mins
        return (-score, due, duration_tie, _safe_task_name(task).lower())

    return sorted(pending, key=sort_key)


def _rule_based_vibe_note(
    energy: str,
    available_minutes: int,
    scheduled_study_count: int,
    has_partial: bool,
    unscheduled_count: int,
) -> str:
    """Return a chill, relatable rule-based summary blurb for tonight's plan."""
    if unscheduled_count > 0 or has_partial:
        if energy == "Low":
            return (
                "Low battery + tight clock tonight—we lined up an easy win and smart partial dents "
                "so you make progress without frying your brain. 🔋"
            )
        return (
            "Schedule's a little cooked, so we're just making smart dents tonight—focus on what's "
            "urgent and leave the rest for tomorrow-you. 💪"
        )

    if energy == "High":
        return (
            "High energy detected ⚡ We put your heaviest/most urgent stuff up front while your "
            "brain is fresh so the rest of the night feels easy."
        )
    if energy == "Low":
        return (
            "Low energy respected 🛋️ Starting gentle with quick wins and built-in chill breaks "
            "to keep things painless."
        )
    if scheduled_study_count == 1 and available_minutes <= 60:
        return "Short, clean sprint tonight—knock this out and go chill. 🎧"
    return "Totally doable lineup tonight. Pace yourself, take the breaks, and you're golden. ✨"


def generate_schedule(
    tasks: list[dict[str, Any]],
    available_minutes: int,
    energy: str = "Medium",
    break_minutes: int = 5,
    start_time: datetime | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    """
    Generate a realistic, time-blocked mini-schedule strictly within `available_minutes`.

    Guarantees:
    - Total scheduled minutes (study + breaks) <= available_minutes (never overflows)
    - Oversized tasks become a partial block: "Make a dent in [Task] — X min"
    - "Chill break" slots are inserted ONLY between study blocks when time allows
    - If `break_minutes == 0` or it's the last task, fits what it can without skipping
    - `available_minutes <= 0` returns a friendly "take the night off" message
    """
    try:
        avail = max(0, int(available_minutes))
    except (TypeError, ValueError):
        avail = 0

    try:
        brk = max(0, min(int(break_minutes), 30))
    except (TypeError, ValueError):
        brk = 5

    ref_today = today or date.today()
    ordered_tasks = sort_tasks_for_tonight(tasks, energy=energy, today=ref_today)

    # Edge case 1: Zero free time tonight -> friendly rest message, never crash
    if avail == 0:
        return {
            "status": "rest",
            "blocks": [],
            "unscheduled_tasks": ordered_tasks,
            "total_available": 0,
            "total_scheduled": 0,
            "study_minutes": 0,
            "break_minutes_total": 0,
            "buffer_minutes": 0,
            "message": (
                "Zero free time tonight? Take the night off, hydrate, and get some actual sleep. "
                "Tomorrow-you can take it from here. 🌙"
            ),
        }

    # Edge case 2: No pending tasks
    if not ordered_tasks:
        return {
            "status": "all_clear",
            "blocks": [],
            "unscheduled_tasks": [],
            "total_available": avail,
            "total_scheduled": 0,
            "study_minutes": 0,
            "break_minutes_total": 0,
            "buffer_minutes": avail,
            "message": (
                "Nothing pending on your list! Close the laptop, grab a snack, and enjoy the "
                "guilt-free evening. 🎉"
            ),
        }

    # Start clock time (defaults to current time rounded up to the next 5-minute mark)
    if start_time is None:
        now = datetime.now().replace(second=0, microsecond=0)
        rem_mod = now.minute % 5
        cursor = now + timedelta(minutes=(5 - rem_mod) if rem_mod else 0)
    else:
        cursor = start_time.replace(second=0, microsecond=0)

    blocks: list[dict[str, Any]] = []
    unscheduled: list[dict[str, Any]] = []
    remaining = avail
    study_total = 0
    break_total = 0
    break_index = 0
    has_partial = False

    # Minimum study chunk when deciding whether there's room for a break + next task
    min_chunk = 10

    for idx, task in enumerate(ordered_tasks):
        if remaining <= 0:
            unscheduled.extend(ordered_tasks[idx:])
            break

        task_name = _safe_task_name(task)
        est = _safe_minutes(task)
        is_last_task = idx == len(ordered_tasks) - 1

        # Insert a chill break between study blocks when breaks are enabled and room allows.
        # If brk == 0 or it's the final task with tight time left, fit what we can without skipping.
        if blocks and brk > 0:
            needed_for_next = min(min_chunk, est)
            if remaining >= brk + needed_for_next:
                break_start = cursor
                break_end = cursor + timedelta(minutes=brk)
                blocks.append(
                    {
                        "type": "break",
                        "title": f"Chill break — {brk} min",
                        "minutes": brk,
                        "start_label": _format_clock(break_start),
                        "end_label": _format_clock(break_end),
                        "tip": CHILL_BREAK_IDEAS[break_index % len(CHILL_BREAK_IDEAS)],
                    }
                )
                cursor = break_end
                remaining -= brk
                break_total += brk
                break_index += 1
            elif not is_last_task:
                # Not enough room for a break + meaningful study before even more tasks -> stop cleanly
                unscheduled.extend(ordered_tasks[idx:])
                break
            # Else (is_last_task): skip the break and fit whatever remains for this final task

        # Fit the full task if possible; otherwise schedule a focused partial block
        if est <= remaining:
            block_min = est
            is_partial = False
            title = task_name
        else:
            block_min = remaining
            is_partial = True
            has_partial = True
            title = f"Make a dent in {task_name} — {block_min} min"

        block_start = cursor
        block_end = cursor + timedelta(minutes=block_min)

        blocks.append(
            {
                "type": "study",
                "task_id": task.get("id", ""),
                "task_name": task_name,
                "title": title,
                "minutes": block_min,
                "original_minutes": est,
                "is_partial": is_partial,
                "difficulty": task.get("difficulty", "Medium"),
                "priority": task.get("priority", "Medium"),
                "deadline": task.get("deadline", ""),
                "start_label": _format_clock(block_start),
                "end_label": _format_clock(block_end),
            }
        )

        cursor = block_end
        remaining -= block_min
        study_total += block_min

        if remaining <= 0:
            unscheduled.extend(ordered_tasks[idx + 1 :])
            break

    total_scheduled = study_total + break_total
    study_count = sum(1 for b in blocks if b["type"] == "study")

    return {
        "status": "scheduled",
        "blocks": blocks,
        "unscheduled_tasks": unscheduled,
        "total_available": avail,
        "total_scheduled": total_scheduled,
        "study_minutes": study_total,
        "break_minutes_total": break_total,
        "buffer_minutes": avail - total_scheduled,
        "message": _rule_based_vibe_note(
            energy=energy,
            available_minutes=avail,
            scheduled_study_count=study_count,
            has_partial=has_partial,
            unscheduled_count=len(unscheduled),
        ),
    }


def check_budget(
    remaining_budget: float,
    planned_expenses: dict[str, float],
    period_label: str = "this week",
) -> dict[str, Any]:
    """
    Compare planned study-session spending (coffee, snacks, printing, etc.)
    against the student's leftover budget and return a casual heads-up.
    """
    try:
        budget = max(0.0, round(float(remaining_budget), 2))
    except (TypeError, ValueError):
        budget = 0.0

    cleaned_expenses: dict[str, float] = {}
    for label, amount in planned_expenses.items():
        try:
            cleaned_expenses[label] = max(0.0, round(float(amount), 2))
        except (TypeError, ValueError):
            cleaned_expenses[label] = 0.0

    total_planned = round(sum(cleaned_expenses.values()), 2)
    leftover_after = round(budget - total_planned, 2)

    if budget > 0:
        percent_used = round((total_planned / budget) * 100, 1)
        progress_ratio = min(1.0, total_planned / budget)
    else:
        percent_used = 100.0 if total_planned > 0 else 0.0
        progress_ratio = 1.0 if total_planned > 0 else 0.0

    # Pick a friendly status + relatable message
    if total_planned == 0:
        status = "zero_spend"
        message = (
            f"$0 planned tonight? Peak frugal student energy. Your ${budget:.2f} "
            f"for {period_label} stays totally untouched. 🙌"
        )
    elif leftover_after < 0:
        status = "over"
        over_by = abs(leftover_after)
        message = (
            f"Whoa—your planned study fuel (${total_planned:.2f}) is ${over_by:.2f} over your "
            f"leftover budget for {period_label}. Maybe make instant coffee and skip the fancy "
            f"iced latte tonight. ☕😅"
        )
    elif percent_used >= 75 or (budget > 0 and leftover_after <= 5.0):
        status = "tight"
        message = (
            f"Getting kinda tight 👀 This eats up {percent_used:.0f}% of your leftover budget "
            f"for {period_label} (only ${leftover_after:.2f} left). Might wanna keep snacks simple."
        )
    elif percent_used >= 40:
        status = "moderate"
        message = (
            f"Solid balance 👍 You're using {percent_used:.0f}% of your leftover budget and "
            f"keeping ${leftover_after:.2f} chilling in reserve."
        )
    else:
        status = "chill"
        message = (
            f"Wallet's safe 💸 Only {percent_used:.0f}% of your leftover budget—grab that "
            f"coffee guilt-free."
        )

    return {
        "status": status,
        "remaining_budget": budget,
        "planned_expenses": cleaned_expenses,
        "total_planned": total_planned,
        "leftover_after": leftover_after,
        "percent_used": percent_used,
        "progress_ratio": progress_ratio,
        "period_label": period_label,
        "message": message,
    }


# --- Phase 3: Optional Gemini AI Study Coach (with full rule-based fallback) ---

def _build_fallback_coach(
    schedule: dict[str, Any],
    energy: str,
    budget_summary: dict[str, Any] | None = None,
    fallback_reason: str = "no_key",
) -> dict[str, Any]:
    """Generate a chill, offline rule-based coach response whenever Gemini isn't used."""
    status = schedule.get("status", "scheduled")
    study_blocks = [b for b in schedule.get("blocks", []) if b.get("type") == "study"]

    if status == "rest":
        study_tip = "Put your phone on Do Not Disturb and get real rest—burned-out studying doesn't stick anyway."
    elif status == "all_clear":
        study_tip = "Enjoy the free night! Maybe do a 2-minute backpack check so tomorrow morning is smooth."
    elif study_blocks:
        first = study_blocks[0]
        first_name = first.get("task_name", "your first task")
        if energy == "Low":
            study_tip = (
                f"Start with just 5 minutes on '{first_name}' with lo-fi on—starting is literally "
                "90% of the battle."
            )
        elif energy == "High":
            study_tip = (
                f"Phone face-down in another spot while you knock out '{first_name}'—ride that "
                "energy wave before it dips."
            )
        else:
            study_tip = (
                f"Set a quick timer for '{first_name}' and actually step away during your chill "
                "breaks so your brain resets."
            )
    else:
        study_tip = "Pick one small win, put on a chill playlist, and just get rolling."

    if fallback_reason == "preview":
        status_note = "✨ Gemini ready — hit the button above for an AI vibe check (showing built-in coach for now)"
    elif fallback_reason == "no_key":
        status_note = "🔌 Built-in study coach (add a Gemini API key in the sidebar to unlock AI vibes)"
    else:
        status_note = (
            "🔌 Couldn't reach Gemini right now (bad key, quota, or offline) — "
            "automatically switched to the built-in study coach."
        )

    return {
        "source": "fallback",
        "fallback_reason": fallback_reason,
        "vibe_blurb": schedule.get("message", "You've got this tonight—one block at a time. ✨"),
        "study_tip": study_tip,
        "budget_note": budget_summary["message"] if budget_summary else None,
        "status_note": status_note,
    }


def _build_gemini_prompt(
    schedule: dict[str, Any],
    energy: str,
    budget_summary: dict[str, Any] | None,
) -> str:
    """Build a compact, structured prompt so Gemini replies in a casual student voice."""
    study_lines = [
        f"- {b['title']} ({b['minutes']}m, {b.get('difficulty', 'Medium')}, due {b.get('deadline', 'soon')})"
        for b in schedule.get("blocks", [])
        if b.get("type") == "study"
    ]
    tasks_summary = "\n".join(study_lines) if study_lines else "None (rest night or all clear)"

    budget_line = "Disabled"
    if budget_summary is not None:
        budget_line = (
            f"Remaining ${budget_summary['remaining_budget']:.2f} ({budget_summary['period_label']}), "
            f"planned tonight ${budget_summary['total_planned']:.2f} "
            f"(status: {budget_summary['status']})"
        )

    return (
        "You are a chill, relatable 18-year-old college study buddy giving a quick vibe check "
        "for tonight's study plan. Keep it warm, funny, encouraging, and super concise—NO "
        "corporate jargon, NO lecturing, light emojis okay.\n\n"
        f"Schedule status: {schedule.get('status')}\n"
        f"Energy level: {energy}\n"
        f"Free time: {schedule.get('total_available', 0)} min "
        f"(study {schedule.get('study_minutes', 0)}m, breaks {schedule.get('break_minutes_total', 0)}m)\n"
        f"Unscheduled overflow tasks: {len(schedule.get('unscheduled_tasks', []))}\n"
        f"Planned blocks:\n{tasks_summary}\n"
        f"Budget check: {budget_line}\n\n"
        "Return ONLY valid JSON with these exact string keys:\n"
        '{\n'
        '  "vibe_blurb": "1-2 short casual sentences reacting to tonight\'s schedule",\n'
        '  "study_tip": "1 short practical tip tailored to their first block and energy level",\n'
        '  "budget_note": "1 short casual wallet nudge if budget check is enabled, otherwise empty string"\n'
        '}'
    )


def get_ai_study_coach(
    schedule: dict[str, Any],
    energy: str = "Medium",
    budget_summary: dict[str, Any] | None = None,
    api_key: str | None = None,
    model_name: str = DEFAULT_GEMINI_MODEL,
    use_ai: bool = True,
) -> dict[str, Any]:
    """
    Generate a casual AI vibe check & study tip via the Gemini API (`google-genai`).

    Always safe to call:
    - If `use_ai=False` -> returns instant offline rule-based coach without network calls.
    - If no API key is set -> clean rule-based fallback (`fallback_reason="no_key"`).
    - If Gemini fails for ANY reason (bad key, quota exceeded, offline, missing SDK,
      or bad JSON) -> catches the error and falls back cleanly (`fallback_reason="error"`).
    """
    resolved_key = (api_key or "").strip() or os.getenv("GEMINI_API_KEY", "").strip()

    if not use_ai:
        return _build_fallback_coach(
            schedule=schedule,
            energy=energy,
            budget_summary=budget_summary,
            fallback_reason="preview" if resolved_key else "no_key",
        )

    if not resolved_key:
        return _build_fallback_coach(
            schedule=schedule,
            energy=energy,
            budget_summary=budget_summary,
            fallback_reason="no_key",
        )

    try:
        # Lazy import so the app still runs cleanly even if google-genai isn't installed
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=resolved_key)
        prompt = _build_gemini_prompt(schedule, energy, budget_summary)

        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.8,
            ),
        )

        raw_text = (getattr(response, "text", None) or "").strip()
        parsed = json.loads(raw_text)
        if not isinstance(parsed, dict):
            raise ValueError("Gemini response was not a JSON object")

        vibe_blurb = str(parsed.get("vibe_blurb", "")).strip()
        study_tip = str(parsed.get("study_tip", "")).strip()
        budget_note_raw = str(parsed.get("budget_note", "")).strip()

        if not vibe_blurb or not study_tip:
            raise ValueError("Gemini response was missing required fields")

        budget_note = None
        if budget_summary is not None:
            budget_note = budget_note_raw or budget_summary["message"]

        return {
            "source": "gemini",
            "fallback_reason": None,
            "vibe_blurb": vibe_blurb,
            "study_tip": study_tip,
            "budget_note": budget_note,
            "status_note": f"✨ Powered by Gemini ({model_name})",
        }

    except Exception:
        # Catch bad API key, quota limits, offline/network timeouts, ImportError, bad JSON, etc.
        return _build_fallback_coach(
            schedule=schedule,
            energy=energy,
            budget_summary=budget_summary,
            fallback_reason="error",
        )
