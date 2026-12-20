"""
app.py — Streamlit UI for the Budget & Leftover-Time Study Planner.

Final Version (Phases 1–3):
- Task input & persistent local JSON storage (via storage.py)
- Leftover-time mini-schedule with priority/energy ordering, strict time-cap,
  partial blocks for oversized tasks, and automatic "Chill break" slots (via planner.py)
- Optional "Leftover money check" for coffee/snacks/printing vs remaining budget
- Optional Gemini AI study coach in the sidebar + on-demand vibe check with
  seamless offline rule-based fallback on missing key or API errors
- Full st.session_state persistence across Streamlit reruns
"""

from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path

import streamlit as st

from planner import check_budget, generate_schedule, get_ai_study_coach
from storage import (
    DIFFICULTY_DEFAULT_MINUTES,
    add_task,
    clear_completed_tasks,
    delete_task,
    load_data,
    save_data,
    toggle_task_done,
)

# --- Page setup ---
st.set_page_config(
    page_title="Leftover-Time Study Planner",
    page_icon="🎧",
    layout="centered",
)

DIFFICULTY_BADGE = {"Easy": "🟢 Easy", "Medium": "🟡 Med", "Hard": "🔴 Hard"}
PRIORITY_BADGE = {"Low": "Low", "Medium": "Med", "High": "🔥 High"}
EXAMPLE_DATA_FILE = Path(__file__).resolve().parent / "planner_data.example.json"


def init_session_state() -> None:
    """Initialize all persistent UI state at the top so inputs survive Streamlit reruns."""
    if "tasks" not in st.session_state:
        data, warning = load_data()
        st.session_state["tasks"] = data["tasks"]
        st.session_state["storage_warning"] = warning

    # Phase 1: Draft task inputs
    st.session_state.setdefault("input_name", "")
    st.session_state.setdefault("input_deadline", date.today() + timedelta(days=1))
    st.session_state.setdefault("input_difficulty", "Medium")
    st.session_state.setdefault("input_priority", "Medium")
    st.session_state.setdefault("input_minutes", DIFFICULTY_DEFAULT_MINUTES["Medium"])
    st.session_state.setdefault("form_feedback", None)

    # Phase 2: Tonight's free-time & vibe inputs
    st.session_state.setdefault("free_hours", 1)
    st.session_state.setdefault("free_minutes", 30)
    st.session_state.setdefault("energy_level", "Medium")
    st.session_state.setdefault("break_length", 5)

    # Phase 2: Optional leftover money check inputs
    st.session_state.setdefault("budget_enabled", True)
    st.session_state.setdefault("budget_period", "this week")
    st.session_state.setdefault("remaining_budget", 25.0)
    st.session_state.setdefault("spend_coffee", 5.5)
    st.session_state.setdefault("spend_snacks", 6.0)
    st.session_state.setdefault("spend_printing", 0.0)
    st.session_state.setdefault("spend_other", 0.0)

    # Phase 3: Optional Gemini AI key & cached coach result
    st.session_state.setdefault("gemini_api_key", "")
    st.session_state.setdefault("ai_coach_result", None)
    st.session_state.setdefault("ai_coach_fingerprint", None)


# --- Callback handlers ---
def handle_difficulty_change() -> None:
    """Auto-update suggested minutes when difficulty changes (still editable)."""
    chosen = st.session_state["input_difficulty"]
    st.session_state["input_minutes"] = DIFFICULTY_DEFAULT_MINUTES.get(chosen, 45)


def handle_add_task() -> None:
    """Validate and save a new task, resetting only the task name input."""
    name = st.session_state["input_name"].strip()
    if not name:
        st.session_state["form_feedback"] = (
            "error",
            "Give your task a name first—even 'survive calc' works.",
        )
        return

    deadline_str = st.session_state["input_deadline"].isoformat()
    _, updated_tasks = add_task(
        name=name,
        deadline=deadline_str,
        difficulty=st.session_state["input_difficulty"],
        priority=st.session_state["input_priority"],
        estimated_minutes=st.session_state["input_minutes"],
    )

    st.session_state["tasks"] = updated_tasks
    st.session_state["storage_warning"] = None
    st.session_state["input_name"] = ""
    st.session_state["form_feedback"] = ("success", f"Added '{name}' to your stack.")


def handle_toggle(task_id: str) -> None:
    """Toggle a task's completion status."""
    st.session_state["tasks"] = toggle_task_done(task_id)


