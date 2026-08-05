# Troubleshooting Guide

*Wasatch Outdoor Supply Co. — invoice processing workflow*

The problems that come up most often when setting up or running the system, and how to fix each one. If a command fails, the first thing to check is almost always whether the virtual environment is active — the prompt shows `(.venv)` when it is.

## Common problems

| Symptom | Likely cause | Fix |
|---|---|---|
| `command not found: uvicorn` or `No module named 'fastapi'` | The virtual environment is not active. | Run `source .venv/bin/activate` (the prompt should then show `(.venv)`), then try again. |
| Sign-in fails with a correct-looking password | The database has not been seeded, or the password is wrong. | Confirm the seed has run (`python -m scripts.seed`); the shared password is `wasatch-dev`. |
| The invoice list is empty | The database is seeded but no invoices have been processed. | Upload one through the interface, or place sample PDFs in `data/inbox` and run `python -m scripts.process_inbox` then `python -m scripts.evaluate`. |
| Upload fails: "Could not read the invoice" | The PDF is scanned (an image) and OCR tools are not installed, or the file is not a valid PDF. | Install Tesseract and Poppler for scanned PDFs (`brew install tesseract poppler`), or use a digital PDF. |
| Gemini error: "model … is no longer available" | The chosen model was retired for new keys. | Set `LLM_MODEL` in `.env` to a current model, for example `gemini-flash-lite-latest`. |
| Gemini errors about a missing key or provider | `LLM_PROVIDER` is not set to `gemini`, the key is missing, or `google-genai` is not installed. | Set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` in `.env`, and run `pip install -r requirements.txt`. |
| The app will not start: "Address already in use" | A server is already running on the port. | Stop the other server (Ctrl+C in its terminal), or run on another port with `--port 8001`. |
| Startup fails with "Unexpected end of template" | A template edit dropped a closing tag. | Check the named template file for a missing `{% endblock %}` or `{% endif %}`. |
| The PDF panel is blank on the review screen | The browser could not display the PDF inline, or the stored file was not found. | Use the "Open in a new tab" link; if the file is genuinely missing, re-upload the invoice. |
| Template changes do not appear | The browser cached the page. | Hard-refresh (Cmd or Ctrl + Shift + R). The server reloads code automatically with `--reload`. |
| An upload is caught as a "duplicate" | The same vendor and invoice number already exist. | This is correct — the system refuses to pay an invoice twice. Upload a different invoice to see a fresh one flow through. |
| Database errors after a schema change | The database predates a change to the models. | Rebuild it with `python -m scripts.seed --reset`. |
| An import fails with an IndentationError or SyntaxError | A pasted edit landed at the wrong indentation. | Run `python -c "import app.web.main"` to see the exact file and line, and fix that line. |

## When in doubt

Two commands resolve most trouble. `python -c "import app.web.main"` reports the exact file and line of any code problem, with no server noise. `python -m scripts.seed --reset` returns the database to a known-good state. Between them, most setup issues clear quickly.
