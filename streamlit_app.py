"""Video Script Studio — Interactive Q&A and Quiz Generator for uploaded scripts."""

from __future__ import annotations

import streamlit as st

from videoscriptprocessing.llm_service import (
    AVAILABLE_MODELS,
    DEFAULT_MODEL,
    QUESTION_TYPE_LABELS,
    QuestionType,
    Quiz,
    create_groq_client,
    generate_quiz,
    grade_short_answer,
    quiz_to_json,
    quiz_to_markdown,
    resolve_api_key,
    stream_script_answer,
)
from videoscriptprocessing.script_parser import (
    SUPPORTED_EXTENSIONS,
    compute_script_stats,
    parse_uploaded_script,
)

st.set_page_config(
    page_title="Video script studio",
    page_icon=":material/movie_edit:",
    layout="wide",
)

SAMPLE_SCRIPT_NAME = "sample_rag_explainer.txt"
SAMPLE_SCRIPT_TEXT = """[00:00 - Intro]
Host: Welcome back! Today we are breaking down Retrieval-Augmented Generation, or RAG, and why it has become the default architecture for building reliable AI assistants.

[00:25 - The Problem with Raw LLMs]
Large language models are trained on snapshots of public data. That creates two major limitations: first, their knowledge goes stale after the training cutoff date. Second, when asked about private company docs or niche details, they may hallucinate confident-sounding but incorrect answers.

[00:55 - How RAG Works]
RAG solves this in three steps:
1. Indexing: You split your documents or video scripts into smaller chunks, convert each chunk into a vector embedding, and store them in a vector database.
2. Retrieval: When a user asks a question, the system embeds the query and fetches the top matching chunks from the vector store.
3. Generation: Those retrieved chunks are injected into the LLM prompt as grounding context, instructing the model to answer strictly from the provided evidence.

[01:45 - Best Practices]
To get great results in production, keep chunk sizes balanced—around 300 to 600 tokens with 10 to 20 percent overlap—so sentences aren't cut off mid-thought. Add metadata filters like date or source filename, and evaluate retrieval precision separately from answer quality.

[02:20 - Outro]
By grounding responses in your own trusted scripts and documents, RAG reduces hallucinations and keeps answers up to date without retraining the underlying model.
"""

QA_SUGGESTIONS: dict[str, str] = {
    ":blue[:material/summarize:] Summarize this script": "Provide a concise summary of the main topics and key takeaways in this script.",
    ":green[:material/checklist:] List action items": "What are the key steps, recommendations, or action items mentioned in this script?",
    ":violet[:material/psychology:] Explain core concepts": "Explain the main technical concepts covered in this script in simple terms.",
}


@st.cache_resource(max_entries=8)
def get_cached_groq_client(api_key: str):
    """Cache the Groq SDK client per API key across reruns."""
    return create_groq_client(api_key)


