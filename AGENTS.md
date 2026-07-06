# AGENTS.md

## Cursor Cloud specific instructions

This repo is a single **Streamlit** app (`app.py`) — "Premium Trading AI". A user uploads a
trading chart screenshot, the app sends it to OpenAI GPT-4o (vision) and renders a trading
analysis report. Python 3.12, pip. There are no tests, no linter config, and no build step.

### Environment
- Python dependencies are installed into a virtualenv at `.venv` (created by the startup update
  script). Always invoke tools through it, e.g. `.venv/bin/streamlit`, `.venv/bin/python`.
- `.venv` is untracked, so `git pull` does not remove it and it persists across sessions.
- `Pillow` is imported by `app.py` but was originally missing from `requirements.txt`; it is now
  listed there (and the update script also installs it explicitly as a safety net).

### Run the app (dev)
- `.venv/bin/streamlit run app.py --server.headless true --server.port 8501`
- Serves on `http://localhost:8501`.

### Non-obvious runtime caveat
- The OpenAI API key is **not** read from an env var / `.env`. It is typed at runtime into the
  password field in the app's left sidebar. Running the full AI analysis therefore requires a
  valid OpenAI key entered in the UI; without it, uploading an image still renders it and the
  "start analysis" button appears, but clicking analyze surfaces a validation error asking for
  the key.
