"""
app.py — Streamlit UI for the Budget & Leftover-Time Study Planner.

Phase 1 (MVP):
- Casual college-student UI
- Add, view, complete, and delete assignments/tasks
- Persistent local JSON storage via storage.py
- Session state preservation so in-progress inputs don't reset on Streamlit reruns
"""

from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from storage import (
    DIFFICULTY_DEFAULT_MINUTES,
    add_task,
    clear_completed_tasks,
    delete_task,
    load_data,
    toggle_task_done,
)

# --- Page setup ---
st.set_page_config(
    page_title="Leftover-Time Study Planner",
    page_icon="🎧",
    layout="centered",
)


def init_session_state() -> None:
    """Initialize persistent UI state so inputs survive Streamlit reruns."""
    if "tasks" not in st.session_state:
        data, warning = load_data()
        st.session_state["tasks"] = data["tasks"]
        st.session_state["storage_warning"] = warning

    # Keep draft task inputs in session_state so clicking buttons elsewhere won't wipe them
    if "input_name" not in st.session_state:
        st.session_state["input_name"] = ""
    if "input_deadline" not in st.session_state:
        st.session_state["input_deadline"] = date.today() + timedelta(days=1)
    if "input_difficulty" not in st.session_state:
        st.session_state["input_difficulty"] = "Medium"
    if "input_priority" not in st.session_state:
        st.session_state["input_priority"] = "Medium"
    if "input_minutes" not in st.session_state:
        st.session_state["input_minutes"] = DIFFICULTY_DEFAULT_MINUTES["Medium"]
    if "form_feedback" not in st.session_state:
        st.session_state["form_feedback"] = None


def handle_difficulty_change() -> None:
    """Auto-update suggested minutes when difficulty changes (user can still tweak it)."""
    chosen = st.session_state["input_difficulty"]
    st.session_state["input_minutes"] = DIFFICULTY_DEFAULT_MINUTES.get(chosen, 45)


def handle_add_task() -> None:
    """Validate and save a new task, then reset only the task name field."""
    name = st.session_state["input_name"].strip()
    if not name:
        st.session_state["form_feedback"] = ("error", "Give your task a name first—even 'survive calc' works.")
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


def format_deadline_tag(deadline_iso: str) -> str:
    """Return a chill, human-friendly label for how soon a deadline is."""
    try:
        due = date.fromisoformat(deadline_iso)
    except ValueError:
        return deadline_iso

    days_left = (due - date.today()).days
    if days_left < 0:
        return f"🚨 Overdue ({abs(days_left)}d ago)"
    if days_left == 0:
        return "🔥 Due today"
    if days_left == 1:
        return "⚡ Due tomorrow"
    return f"📅 {due.strftime('%b %d')} ({days_left}d left)"


# --- App Execution ---
init_session_state()

# Header
st.title("🎧 Leftover-Time Study Planner")
st.caption("How cooked is your schedule tonight? Toss your assignments in below and let's see what we're working with.")

# Show a friendly banner if planner_data.json was corrupted on load
if st.session_state.get("storage_warning"):
    st.warning(st.session_state["storage_warning"])

# --- Section 1: Add a Task ---
st.subheader("📝 Dump your upcoming tasks")

# Notice we avoid st.form here so difficulty -> default minutes updates live
# and all widget values stay safely backed by st.session_state across reruns.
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

st.button("➕ Add to my list", type="primary", on_click=handle_add_task, use_container_width=True)

# Feedback banner right under the button
feedback = st.session_state.get("form_feedback")
if feedback:
    kind, message = feedback
    if kind == "error":
        st.error(message)
    else:
        st.success(message)
    # Clear feedback after displaying once
    st.session_state["form_feedback"] = None

st.divider()

# --- Section 2: Task List & Quick Progress ---
tasks = st.session_state["tasks"]
st.subheader("📚 Your current stack")

if not tasks:
    st.info("Nothing on your plate yet. Enjoy the peace while it lasts—or add an assignment above!")
else:
    total_count = len(tasks)
    done_count = sum(1 for t in tasks if t["done"])
    remaining_minutes = sum(t["estimated_minutes"] for t in tasks if not t["done"])

    # Quick chill stats
    m1, m2, m3 = st.columns(3)
    m1.metric("Tasks left", total_count - done_count)
    m2.metric("Checked off", f"{done_count}/{total_count}")
    m3.metric("Est. work left", f"{remaining_minutes} min")

    st.progress(done_count / total_count, text=f"Progress: {int((done_count / total_count) * 100)}% done")

    # Sort view: unfinished first, then earliest deadline
    sorted_tasks = sorted(tasks, key=lambda t: (t["done"], t["deadline"]))

    difficulty_badge = {"Easy": "🟢 Easy", "Medium": "🟡 Med", "Hard": "🔴 Hard"}
    priority_badge = {"Low": "Low", "Medium": "Med", "High": "🔥 High"}

    for task in sorted_tasks:
        with st.container(border=True):
            c_check, c_info, c_del = st.columns([0.08, 0.78, 0.14])

            with c_check:
                st.checkbox(
                    "Done",
                    value=task["done"],
                    key=f"done_{task['id']}",
                    label_visibility="collapsed",
                    on_change=handle_toggle,
                    args=(task["id"],),
                )

            with c_info:
                title_md = f"~~{task['name']}~~" if task["done"] else f"**{task['name']}**"
                st.markdown(title_md)
                meta = (
                    f"{format_deadline_tag(task['deadline'])}  ·  "
                    f"{difficulty_badge.get(task['difficulty'], task['difficulty'])}  ·  "
                    f"Priority: {priority_badge.get(task['priority'], task['priority'])}  ·  "
                    f"⏱️ {task['estimated_minutes']} min"
                )
                st.caption(meta)

            with c_del:
                st.button(
                    "🗑️",
                    key=f"del_{task['id']}",
                    help="Delete task",
                    on_click=handle_delete,
                    args=(task["id"],),
                )

    if done_count > 0:
        st.button("🧹 Clear checked-off tasks", on_click=handle_clear_done)

st.divider()
st.caption("✨ Coming in Phase 2: Tonight's leftover-time mini-schedule + chill breaks + leftover money check.")
