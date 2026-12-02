# Video Script Studio

A Streamlit application built step by step (tracked in [todo.txt](todo.txt)).

## Current milestone: Step 1 — Script upload & extraction
- Upload video scripts or transcripts in `.txt`, `.md`, `.srt`, `.vtt`, `.pdf`, or `.docx` format.
- Automatically clean subtitle timestamps/markup and extract readable script text.
- View word, character, line, and estimated speaking-time metrics, filter lines by keyword, and download extracted text.

## Local setup

1. Install dependencies:
   ```powershell
   uv sync
   # or: pip install -r requirements.txt
   ```
2. Run the Streamlit app:
   ```powershell
   streamlit run streamlit_app.py
   ```

## Running tests

```powershell
python -m unittest discover -s tests -v
```
