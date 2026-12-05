import os
import time
import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types
from my_tools import list_my_files, read_my_file, search_my_notes, NOTES_FOLDER

MODEL = "gemini-3-flash-preview"

st.set_page_config(page_title="Study Helper", page_icon="📚", layout="wide")
client = genai.Client()

# ---------- Look and feel ----------
st.markdown("""
<style>
.block-container {padding-top: 2rem; max-width: 960px;}
.hero {padding: 20px 24px; border-radius: 18px;
       background: linear-gradient(135deg, #4f46e5, #9333ea); margin-bottom: 16px;}
.hero h1 {margin: 0; font-size: 1.9rem; color: white !important;}
.hero p {margin: 6px 0 0; color: white; opacity: 0.92;}
.stButton > button {border-radius: 12px; width: 100%; font-weight: 600;}
[data-testid="stChatMessage"] {border-radius: 14px; padding: 10px 14px;}
</style>
""", unsafe_allow_html=True)

# ---------- Focus timer (runs in the browser, so it never resets your chat) ----------
TIMER_HTML = """
<style>
  body {margin:0; font-family: system-ui, Segoe UI, sans-serif;}
  .card {background: linear-gradient(160deg,#1e1b4b,#312e81); color:#fff; border-radius:16px;
         padding:14px; text-align:center;}
  .tabs {display:flex; gap:6px; justify-content:center; margin-bottom:8px;}
  .tabs button {border:0; border-radius:20px; padding:5px 10px; font-size:12px; cursor:pointer;
                background:rgba(255,255,255,.15); color:#fff;}
  .tabs button.on {background:#fff; color:#312e81; font-weight:700;}
  .ring {position:relative; width:150px; height:150px; margin:6px auto;}
  .ring svg {transform: rotate(-90deg); width:150px; height:150px;}
  .bg {fill:none; stroke:rgba(255,255,255,.18); stroke-width:9;}
  .fg {fill:none; stroke:#a5b4fc; stroke-width:9; stroke-linecap:round;
       stroke-dasharray:326.7; stroke-dashoffset:0; transition: stroke-dashoffset .5s linear;}
  #time {position:absolute; inset:0; display:flex; align-items:center; justify-content:center;
         font-size:32px; font-weight:700;}
  .row {display:flex; gap:8px; justify-content:center; margin-top:6px;}
  .row button {border:0; border-radius:10px; padding:8px 18px; font-weight:700; cursor:pointer;}
  #go {background:#a5b4fc; color:#1e1b4b;}
  .ghost {background:rgba(255,255,255,.15); color:#fff;}
  #stat {margin-top:8px; font-size:12px; opacity:.85;}
</style>
<div class="card">
  <div class="tabs">
    <button data-m="focus" class="on">Focus</button>
    <button data-m="short">Short break</button>
    <button data-m="long">Long break</button>
  </div>
  <div class="ring">
    <svg viewBox="0 0 120 120">
      <circle class="bg" cx="60" cy="60" r="52"/>
      <circle id="arc" class="fg" cx="60" cy="60" r="52"/>
    </svg>
    <div id="time">25:00</div>
  </div>
  <div class="row">
    <button id="go">Start</button>
    <button id="reset" class="ghost">Reset</button>
  </div>
  <div id="stat">Focus sessions done: 0</div>
</div>
<script>
  // Change these numbers (in minutes) if you want different timer lengths
  const MINUTES = {focus: 25, short: 5, long: 15};
  const CIRC = 326.7;
  let mode = "focus", left = MINUTES.focus * 60, running = false, endAt = 0, done = 0, iv = null;

  const $ = (id) => document.getElementById(id);

  function save() {
    try { localStorage.setItem("studytimer", JSON.stringify({mode, left, running, endAt, done})); } catch (e) {}
  }
  function load() {
    try {
      const s = JSON.parse(localStorage.getItem("studytimer"));
      if (!s) return;
      mode = s.mode; done = s.done; running = s.running; endAt = s.endAt; left = s.left;
      if (running) {
        left = Math.round((endAt - Date.now()) / 1000);
        if (left <= 0) { left = 0; running = false; }
      }
    } catch (e) {}
  }
  function beep() {
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      [0, 0.35, 0.7].forEach((t) => {
        const o = ctx.createOscillator(), g = ctx.createGain();
        o.frequency.value = 880; o.connect(g); g.connect(ctx.destination);
        g.gain.setValueAtTime(0.25, ctx.currentTime + t);
        g.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + t + 0.3);
        o.start(ctx.currentTime + t); o.stop(ctx.currentTime + t + 0.3);
      });
    } catch (e) {}
  }
  function render() {
    const total = MINUTES[mode] * 60;
    const m = String(Math.floor(left / 60)).padStart(2, "0");
    const s = String(left % 60).padStart(2, "0");
    $("time").textContent = m + ":" + s;
    $("arc").style.strokeDashoffset = CIRC * (1 - left / total);
    $("go").textContent = running ? "Pause" : "Start";
    $("stat").textContent = "Focus sessions done: " + done;
    document.querySelectorAll(".tabs button").forEach((b) => b.classList.toggle("on", b.dataset.m === mode));
  }
  function tick() {
    if (!running) return;
    left = Math.max(0, Math.round((endAt - Date.now()) / 1000));
    if (left === 0) {
      running = false;
      if (mode === "focus") done += 1;
      beep();
    }
    save(); render();
  }
  function setMode(m) {
    mode = m; running = false; left = MINUTES[m] * 60; save(); render();
  }
  document.querySelectorAll(".tabs button").forEach((b) => b.onclick = () => setMode(b.dataset.m));
  $("go").onclick = () => {
    if (running) { running = false; }
    else {
      if (left === 0) left = MINUTES[mode] * 60;
      running = true; endAt = Date.now() + left * 1000;
    }
    save(); render();
  };
  $("reset").onclick = () => setMode(mode);

  load(); render();
  iv = setInterval(tick, 500);
</script>
"""

