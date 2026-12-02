"""Video Script Studio — Step 1: Upload & extract script with live todo progress."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from videoscriptprocessing.script_parser import (
    SUPPORTED_EXTENSIONS,
    compute_script_stats,
    parse_uploaded_script,
)
from videoscriptprocessing.todo_parser import load_todo_summary

st.set_page_config(
    page_title="Video script studio",
    page_icon=":material/upload_file:",
    layout="wide",
)

TODO_PATH = Path(__file__).resolve().parent / "todo.txt"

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


def init_session_state() -> None:
    """Initialize session-state keys for script upload and extraction."""
    defaults: dict[str, object] = {
        "script_name": "",
        "script_text": "",
        "upload_signature": "",
        "active_view": "Extract script",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def load_script_into_state(name: str, text: str, signature: str) -> None:
    """Store extracted script text and metadata in session state."""
    st.session_state.script_name = name
    st.session_state.script_text = text
    st.session_state.upload_signature = signature


init_session_state()
todo_summary = load_todo_summary(TODO_PATH)

# --- Sidebar: Script upload & progress indicator ---
with st.sidebar:
    st.title("Video script studio")
    st.caption("Step 1: Upload a video script and extract clean text.")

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
                parsed_text = parse_uploaded_script(uploaded_file.name, raw_bytes)
                load_script_into_state(uploaded_file.name, parsed_text, signature)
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

    if todo_summary.total_count > 0:
        ratio = todo_summary.done_count / todo_summary.total_count
        with st.container(border=True):
            st.caption("Development progress")
            st.progress(
                ratio,
                text=f"{todo_summary.done_count} of {todo_summary.total_count} tasks done",
            )

# --- Main workspace ---
st.header("Upload and extract script")

active_view = st.segmented_control(
    "View",
    options=["Extract script", "Todo progress"],
    key="active_view",
    label_visibility="collapsed",
)

if active_view == "Todo progress":
    if todo_summary.total_count == 0:
        st.info("No tasks found in `todo.txt`.", icon=":material/info:")
    else:
        ratio = todo_summary.done_count / todo_summary.total_count
        pending_count = todo_summary.total_count - todo_summary.done_count
        m1, m2, m3 = st.columns(3)
        m1.metric("Completed", todo_summary.done_count, border=True, height="stretch")
        m2.metric("Pending", pending_count, border=True, height="stretch")
        m3.metric("Completion", f"{round(ratio * 100)}%", border=True, height="stretch")

        st.progress(ratio, text=f"Overall progress: {todo_summary.done_count}/{todo_summary.total_count}")

        phases: dict[str, list[tuple[str, bool]]] = {}
        for item in todo_summary.items:
            phases.setdefault(item.phase, []).append((item.text, item.done))

        for phase_name, phase_items in phases.items():
            with st.container(border=True):
                phase_done = sum(1 for _, is_done in phase_items if is_done)
                st.subheader(f"{phase_name} ({phase_done}/{len(phase_items)})")
                for text, is_done in phase_items:
                    if is_done:
                        st.markdown(f"- :green-badge[DONE] {text}")
                    else:
                        st.markdown(f"- :gray-badge[PENDING] {text}")
    st.stop()

if not st.session_state.script_text:
    with st.container(border=True):
        st.subheader("No script uploaded yet")
        st.write(
            "Upload a `.txt`, `.md`, `.srt`, `.vtt`, `.pdf`, or `.docx` file from the sidebar "
            "to extract clean script text, or click **Load sample script** to test extraction."
        )
    st.stop()

stats = compute_script_stats(st.session_state.script_text)

with st.container(horizontal=True, vertical_alignment="center"):
    st.subheader(f"Extracted script: {st.session_state.script_name}")
    st.download_button(
        "Download extracted text (.txt)",
        data=st.session_state.script_text,
        file_name=f"{st.session_state.script_name.rsplit('.', 1)[0]}_extracted.txt",
        mime="text/plain",
        icon=":material/download:",
        key="download_extracted_btn",
    )

c1, c2, c3, c4 = st.columns(4)
c1.metric("Words", f"{stats.words:,}", border=True, height="stretch")
c2.metric("Characters", f"{stats.characters:,}", border=True, height="stretch")
c3.metric("Lines", f"{stats.lines:,}", border=True, height="stretch")
c4.metric("Est. speaking time", f"{stats.estimated_minutes} min", border=True, height="stretch")

search_term = st.text_input(
    "Filter script lines",
    placeholder="Search keyword in extracted script...",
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