def handle_delete(task_id: str) -> None:
    """Delete a single task."""
    st.session_state["tasks"] = delete_task(task_id)


def handle_clear_done() -> None:
    """Clear all completed tasks."""
    st.session_state["tasks"] = clear_completed_tasks()


def handle_load_sample_tasks() -> None:
    """Load sample tasks from planner_data.example.json for quick testing/demos."""
    sample_data, _ = load_data(EXAMPLE_DATA_FILE)
    if sample_data["tasks"]:
        # Shift sample deadlines relative to today so demos always look fresh
        today = date.today()
        offsets = [1, 2, 1]
        for idx, task in enumerate(sample_data["tasks"]):
            task["deadline"] = (today + timedelta(days=offsets[idx % len(offsets)])).isoformat()
        save_data(sample_data)
        st.session_state["tasks"] = sample_data["tasks"]
        st.session_state["storage_warning"] = None
        st.session_state["form_feedback"] = ("success", "Loaded sample study tasks—ready to play around!")


def apply_time_preset(hours: int, minutes: int) -> None:
    """Quick preset buttons for tonight's available free time."""
    st.session_state["free_hours"] = hours
    st.session_state["free_minutes"] = minutes


def format_deadline_tag(deadline_iso: str) -> str:
    """Return a chill, human-friendly label for how soon a deadline is."""
    try:
        due = date.fromisoformat(str(deadline_iso))
    except ValueError:
        return str(deadline_iso)

    days_left = (due - date.today()).days
    if days_left < 0:
        return f"🚨 Overdue ({abs(days_left)}d ago)"
    if days_left == 0:
        return "🔥 Due today"
    if days_left == 1:
        return "⚡ Due tomorrow"
    return f"📅 {due.strftime('%b %d')} ({days_left}d left)"


def get_active_gemini_key() -> str:
    """Return the user-entered Gemini API key, or fall back to GEMINI_API_KEY env var."""
    typed = st.session_state.get("gemini_api_key", "").strip()
    if typed:
        return typed
    return os.getenv("GEMINI_API_KEY", "").strip()


# --- Sidebar ---
def render_sidebar() -> None:
    """Sidebar for optional Gemini AI key and quick demo utilities."""
    with st.sidebar:
        st.header("🤖 AI Study Buddy")
        st.caption(
            "Totally optional—the planner works 100% offline. Drop in a Gemini API key "
            "if you want custom AI vibe checks and study tips."
        )

        st.text_input(
            "Gemini API key (optional)",
            type="password",
            key="gemini_api_key",
            placeholder="AIza...",
            help="Stays in memory for this session only (or set GEMINI_API_KEY in your environment).",
        )

        if get_active_gemini_key():
            source_hint = "from sidebar" if st.session_state["gemini_api_key"].strip() else "from GEMINI_API_KEY env"
            st.success(f"✨ Gemini ready ({source_hint})")
        else:
            st.info("🔌 Offline rule-based mode")

        st.divider()
        st.caption("🎓 Built for quick student study sessions—no bloated dashboards, just tonight's plan.")