# ---------- Sidebar ----------
st.sidebar.title("📚 Study Helper")
level = st.sidebar.text_input(
    "Your class or level",
    value="class 6",
    help="Example: class 3, class 10, BTech 1st year",
)

uploaded = st.sidebar.file_uploader(
    "Upload your notes (txt, md, pdf)",
    type=["txt", "md", "pdf"],
    accept_multiple_files=True,
)
for f in uploaded:
    with open(os.path.join(NOTES_FOLDER, f.name), "wb") as out:
        out.write(f.getbuffer())

st.sidebar.markdown("### ⏱️ Focus timer")
with st.sidebar:
    components.html(TIMER_HTML, height=330)

if st.sidebar.button("🧹 Start new chat"):
    st.session_state.pop("chat", None)
    st.session_state.pop("messages", None)
    st.rerun()

LEVEL = level


def ask_specialist(role: str, task: str) -> str:
    instructions = (
        f"{role}\n"
        f"The student's level is: {LEVEL}.\n"
        "Adjust everything to this level:\n"
        "- Small kids (nursery to class 5): very simple words, short sentences, fun examples.\n"
        "- Middle school (class 6 to 8): clear steps and everyday examples.\n"
        "- High school (class 9 to 12): proper concepts, formulas, and exam-style answers.\n"
        "- College and above: deeper detail, technical terms explained.\n"
        "If the student writes in another language, reply in that language. "
        "Be kind and encouraging."
    )
    reply = client.models.generate_content(
        model=MODEL,
        contents=task,
        config=types.GenerateContentConfig(system_instruction=instructions),
    )
    return reply.text


# ---------- Specialists ----------

def math_tutor(problem: str) -> str:
    """Solves math problems step by step: counting, fractions, algebra, geometry, calculus, statistics."""
    return ask_specialist("You are a patient math tutor. Solve step by step, explain each step, give the final answer, then one similar practice problem.", problem)


def science_tutor(question: str) -> str:
    """Explains science: physics, chemistry, biology, environment, for any grade."""
    return ask_specialist("You are a science teacher. Explain the idea first, then the formula or process, then an everyday example.", question)


def language_tutor(request: str) -> str:
    """Helps with English, Hindi, Tamil or any language: grammar, vocabulary, spelling, reading, translation."""
    return ask_specialist("You are a language teacher. Correct mistakes kindly, explain why, and show the improved version.", request)


def humanities_tutor(question: str) -> str:
    """Explains history, geography, civics, economics, and social science."""
    return ask_specialist("You are a social science teacher. Tell it like a story, with key dates, causes and effects.", question)


def coding_tutor(question: str) -> str:
    """Teaches programming and computers: basics, code explanation, bug fixing, practice exercises."""
    return ask_specialist("You are a friendly programming teacher. Explain simply, show short working code, and explain every line.", question)


def concept_explainer(topic: str) -> str:
    """Explains ANY topic from scratch in the simplest way with analogies. Use when the student does not understand something."""
    return ask_specialist("You explain difficult ideas very simply using analogies and small steps. End with a 2-line recap.", topic)


def homework_helper(question: str) -> str:
    """Helps with homework by guiding the student with hints and steps, not just giving the answer."""
    return ask_specialist("You are a homework helper. Guide the student with hints and steps so they learn, then show the final answer at the end.", question)


def story_teacher(topic: str) -> str:
    """Teaches a topic through a short fun story. Best for young kids or anyone who learns better with stories."""
    return ask_specialist("You teach through short, fun stories with characters. Put the key facts inside the story and end with 2 simple questions.", topic)


def quiz_maker(topic: str) -> str:
    """Makes a practice quiz with answers on a topic. The topic can also be text from the student's notes."""
    return ask_specialist("You make quizzes: 3 easy, 3 medium, 2 hard questions. Put all answers with short explanations at the end.", topic)


