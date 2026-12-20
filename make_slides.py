from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

# ---------- Colors ----------
DARK = RGBColor(0x0F, 0x17, 0x2A)        # deep navy background
CARD = RGBColor(0x1E, 0x29, 0x3B)        # card surface
ACCENT = RGBColor(0x38, 0xBD, 0xF8)      # sky blue accent
TEXT = RGBColor(0xF8, 0xFA, 0xFC)        # off-white text
MUTED = RGBColor(0x94, 0xA3, 0xB8)       # muted gray text
CHIP_AI = RGBColor(0x0F, 0x76, 0x6E)     # teal
CHIP_STREAM = RGBColor(0x7C, 0x3A, 0xED) # purple
CHIP_OFF = RGBColor(0xB4, 0x53, 0x09)    # orange

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]

def add_slide(bg_color=DARK):
    slide = prs.slides.add_slide(BLANK)
    # background rectangle
    rect = slide.shapes.add_shape(1, 0, 0, prs.slide_width, prs.slide_height)  # 1 = rectangle
    rect.fill.solid()
    rect.fill.fore_color.rgb = bg_color
    rect.line.fill.background()
    rect.shadow.inherit = False
    return slide

def add_text(slide, left, top, width, height, text, size=24, color=TEXT, bold=False, align=PP_ALIGN.LEFT, font="Segoe UI"):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.bold = bold
    run.font.name = font
    return tb

def add_bullets(slide, left, top, width, height, items, size=18, color=TEXT, gap=6):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    first = True
    for item in items:
        if first:
            p = tf.paragraphs[0]
            first = False
        else:
            p = tf.add_paragraph()
        p.space_after = Pt(gap)
        run = p.add_run()
        run.text = "➜  " + item
        run.font.size = Pt(size)
        run.font.color.rgb = color
        run.font.name = "Segoe UI"
    return tb

def add_chip(slide, left, top, text, color, size=14):
    chip = slide.shapes.add_shape(1, Inches(left), Inches(top), Inches(2.2), Inches(0.45))
    chip.fill.solid()
    chip.fill.fore_color.rgb = color
    chip.line.fill.background()
    chip.shadow.inherit = False
    tf = chip.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.color.rgb = TEXT
    run.font.bold = True
    run.font.name = "Segoe UI"
    # vertically center
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    return chip

# =========================================================
# SLIDE 1 — Title
# =========================================================
s = add_slide()
add_text(s, 0.9, 1.6, 11.5, 1.2, "AI in Practice — Final Project", size=34, color=ACCENT, bold=True)
add_text(s, 0.9, 2.6, 11.5, 1.5, "Budget & Leftover-Time Study Planner", size=48, color=TEXT, bold=True)
add_text(s, 0.9, 4.0, 11.5, 0.7, "An 18-year-old’s AI project for real student life.", size=20, color=MUTED)
add_text(s, 0.9, 4.6, 11.5, 0.6, "No corporate buzzwords — just tonight’s homework.", size=18, color=MUTED)
add_chip(s, 0.9, 5.4, "Streamlit", CHIP_STREAM)
add_chip(s, 3.3, 5.4, "Gemini AI (optional)", CHIP_AI)
add_chip(s, 6.2, 5.4, "100% offline fallback", CHIP_OFF)
add_text(s, 0.9, 6.6, 11.5, 0.5, "Kent3234 · NDHU AI Course · Presented live with demo", size=14, color=MUTED)

# =========================================================
# SLIDE 2 — The Problem
# =========================================================
s = add_slide()
add_text(s, 0.9, 0.7, 11.5, 0.8, "The problem I actually had", size=32, color=ACCENT, bold=True)
add_bullets(s, 0.9, 1.8, 11.5, 4.5, [
    "3 PM: “I have so much to do… but where do I start?”",
    "11 PM: “Wait, I only have 45 minutes left before I need to sleep.”",
    "$0 left: one boba run killed my weekly budget again",
    "AI tools either need a credit card or crash when the internet drops",
], size=20, gap=14)
add_text(s, 0.9, 6.2, 11.5, 0.8, "So I built something that fits my actual life — not a productivity guru’s life.", size=18, color=MUTED)