# --- Render Sections ---
def render_tasks_tab() -> None:
    """Tab 1: Add, check off, and manage upcoming assignments."""
    st.subheader("📝 Dump your upcoming tasks")

    st.text_input(
        "What do you gotta get done?",
        key="input_name",
        placeholder="e.g., Finish Econ worksheet, study bio flashcards...",
    )

    col1, col2 = st.columns(2)
    with col1:
        st.date_input("Deadline", key="input_deadline")
        st.selectbox(
            "Difficulty",
            options=["Easy", "Medium", "Hard"],
            key="input_difficulty",
            on_change=handle_difficulty_change,
        )
    with col2:
        st.selectbox(
            "Priority",
            options=["Low", "Medium", "High"],
            key="input_priority",
        )
        st.number_input(
            "Est. time (minutes)",
            min_value=5,
            max_value=300,
            step=5,
            key="input_minutes",
        )

    st.button(
        "➕ Add to my list",
        type="primary",
        on_click=handle_add_task,
        use_container_width=True,
    )

    feedback = st.session_state.get("form_feedback")
    if feedback:
        kind, message = feedback
        if kind == "error":
            st.error(message)
        else:
            st.success(message)
        st.session_state["form_feedback"] = None

    st.divider()

    tasks = st.session_state["tasks"]
    st.subheader("📚 Your current stack")

    if not tasks:
        st.info("Nothing on your plate yet. Enjoy the peace while it lasts—or add an assignment above!")
        if EXAMPLE_DATA_FILE.exists():
            st.button("📥 Load sample demo tasks", on_click=handle_load_sample_tasks)
        return

    total_count = len(tasks)
    done_count = sum(1 for t in tasks if t.get("done", False))
    remaining_minutes = sum(
        int(t.get("estimated_minutes", 30)) for t in tasks if not t.get("done", False)
    )

    m1, m2, m3 = st.columns(3)
    m1.metric("Tasks left", total_count - done_count)
    m2.metric("Checked off", f"{done_count}/{total_count}")
    m3.metric("Est. work left", f"{remaining_minutes} min")

    st.progress(
        done_count / total_count,
        text=f"Progress: {int((done_count / total_count) * 100)}% done",
    )

    # Unfinished tasks first, then earliest deadline
    sorted_tasks = sorted(tasks, key=lambda t: (bool(t.get("done", False)), str(t.get("deadline", ""))))

    for task in sorted_tasks:
        task_id = task.get("id", "")
        task_name = task.get("name", "Untitled task")
        is_done = bool(task.get("done", False))

        with st.container(border=True):
            c_check, c_info, c_del = st.columns([0.08, 0.78, 0.14])

            with c_check:
                st.checkbox(
                    "Done",
                    value=is_done,
                    key=f"done_{task_id}",
                    label_visibility="collapsed",
                    on_change=handle_toggle,
                    args=(task_id,),
                )

            with c_info:
                title_md = f"~~{task_name}~~" if is_done else f"**{task_name}**"
                st.markdown(title_md)
                meta = (
                    f"{format_deadline_tag(task.get('deadline', ''))}  ·  "
                    f"{DIFFICULTY_BADGE.get(task.get('difficulty', 'Medium'), task.get('difficulty', 'Medium'))}  ·  "
                    f"Priority: {PRIORITY_BADGE.get(task.get('priority', 'Medium'), task.get('priority', 'Medium'))}  ·  "
                    f"⏱️ {task.get('estimated_minutes', 30)} min"
                )
                st.caption(meta)

            with c_del:
                st.button(
                    "🗑️",
                    key=f"del_{task_id}",
                    help="Delete task",
                    on_click=handle_delete,
                    args=(task_id,),
                )

    if done_count > 0:
        st.button("🧹 Clear checked-off tasks", on_click=handle_clear_done)