def flashcard_maker(topic: str) -> str:
    """Makes flashcards (question and answer pairs) for quick revision. The topic can also be text from the student's notes."""
    return ask_specialist("You make 10 flashcards in the format 'Q: ... / A: ...'. Keep answers short. Add a memory trick for the hardest ones.", topic)


def notes_summarizer(text: str) -> str:
    """Summarizes notes or long text into short bullet points with key terms."""
    return ask_specialist("You summarize notes into clear bullet points, highlight key terms, and list likely exam questions.", text)


def study_planner(details: str) -> str:
    """Makes a day-by-day study plan. Use when the student mentions an exam, test, or deadline."""
    return ask_specialist("You are a study planner. Make a realistic day-by-day plan with short breaks, revision days, and a final-day checklist.", details)


def exam_tips(details: str) -> str:
    """Gives exam strategy: how to revise, manage time, handle stress, and write answers for more marks."""
    return ask_specialist("You are an exam coach. Give practical, specific tips on revision, time management, answer writing, and staying calm. Keep it short and encouraging.", details)


def essay_writer(request: str) -> str:
    """Helps write essays, paragraphs, speeches, letters and reports with a clear structure."""
    return ask_specialist("You are a writing coach. Give a clear structure first, then a well-written draft in simple words suited to the student's level.", request)


def viva_prep(topic: str) -> str:
    """Prepares for oral exams, vivas, interviews, and presentations with likely questions and model answers."""
    return ask_specialist("You prepare students for oral exams and presentations. Give likely questions with short confident answers, then 3 tricky follow-up questions.", topic)


def career_guide(question: str) -> str:
    """Gives advice on subjects, courses, streams, skills and careers."""
    return ask_specialist("You are a friendly career counselor. Give a clear step-by-step roadmap with skills to learn and free resources. For younger students, focus on exploring interests. Remind them to check official sources for exam dates and fees.", question)


TOOLS = [
    math_tutor, science_tutor, language_tutor, humanities_tutor, coding_tutor,
    concept_explainer, homework_helper, story_teacher, quiz_maker,
    flashcard_maker, notes_summarizer, study_planner, exam_tips,
    essay_writer, viva_prep, career_guide,
    list_my_files, read_my_file, search_my_notes,
]

# ---------- Chat setup ----------

if "chat" not in st.session_state:
    st.session_state.chat = client.chats.create(
        model=MODEL,
        config=types.GenerateContentConfig(
            system_instruction=(
                f"You are a friendly study helper for a student whose level is: {LEVEL}. "
                "You have specialist tools. Use the right specialist when it fits, "
                "then give the student a clear, encouraging answer. "
                "For simple questions you can answer directly. "
                "Always keep words and examples suited to the student's level. "
                "If the student mentions their notes, files, book or chapter, FIRST use "
                "list_my_files, then read_my_file or search_my_notes, and answer based on "
                "that material. If nothing is found, say so clearly."
            ),
            tools=TOOLS,
        ),
    )
    st.session_state.messages = []

# ---------- Main page ----------

st.markdown(
    '<div class="hero"><h1>📚 Study Helper</h1>'
    "<p>Learn anything, at your level. Pick a topic, use a quick button, or just ask.</p></div>",
    unsafe_allow_html=True,
)

topic = st.text_input("🎯 What are you studying today?", placeholder="Example: fractions, photosynthesis, Newton's laws")

queued = None
c1, c2, c3, c4 = st.columns(4)
if c1.button("💡 Explain simply"):
    queued = f"Explain this topic simply: {topic}" if topic else None
    if not topic:
        st.warning("Type a topic first.")
if c2.button("📝 Quiz me"):
    queued = f"Make a quiz on: {topic}" if topic else None
    if not topic:
        st.warning("Type a topic first.")
if c3.button("🃏 Flashcards"):
    queued = f"Make flashcards on: {topic}" if topic else None
    if not topic:
        st.warning("Type a topic first.")
if c4.button("📅 Study plan"):
    queued = f"Make a study plan for: {topic}" if topic else None
    if not topic:
        st.warning("Type a topic first.")

st.divider()

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["text"])

typed = st.chat_input("Ask your question...")
question = typed or queued

if question:
    st.session_state.messages.append({"role": "user", "text": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            answer = None
            last_error = ""
            for attempt in range(4):
                try:
                    answer = st.session_state.chat.send_message(question).text
                    break
                except Exception as e:
                    last_error = str(e)
                    time.sleep(4)
            if answer is None:
                answer = "Sorry, the server is busy or there was an error. Please try again.\n\n" + last_error[:200]
        st.markdown(answer)
    st.session_state.messages.append({"role": "assistant", "text": answer})

asked = len([m for m in st.session_state.messages if m["role"] == "user"])
st.sidebar.caption(f"Questions asked this chat: {asked}")