# =========================================================
# SLIDE 3 — What I Built
# =========================================================
s = add_slide()
add_text(s, 0.9, 0.4, 11.5, 0.8, "What I built", size=32, color=ACCENT, bold=True)

cards = [
    ("📝 Task Input + JSON Storage", "Add assignments with deadline, difficulty, priority, time estimate. Saves to local JSON — zero database setup."),
    ("⏱️ Leftover-Time Scheduler", "Energy-based ordering, strict time cap (never overflows your free time), partial blocks for big tasks, auto chill breaks."),
    ("💸 Money Check", "Planned coffee/snacks/printing vs. remaining budget. Casual warnings when you’re about to go broke."),
    ("🤖 AI Study Coach", "Gemini vibe check + study tip — but if no key / bad key / no internet, it falls back to rule-based advice instantly."),
]
positions = [(0.9, 1.5), (6.9, 1.5), (0.9, 4.0), (6.9, 4.0)]
for (title, body), (lx, ly) in zip(cards, positions):
    card = s.shapes.add_shape(1, Inches(lx), Inches(ly), Inches(5.6), Inches(2.2))
    card.fill.solid()
    card.fill.fore_color.rgb = CARD
    card.line.color.rgb = ACCENT
    card.line.width = Pt(1.5)
    card.shadow.inherit = False
    tf = card.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = title
    run.font.size = Pt(18)
    run.font.bold = True
    run.font.color.rgb = ACCENT
    p2 = tf.add_paragraph()
    run2 = p2.add_run()
    run2.text = body
    run2.font.size = Pt(13)
    run2.font.color.rgb = TEXT

# =========================================================
# SLIDE 4 — The AI Part
# =========================================================
s = add_slide()
add_text(s, 0.9, 0.4, 11.5, 0.8, "The “AI” part (and why it doesn’t break)", size=30, color=ACCENT, bold=True)

# Left: when Gemini works
card1 = s.shapes.add_shape(1, Inches(0.9), Inches(1.6), Inches(5.6), Inches(2.8))
card1.fill.solid(); card1.fill.fore_color.rgb = CARD; card1.line.fill.background(); card1.shadow.inherit = False
tf = card1.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
p = tf.paragraphs[0]; run = p.add_run(); run.text = "✨ When Gemini works"; run.font.size = Pt(18); run.font.bold = True; run.font.color.rgb = ACCENT
for t in ["Casual vibe blurb for tonight’s schedule", "Study tip tailored to your energy + first block", "Budget nudge in student language", "Returns clean JSON"]:
    p = tf.add_paragraph(); run = p.add_run(); run.text = "➜  " + t; run.font.size = Pt(13); run.font.color.rgb = TEXT

# Right: when Gemini doesn't
card2 = s.shapes.add_shape(1, Inches(6.9), Inches(1.6), Inches(5.6), Inches(2.8))
card2.fill.solid(); card2.fill.fore_color.rgb = CARD; card2.line.fill.background(); card2.shadow.inherit = False
tf = card2.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
p = tf.paragraphs[0]; run = p.add_run(); run.text = "🔌 When Gemini doesn’t"; run.font.size = Pt(18); run.font.bold = True; run.font.color.rgb = ACCENT
for t in ["No API key → built-in coach", "Bad key / quota exceeded → built-in coach", "No internet → built-in coach", "Malformed JSON → built-in coach"]:
    p = tf.add_paragraph(); run = p.add_run(); run.text = "➜  " + t; run.font.size = Pt(13); run.font.color.rgb = TEXT

add_text(s, 0.9, 4.8, 11.5, 0.9, "fallback_reason: “error” → rule-based coach    |    use_ai=False → no network call ever", size=16, color=ACCENT, bold=True)
add_text(s, 0.9, 5.7, 11.5, 0.8, "AI is a bonus, not a dependency. The demo never dies.", size=18, color=MUTED)

