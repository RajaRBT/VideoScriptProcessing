# Video Script Studio

An interactive **Streamlit** application for uploading video scripts or transcripts, asking grounded questions about the script, and generating interactive quizzes from the uploaded content.

## Features

- **Multi-format script upload**: Supports `.txt`, `.md`, `.srt`, `.vtt`, `.pdf`, and `.docx` files, plus a built-in sample script.
- **Script Q&A chat**: Streaming answers grounded strictly in the uploaded script using Groq LLMs, with starter prompt suggestions.
- **Quiz studio**: Generate customizable multiple-choice, true/false, and short-answer quizzes with instant grading, explanations, script quotes, and Markdown/JSON export.
- **Script preview**: Inspect extracted text, word count, estimated speaking time, and keyword search.

## Local setup

1. Install dependencies (using `uv` or `pip`):
   ```bash
   uv sync
   # or: pip install -r requirements.txt
   ```
2. Set your Groq API key in `.env`:
   ```env
   GROQ_API_KEY=gsk_your_key_here
   ```
3. Run the Streamlit app:
   ```bash
   streamlit run streamlit_app.py
   ```

## Deploying live (Streamlit Community Cloud)

1. Push this repository to GitHub (`.env` is gitignored so your local key stays private).
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create a new app pointing to `streamlit_app.py`.
3. Add `GROQ_API_KEY = "gsk_..."` in the app's **Secrets** settings.

## Running tests

```bash
python -m unittest discover -s tests -v
```