def init_session_state() -> None:
    """Initialize all session-state keys in one predictable location."""
    defaults: dict[str, object] = {
        "script_name": "",
        "script_text": "",
        "upload_signature": "",
        "messages": [],
        "quiz": None,
        "quiz_version": 0,
        "quiz_results": None,
        "manual_api_key": "",
        "workspace_mode": "Ask questions",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def load_script_into_state(name: str, text: str, signature: str) -> None:
    """Store a newly loaded script and reset per-script chat and quiz state."""
    st.session_state.script_name = name
    st.session_state.script_text = text
    st.session_state.upload_signature = signature
    st.session_state.messages = []
    st.session_state.quiz = None
    st.session_state.quiz_results = None
    st.session_state.quiz_version += 1


init_session_state()

# --- Sidebar: Script upload, stats, and model configuration ---
with st.sidebar:
    st.title("Video script studio")
    st.caption("Upload a video script or transcript to ask grounded questions and generate quizzes.")

    uploaded_file = st.file_uploader(
        "Upload your script",
        type=list(SUPPORTED_EXTENSIONS),
        help="Supported formats: .txt, .md, .srt, .vtt, .pdf, .docx",
        key="script_uploader",
    )

    if uploaded_file is not None:
        raw_bytes = uploaded_file.getvalue()
        signature = f"{uploaded_file.name}:{len(raw_bytes)}:{hash(raw_bytes)}"
        if signature != st.session_state.upload_signature:
            try:
                parsed = parse_uploaded_script(uploaded_file.name, raw_bytes)
                load_script_into_state(uploaded_file.name, parsed, signature)
            except ValueError as err:
                st.error(str(err), title="Could not read script", icon=":material/error:")

    with st.container(horizontal=True):
        if st.button(
            "Load sample script",
            icon=":material/play_circle:",
            width="stretch",
            key="load_sample_btn",
        ):
            load_script_into_state(
                SAMPLE_SCRIPT_NAME,
                SAMPLE_SCRIPT_TEXT.strip(),
                f"sample:{len(SAMPLE_SCRIPT_TEXT)}",
            )
            st.rerun()

        if st.session_state.script_text and st.button(
            "Clear",
            icon=":material/delete:",
            width="content",
            key="clear_script_btn",
        ):
            load_script_into_state("", "", "")
            st.rerun()

    if st.session_state.script_text:
        stats = compute_script_stats(st.session_state.script_text)
        with st.container(border=True):
            st.caption(f"Active script: **{st.session_state.script_name}**")
            col_words, col_time = st.columns(2)
            col_words.metric("Words", f"{stats.words:,}")
            col_time.metric("Est. video", f"{stats.estimated_minutes} min")

    st.subheader("Model settings")
    model_choice = st.selectbox(
        "Groq model",
        options=[*AVAILABLE_MODELS, "Custom model ID"],
        index=0,
        key="model_choice",
    )
    if model_choice == "Custom model ID":
        active_model = st.text_input(
            "Enter Groq model ID",
            value=DEFAULT_MODEL,
            key="custom_model_id",
        ).strip() or DEFAULT_MODEL
    else:
        active_model = model_choice

    detected_key = resolve_api_key(st.session_state.manual_api_key)
    if detected_key:
        st.badge("Groq API connected", icon=":material/check_circle:", color="green")
    else:
        st.badge("API key needed", icon=":material/key:", color="orange")

    with st.expander("API key override", icon=":material/vpn_key:"):
        manual_key = st.text_input(
            "Groq API key",
            type="password",
            value=st.session_state.manual_api_key,
            placeholder="gsk_...",
            help="Optional override if GROQ_API_KEY is not configured in .env or Streamlit secrets.",
            key="manual_api_key_input",
        )
        if manual_key != st.session_state.manual_api_key:
            st.session_state.manual_api_key = manual_key
            st.rerun()

# Resolve active API key once per run.
api_key = resolve_api_key(st.session_state.manual_api_key)

# --- Main workspace ---
st.header("Script Q&A and quiz workspace")

if not st.session_state.script_text:
    with st.container(border=True):
        st.subheader("Get started with a script")
        st.write(
            "Upload a `.txt`, `.md`, `.srt`, `.vtt`, `.pdf`, or `.docx` video script in the "
            "sidebar, or load the built-in sample script to try asking questions and building a quiz."
        )
        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown(":material/upload_file: **1. Upload script**")
            st.caption("Drop transcripts, subtitles, or written video scripts.")
        with c2:
            st.markdown(":material/chat: **2. Ask questions**")
            st.caption("Get fast, script-grounded answers with streaming replies.")
        with c3:
            st.markdown(":material/quiz: **3. Generate quizzes**")
            st.caption("Create interactive multiple-choice, true/false, and short-answer quizzes.")
    st.stop()

mode = st.segmented_control(
    "Workspace mode",
    options=["Ask questions", "Quiz studio", "Script preview"],
    key="workspace_mode",
    label_visibility="collapsed",
)

# --- Mode 1: Script Q&A Chat ---
if mode == "Ask questions":
    with st.container(horizontal=True, vertical_alignment="center"):
        st.caption(f"Chatting with **{st.session_state.script_name}** using `{active_model}`")
        if st.session_state.messages and st.button(
            "Reset chat",
            icon=":material/refresh:",
            key="reset_chat_btn",
        ):
            st.session_state.messages = []
            st.rerun()

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

    prompt = st.chat_input(
        "Ask a question about your uploaded script...",
        submit_mode="disable",
        key="qa_chat_input",
    )

    if not st.session_state.messages:
        suggestions_slot = st.empty()
        selected_chip = suggestions_slot.pills(
            "Suggested prompts",
            options=list(QA_SUGGESTIONS.keys()),
            label_visibility="collapsed",
            key="qa_suggestion_pills",
        )
        if selected_chip:
            prompt = QA_SUGGESTIONS[selected_chip]
        if prompt:
            suggestions_slot.empty()

    if prompt:
        if not api_key:
            st.warning(
                "Add `GROQ_API_KEY` to `.env`, Streamlit secrets, or the sidebar API key override.",
                title="Groq API key required",
                icon=":material/key:",
            )
        else:
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.write(prompt)

            with st.chat_message("assistant"):
                try:
                    client = get_cached_groq_client(api_key)
                    reply = st.write_stream(
                        stream_script_answer(
                            client=client,
                            model=active_model,
                            script_text=st.session_state.script_text,
                            chat_history=st.session_state.messages[:-1],
                            question=prompt,
                        )
                    )
                    st.session_state.messages.append({"role": "assistant", "content": str(reply)})
                except Exception as exc:
                    st.error(
                        f"Could not generate answer: {exc}",
                        title="Groq request failed",
                        icon=":material/error:",
                    )

# --- Mode 2: Quiz Studio ---
elif mode == "Quiz studio":
    with st.form("quiz_generator_form"):
        st.subheader("Create a quiz from your script")
        col_count, col_diff = st.columns([1, 2])
        with col_count:
            num_questions = st.slider(
                "Number of questions",
                min_value=3,
                max_value=15,
                value=5,
                key="quiz_num_questions",
            )
        with col_diff:
            difficulty = st.segmented_control(
                "Difficulty",
                options=["Easy", "Medium", "Hard", "Mixed"],
                default="Mixed",
                key="quiz_difficulty",
            )

        selected_type_labels = st.pills(
            "Question types",
            options=list(QUESTION_TYPE_LABELS.values()),
            selection_mode="multi",
            default=["Multiple choice", "True / False"],
            key="quiz_question_types",
        )
        topic_focus = st.text_input(
            "Topic focus or instructions (optional)",
            placeholder="e.g., Focus on key definitions, metrics, or the conclusion",
            key="quiz_topic_focus",
        )
        submitted = st.form_submit_button(
            "Generate quiz",
            icon=":material/auto_awesome:",
            type="primary",
            width="stretch",
        )

    if submitted:
        if not api_key:
            st.warning(
                "Add `GROQ_API_KEY` to `.env`, Streamlit secrets, or the sidebar API key override.",
                title="Groq API key required",
                icon=":material/key:",
            )
        else:
            label_to_type: dict[str, QuestionType] = {
                v: k for k, v in QUESTION_TYPE_LABELS.items()
            }
            chosen_types: list[QuestionType] = [
                label_to_type[label]
                for label in (selected_type_labels or [])
                if label in label_to_type
            ] or ["multiple_choice"]

            with st.spinner("Generating quiz from script..."):
                try:
                    client = get_cached_groq_client(api_key)
                    quiz = generate_quiz(
                        client=client,
                        model=active_model,
                        script_text=st.session_state.script_text,
                        num_questions=num_questions,
                        difficulty=difficulty or "Mixed",
                        question_types=chosen_types,
                        topic_focus=topic_focus,
                    )
                    st.session_state.quiz = quiz
                    st.session_state.quiz_results = None
                    st.session_state.quiz_version += 1
                except Exception as exc:
                    st.error(
                        f"Could not generate quiz: {exc}",
                        title="Quiz generation failed",
                        icon=":material/error:",
                    )

    quiz: Quiz | None = st.session_state.quiz
    if quiz is not None:
        with st.container(horizontal=True, vertical_alignment="center"):
            st.subheader(quiz.title)
            st.download_button(
                "Download quiz (.md)",
                data=quiz_to_markdown(quiz, include_answers=False),
                file_name="script_quiz.md",
                mime="text/markdown",
                icon=":material/download:",
                key="dl_quiz_md",
            )
            st.download_button(
                "Download answer key (.md)",
                data=quiz_to_markdown(quiz, include_answers=True),
                file_name="script_quiz_answer_key.md",
                mime="text/markdown",
                icon=":material/fact_check:",
                key="dl_quiz_key_md",
            )
            st.download_button(
                "Export JSON",
                data=quiz_to_json(quiz),
                file_name="script_quiz.json",
                mime="application/json",
                icon=":material/code:",
                key="dl_quiz_json",
            )

        results: dict[int, tuple[bool, str]] | None = st.session_state.quiz_results
        if results is not None:
            correct_count = sum(1 for ok, _ in results.values() if ok)
            total_count = len(quiz.questions)
            pct = round((correct_count / total_count) * 100) if total_count else 0
            m1, m2, m3 = st.columns(3)
            m1.metric("Score", f"{correct_count} / {total_count}", border=True, height="stretch")
            m2.metric("Accuracy", f"{pct}%", border=True, height="stretch")
            m3.metric(
                "Status",
                "Passed" if pct >= 70 else "Review needed",
                border=True,
                height="stretch",
            )

        version = st.session_state.quiz_version
        for q in quiz.questions:
            with st.container(border=True):
                type_label = QUESTION_TYPE_LABELS.get(q.question_type, q.question_type)
                st.markdown(f"**Q{q.id}. {q.question}**  :blue-badge[{type_label}]")

                widget_key = f"quiz_ans_{version}_{q.id}"
                if q.question_type in {"multiple_choice", "true_false"} and q.options:
                    st.radio(
                        f"Answer for question {q.id}",
                        options=q.options,
                        index=None,
                        key=widget_key,
                        label_visibility="collapsed",
                    )
                else:
                    st.text_input(
                        f"Answer for question {q.id}",
                        placeholder="Type your short answer...",
                        key=widget_key,
                        label_visibility="collapsed",
                    )

                if results is not None and q.id in results:
                    is_ok, feedback = results[q.id]
                    if is_ok:
                        st.success(feedback, icon=":material/check_circle:")
                    else:
                        st.error(feedback, icon=":material/cancel:")
                    if q.explanation:
                        st.caption(f"Explanation: {q.explanation}")
                    if q.source_quote:
                        st.caption(f'Script reference: "{q.source_quote}"')

        with st.container(horizontal=True):
            if st.button(
                "Check answers",
                icon=":material/task_alt:",
                type="primary",
                key="grade_quiz_btn",
            ):
                graded: dict[int, tuple[bool, str]] = {}
                client = get_cached_groq_client(api_key) if api_key else None
                for q in quiz.questions:
                    user_val = st.session_state.get(f"quiz_ans_{version}_{q.id}")
                    user_str = str(user_val).strip() if user_val is not None else ""

                    if q.question_type in {"multiple_choice", "true_false"}:
                        if not user_str:
                            graded[q.id] = (
                                False,
                                f"Not answered. Correct answer: {q.correct_answer}",
                            )
                        elif user_str.lower() == q.correct_answer.strip().lower():
                            graded[q.id] = (True, f"Correct: {q.correct_answer}")
                        else:
                            graded[q.id] = (
                                False,
                                f"You selected '{user_str}'. Correct answer: {q.correct_answer}",
                            )
                    else:
                        if client is not None:
                            ok, fb = grade_short_answer(
                                client=client,
                                model=active_model,
                                question=q.question,
                                expected_answer=q.correct_answer,
                                user_answer=user_str,
                                script_text=st.session_state.script_text,
                            )
                            graded[q.id] = (ok, f"{fb} (Expected: {q.correct_answer})")
                        else:
                            is_match = bool(
                                user_str
                                and (
                                    user_str.lower() in q.correct_answer.lower()
                                    or q.correct_answer.lower() in user_str.lower()
                                )
                            )
                            graded[q.id] = (is_match, f"Expected answer: {q.correct_answer}")

                st.session_state.quiz_results = graded
                st.rerun()

            if results is not None and st.button(
                "Retake quiz",
                icon=":material/replay:",
                key="retake_quiz_btn",
            ):
                st.session_state.quiz_results = None
                st.session_state.quiz_version += 1
                st.rerun()

# --- Mode 3: Script Preview ---
else:
    stats = compute_script_stats(st.session_state.script_text)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Words", f"{stats.words:,}", border=True, height="stretch")
    c2.metric("Characters", f"{stats.characters:,}", border=True, height="stretch")
    c3.metric("Lines", f"{stats.lines:,}", border=True, height="stretch")
    c4.metric("Est. speaking time", f"{stats.estimated_minutes} min", border=True, height="stretch")

    search_term = st.text_input(
        "Filter script lines",
        placeholder="Search keyword in script...",
        key="script_search_input",
    )
    script_body = st.session_state.script_text
    if search_term.strip():
        needle = search_term.strip().lower()
        matching_lines = [line for line in script_body.splitlines() if needle in line.lower()]
        st.caption(f"Showing {len(matching_lines)} matching line(s)")
        with st.container(height=420, border=True):
            st.text("\n".join(matching_lines) if matching_lines else "No matching lines found.")
    else:
        with st.container(height=420, border=True):
            st.text(script_body)