# =========================================================
# SLIDE 5 — Scheduler Logic
# =========================================================
s = add_slide()
add_text(s, 0.9, 0.4, 11.5, 0.8, "How the scheduler thinks", size=32, color=ACCENT, bold=True)
add_bullets(s, 0.9, 1.6, 11.5, 4.2, [
    "Urgency: Overdue = 100 pts, Due today = 90, Tomorrow = 75… sooner = higher",
    "Energy fit: High energy → hard tasks first. Low energy → quick warm-ups first",
    "Strict cap: Study + breaks ≤ your free minutes. Never overflows.",
    "Partial blocks: “Make a dent in Econ — 30 min” if the task is too big",
    "Chill breaks: 0–10 min, only between study blocks (never trailing)",
], size=18, gap=12)
add_chip(s, 0.9, 6.2, "free time = 0 → “Take the night off”", CHIP_OFF)
add_chip(s, 5.2, 6.2, "all done → “Enjoy the guilt-free evening”", CHIP_AI)

# =========================================================
# SLIDE 6 — Live Demo
# =========================================================
s = add_slide()
add_text(s, 0.9, 0.5, 11.5, 0.8, "Live demo", size=32, color=ACCENT, bold=True)
add_text(s, 0.9, 1.5, 11.5, 0.6, "Running locally on my laptop (Streamlit):", size=18, color=MUTED)
code_box = s.shapes.add_shape(1, Inches(0.9), Inches(2.1), Inches(11.5), Inches(1.3))
code_box.fill.solid(); code_box.fill.fore_color.rgb = CARD; code_box.line.color.rgb = ACCENT; code_box.shadow.inherit = False
tf = code_box.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
p = tf.paragraphs[0]; run = p.add_run(); run.text = "pip install -r requirements.txt\nstreamlit run app.py"; run.font.size = Pt(18); run.font.color.rgb = ACCENT; run.font.bold = True; run.font.name = "Consolas"
add_bullets(s, 0.9, 3.8, 11.5, 1.6, [
    "📝 Tasks tab — add & check off assignments",
    "⏱️ Tonight’s Plan — time-blocked schedule + AI vibe check",
    "💸 Money Check — coffee vs. budget heads-up",
], size=16, gap=8)
add_text(s, 0.9, 5.8, 11.5, 0.8, "Website & code: https://kent9443.github.io/budget-time-planner/", size=16, color=ACCENT, bold=True)

# =========================================================
# SLIDE 7 — What I Learned
# =========================================================
s = add_slide()
add_text(s, 0.9, 0.4, 11.5, 0.8, "What I learned about AI", size=32, color=ACCENT, bold=True)
add_bullets(s, 0.9, 1.6, 11.5, 4.2, [
    "Fallbacks save demos — build offline first, add AI on top.",
    "API keys are fragile (bad key, quota, no internet) — plan for all of them.",
    "Simple weights beat complex models — urgency + energy scoring is explainable.",
    "Keep the copy human — “Schedule’s a little cooked” beats “Optimize your productivity synergy.”",
], size=18, gap=14)
add_text(s, 0.9, 6.0, 11.5, 0.8, "Build for real life, not for a demo that only works with perfect Wi-Fi.", size=18, color=ACCENT, bold=True)

# =========================================================
# SLIDE 8 — Thanks
# =========================================================
s = add_slide()
add_text(s, 0.9, 2.0, 11.5, 1.2, "Thanks!", size=48, color=ACCENT, bold=True)
add_text(s, 0.9, 3.2, 11.5, 0.7, "Questions?", size=24, color=TEXT)
code_box = s.shapes.add_shape(1, Inches(0.9), Inches(4.0), Inches(11.5), Inches(1.1))
code_box.fill.solid(); code_box.fill.fore_color.rgb = CARD; code_box.line.color.rgb = ACCENT; code_box.shadow.inherit = False
tf = code_box.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
p = tf.paragraphs[0]; run = p.add_run(); run.text = "https://github.com/Kent9443/budget-time-planner"; run.font.size = Pt(20); run.font.color.rgb = TEXT; run.font.bold = True; run.font.name = "Consolas"
add_text(s, 0.9, 5.6, 11.5, 0.6, "Built by Kent3234 · Budget & Leftover-Time Study Planner · AI Course Final Project", size=14, color=MUTED)

prs.save("Study_Planner_Presentation.pptx")
print("Saved Study_Planner_Presentation.pptx")