def render_schedule_tab(budget_summary: dict | None) -> None:
    """Tab 2: Tonight's leftover-time inputs, time-blocked mini-schedule, and AI coach."""
    st.subheader("⏱️ How much leftover time do you have tonight?")

    # Quick preset buttons so testing 0 min, short sprint, or full evening is 1 click
    p1, p2, p3, p4 = st.columns(4)
    p1.button("🌙 0m (Rest)", on_click=apply_time_preset, args=(0, 0), use_container_width=True)
    p2.button("⚡ 45 min", on_click=apply_time_preset, args=(0, 45), use_container_width=True)
    p3.button("🎧 1h 30m", on_click=apply_time_preset, args=(1, 30), use_container_width=True)
    p4.button("📚 2h 30m", on_click=apply_time_preset, args=(2, 30), use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        st.number_input("Hours", min_value=0, max_value=8, step=1, key="free_hours")
    with c2:
        st.number_input("Minutes", min_value=0, max_value=55, step=5, key="free_minutes")

    total_available = (int(st.session_state["free_hours"]) * 60) + int(st.session_state["free_minutes"])

    c3, c4 = st.columns(2)
    with c3:
        st.select_slider(
            "Energy level right now",
            options=["Low", "Medium", "High"],
            key="energy_level",
            help="High = hard stuff first · Low = easy warm-ups first",
        )
    with c4:
        st.slider(
            "Chill break length (min)",
            min_value=0,
            max_value=10,
            step=1,
            key="break_length",
            help="Set to 0 for a straight sprint with no breaks.",
        )

    schedule = generate_schedule(
        tasks=st.session_state["tasks"],
        available_minutes=total_available,
        energy=st.session_state["energy_level"],
        break_minutes=st.session_state["break_length"],
    )

    st.divider()
    st.subheader("🗓️ Tonight's Mini-Schedule")

    # Fingerprint current inputs so cached Gemini blurbs stay in sync with the schedule
    current_fingerprint = (
        tuple((b.get("title"), b.get("minutes")) for b in schedule["blocks"]),
        schedule["status"],
        total_available,
        st.session_state["energy_level"],
        budget_summary["total_planned"] if budget_summary else None,
        budget_summary["remaining_budget"] if budget_summary else None,
    )

    # On-demand Gemini AI vibe check (avoids burning API quota on every slider drag)
    has_key = bool(get_active_gemini_key())
    btn_label = "✨ Ask Gemini for tonight's vibe check" if has_key else "🎧 Refresh built-in vibe check"
    if st.button(btn_label, use_container_width=True):
        with st.spinner("Cooking up tonight's vibe check..."):
            st.session_state["ai_coach_result"] = get_ai_study_coach(
                schedule=schedule,
                energy=st.session_state["energy_level"],
                budget_summary=budget_summary,
                api_key=get_active_gemini_key(),
            )
            st.session_state["ai_coach_fingerprint"] = current_fingerprint

    # Show cached Gemini/coach response if inputs match; otherwise show instant offline coach
    if (
        st.session_state.get("ai_coach_result") is not None
        and st.session_state.get("ai_coach_fingerprint") == current_fingerprint
    ):
        coach = st.session_state["ai_coach_result"]
    else:
        coach = get_ai_study_coach(
            schedule=schedule,
            energy=st.session_state["energy_level"],
            budget_summary=budget_summary,
            api_key=get_active_gemini_key(),
            use_ai=False,  # Never auto-call Gemini on slider drags; wait for button click
        )

    # Coach card
    with st.container(border=True):
        st.markdown(f"**{coach['vibe_blurb']}**")
        st.caption(f"💡 **Quick tip:** {coach['study_tip']}")
        st.caption(coach["status_note"])

    # Friendly empty / rest states
    if schedule["status"] in ("rest", "all_clear"):
        return

    # Time usage metrics + strict cap progress bar
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Free time", f"{schedule['total_available']}m")
    m2.metric("Study", f"{schedule['study_minutes']}m")
    m3.metric("Chill breaks", f"{schedule['break_minutes_total']}m")
    m4.metric("Buffer left", f"{schedule['buffer_minutes']}m")

    used_ratio = min(1.0, schedule["total_scheduled"] / schedule["total_available"])
    used_pct = int(round(used_ratio * 100))
    st.progress(
        used_ratio,
        text=(
            f"Time used: {schedule['total_scheduled']} / {schedule['total_available']} min "
            f"({used_pct}%) — fits strictly inside tonight's window"
        ),
    )

    # Render time-block cards
    for block in schedule["blocks"]:
        time_range = f"{block['start_label']} – {block['end_label']}"

        if block["type"] == "break":
            with st.container(border=True):
                st.markdown(f"☕ **{block['title']}**  `{time_range}`")
                st.caption(block["tip"])
        else:
            with st.container(border=True):
                left, right = st.columns([0.75, 0.25])
                with left:
                    icon = "🧩" if block["is_partial"] else "📘"
                    st.markdown(f"{icon} **{block['title']}**")
                with right:
                    st.markdown(f"`{time_range}`")

                details = (
                    f"{format_deadline_tag(block['deadline'])}  ·  "
                    f"{DIFFICULTY_BADGE.get(block['difficulty'], block['difficulty'])}  ·  "
                    f"Priority: {PRIORITY_BADGE.get(block['priority'], block['priority'])}  ·  "
                    f"⏱️ {block['minutes']} min"
                )
                if block["is_partial"]:
                    leftover_task_min = max(0, block["original_minutes"] - block["minutes"])
                    details += f"  ·  (~{leftover_task_min} min left for later)"
                st.caption(details)

    # Unscheduled overflow tasks (calmly parked so the student doesn't feel overwhelmed)
    unscheduled = schedule["unscheduled_tasks"]
    if unscheduled:
        with st.expander(
            f"💤 Saved for later ({len(unscheduled)} task{'s' if len(unscheduled) != 1 else ''} didn't fit tonight)"
        ):
            for task in unscheduled:
                st.write(
                    f"- **{task.get('name', 'Untitled task')}** "
                    f"({task.get('estimated_minutes', 30)} min · "
                    f"{format_deadline_tag(task.get('deadline', ''))})"
                )

    # Subtle crossover note from the Money Check tab if enabled
    if coach.get("budget_note"):
        st.divider()
        st.caption("💸 **Leftover money check:** " + coach["budget_note"])


def render_budget_tab() -> dict | None:
    """Tab 3: Optional simple spending check for coffee, snacks, and printing."""
    st.subheader("💸 Leftover money check")
    st.caption("Optional vibe check so one study-session boba run doesn't nuke your budget.")

    enabled = st.toggle("Enable leftover money check", key="budget_enabled")
    if not enabled:
        st.info("Money check is turned off. Flip the toggle above anytime you want a quick wallet check.")
        return None

    c1, c2 = st.columns(2)
    with c1:
        st.selectbox(
            "Budget timeframe",
            options=["today", "this week"],
            key="budget_period",
        )
    with c2:
        st.number_input(
            "Remaining budget ($)",
            min_value=0.0,
            max_value=2000.0,
            step=1.0,
            format="%.2f",
            key="remaining_budget",
        )

    st.markdown("**Planned study-session spending tonight**")
    e1, e2 = st.columns(2)
    with e1:
        st.number_input(
            "☕ Coffee / Boba ($)",
            min_value=0.0,
            max_value=200.0,
            step=0.5,
            format="%.2f",
            key="spend_coffee",
        )
        st.number_input(
            "🖨️ Printing / Supplies ($)",
            min_value=0.0,
            max_value=200.0,
            step=0.5,
            format="%.2f",
            key="spend_printing",
        )
    with e2:
        st.number_input(
            "🍜 Snacks / Food ($)",
            min_value=0.0,
            max_value=200.0,
            step=0.5,
            format="%.2f",
            key="spend_snacks",
        )
        st.number_input(
            "🎒 Other ($)",
            min_value=0.0,
            max_value=200.0,
            step=0.5,
            format="%.2f",
            key="spend_other",
        )

    result = check_budget(
        remaining_budget=st.session_state["remaining_budget"],
        planned_expenses={
            "Coffee / Boba": st.session_state["spend_coffee"],
            "Snacks / Food": st.session_state["spend_snacks"],
            "Printing / Supplies": st.session_state["spend_printing"],
            "Other": st.session_state["spend_other"],
        },
        period_label=st.session_state["budget_period"],
    )

    st.divider()

    m1, m2, m3 = st.columns(3)
    m1.metric("Leftover budget", f"${result['remaining_budget']:.2f}")
    m2.metric("Planned tonight", f"${result['total_planned']:.2f}")
    leftover_label = (
        f"-${abs(result['leftover_after']):.2f}"
        if result["leftover_after"] < 0
        else f"${result['leftover_after']:.2f}"
    )
    m3.metric("Left after tonight", leftover_label)

    st.progress(
        result["progress_ratio"],
        text=f"Budget used: {result['percent_used']:.0f}% of your remaining budget for {result['period_label']}",
    )

    if result["status"] == "over":
        st.error(result["message"])
    elif result["status"] == "tight":
        st.warning(result["message"])
    elif result["status"] in ("chill", "zero_spend"):
        st.success(result["message"])
    else:
        st.info(result["message"])

    return result


# --- App Execution ---
init_session_state()
render_sidebar()

st.title("🎧 Leftover-Time Study Planner")
st.caption("How cooked is your schedule tonight? Toss in your tasks, set your free time, and get a realistic plan.")

if st.session_state.get("storage_warning"):
    st.warning(st.session_state["storage_warning"])

# Compute live budget summary if enabled (so Tonight's Plan can also display a subtle heads-up)
live_budget_summary = None
if st.session_state.get("budget_enabled", False):
    live_budget_summary = check_budget(
        remaining_budget=st.session_state["remaining_budget"],
        planned_expenses={
            "Coffee / Boba": st.session_state["spend_coffee"],
            "Snacks / Food": st.session_state["spend_snacks"],
            "Printing / Supplies": st.session_state["spend_printing"],
            "Other": st.session_state["spend_other"],
        },
        period_label=st.session_state["budget_period"],
    )

# Keep tab labels static so Streamlit preserves the active tab across reruns
tab_tasks, tab_schedule, tab_budget = st.tabs(
    ["📝 Tasks", "⏱️ Tonight's Plan", "💸 Money Check"]
)

with tab_tasks:
    render_tasks_tab()

with tab_schedule:
    render_schedule_tab(live_budget_summary)

with tab_budget:
    render_budget_tab()
