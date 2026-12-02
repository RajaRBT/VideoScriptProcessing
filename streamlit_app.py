"""Video Script Studio — Step 1: Upload and extract video script text."""

from __future__ import annotations

import streamlit as st

from videoscriptprocessing.script_parser import (
    SUPPORTED_EXTENSIONS,
    compute_script_stats,
    parse_uploaded_script,
)

st.set_page_config(
    page_title="Video script studio",
    page_icon=":material/upload_file:",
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


def init_session_state() -> None:
    """Initialize session-state keys for script upload and extraction."""
    defaults: dict[str, object] = {
        "script_name": "",
        "script_text": "",
        "upload_signature": "",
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

# --- Sidebar: Script upload ---
with st.sidebar:
    st.title("Video script studio")
    st.caption("Step 1: Upload a video script or transcript to extract and inspect its text.")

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

# --- Main workspace: Extracted script view ---
st.header("Upload and extract script")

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
