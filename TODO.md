# Video Script Studio — Development TODO List

Track progress step by step (`[x]` = Completed, `[ ]` = Pending).

## Phase 1: Project Setup & Repository Foundation
- [x] Initialize `.gitignore` (ignore `.venv`, `.env`, `.streamlit/secrets.toml`)
- [x] Add dependencies to `requirements.txt` and `pyproject.toml` (`streamlit`, `groq`, `python-dotenv`, `pypdf`, `python-docx`)
- [x] Install dependencies into `.venv`
- [x] Configure Streamlit theme in `.streamlit/config.toml`
- [ ] Add GitHub remote (`git remote add origin <repo-url>`) and push first milestone

## Phase 2: Step 1 — Script Upload & Text Extraction Only
- [x] Implement `src/videoscriptprocessing/script_parser.py` for `.txt`, `.md`, `.srt`, `.vtt`, `.pdf`, and `.docx`
- [x] Add unit tests for script extraction (`tests/test_script_parser.py` — 6/6 passing)
- [ ] Scope `streamlit_app.py` to **Upload & Extract Script only** (file uploader, sample script, extracted text preview, word/line/time stats, keyword filter)
- [ ] Test Step 1 live in Streamlit (`streamlit run streamlit_app.py`)
- [ ] Commit and push Step 1 to git repo

## Phase 3: Step 2 — Answer User Queries from Uploaded Script
- [ ] Enable Groq-powered Q&A chat in `streamlit_app.py` grounded strictly in the extracted script
- [ ] Add starter prompt suggestions and streaming responses
- [ ] Test Q&A live and verify unit tests
- [ ] Commit and push Step 2 to git repo

## Phase 4: Step 3 — Quiz Generation from Uploaded Script
- [ ] Enable Quiz Studio in `streamlit_app.py` (configurable question count, difficulty, multiple-choice / true-false / short-answer)
- [ ] Enable interactive quiz player, instant grading, explanations, and Markdown/JSON download
- [ ] Test Quiz Studio live and verify UI + unit tests
- [ ] Commit and push Step 3 to git repo

## Phase 5: Live Deployment
- [ ] Deploy `streamlit_app.py` on Streamlit Community Cloud from the GitHub repo
- [ ] Configure `GROQ_API_KEY` in Streamlit Cloud Secrets and verify the live URL
