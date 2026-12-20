# 🎧 Budget & Leftover-Time Study Planner

A chill, local Python + Streamlit study planner that turns whatever leftover free time (and leftover budget) you have tonight into a realistic, time-blocked mini-schedule with built-in chill breaks.

No bloated dashboards, no corporate productivity guilt—just dump your assignments, tell it how cooked your evening is, and get a doable plan.

---

## 🚀 Run Locally

Requires Python 3.10+.

```bash
pip install -r requirements.txt && streamlit run app.py
```

On Windows PowerShell:

```powershell
pip install -r requirements.txt
streamlit run app.py
```

The app opens in your browser at `http://localhost:8501` and saves your tasks locally in `planner_data.json` (gitignored so your personal homework stays private). Want to test it right away? Hit **📥 Load sample demo tasks** on an empty stack.

---

## ✨ Optional: Gemini AI Vibes

The entire app works **100% offline** with its built-in rule-based scheduler and study coach.

If you want personalized AI vibe checks, study tips, and wallet nudges via the Gemini API (`google-genai`), either:

1. **Paste your key in the app sidebar** under **🤖 AI Study Buddy** (kept in session memory only), **or**
2. **Set the `GEMINI_API_KEY` environment variable** before running Streamlit:

```powershell
# PowerShell
$env:GEMINI_API_KEY="your-api-key-here"
streamlit run app.py
```

```bash
# macOS / Linux
export GEMINI_API_KEY="your-api-key-here"
streamlit run app.py
```

If no key is set—or if Gemini hits a bad key, quota limit, or offline error—the app catches it gracefully and falls back to the built-in study coach without crashing.

---

## 📸 Screenshots

### 📝 Tasks Tab
Dump assignments with deadlines, difficulty, priority, and auto-suggested durations, then track progress with checkboxes.

![Tasks tab](screenshots/tasks.png)

### ⏱️ Tonight's Plan Tab
Strictly fits study blocks + automatic **Chill breaks** inside your leftover window, turns oversized tasks into `"Make a dent in ..."` partial blocks, and handles `0 min` free time with a friendly *"take the night off"* message.

![Tonight's Plan tab](screenshots/tonights_plan.png)

### 💸 Money Check Tab
Optional quick wallet check so a late-night boba or snack run doesn't quietly wipe out your leftover weekly budget.

![Money Check tab](screenshots/money_check.png)

---

## 🛠️ How It Was Built (3 Phases)

1. **Phase 1 — MVP Storage (`storage.py` + base `app.py`)**
   - Task input form, completion checkboxes, progress bar, and local JSON persistence (`planner_data.json`, gitignored, with `planner_data.example.json` for reference).
   - Graceful recovery if the JSON file is missing or corrupted, plus `st.session_state` so inputs survive Streamlit reruns.
2. **Phase 2 — Leftover-Time Scheduler & Budget Check (`planner.py`)**
   - Rule-based priority + energy-fit sorting (urgent deadlines first; harder tasks up front on high energy, quick warm-ups on low energy).
   - Strict time-cap loop (never overflows available minutes), partial blocks for oversized tasks, auto 5–10 min chill breaks, and friendly `free time = 0` handling.
   - Optional **Leftover money check** calculator with budget progress bar and casual spending warnings.
3. **Phase 3 — Gemini AI Polish & UI Cleanup**
   - Added on-demand Gemini API (`google-genai`) study coach with sidebar key entry, input fingerprinting, and full error fallback.
   - Cleaned up the 3-tab UI, added 1-click sample demo task loading, and kept the tone casual throughout.

---

## 📁 Project Files

```text
planner/
├── app.py                     # Streamlit UI (Tasks, Tonight's Plan, Money Check + AI sidebar)
├── planner.py                 # Rule-based scheduler, budget check, & Gemini AI coach (+ fallback)
├── storage.py                 # Local JSON persistence with corrupted-file recovery
├── requirements.txt           # streamlit + google-genai
├── planner_data.example.json  # Sample tasks for testing & demos
└── screenshots/               # UI screenshots for this README
```
