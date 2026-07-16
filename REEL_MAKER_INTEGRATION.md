# ReelMaker integration

This workspace incorporates `lapaasindia/Reel-maker` at upstream commit
`599fec36e9280afb711f4a19601793a7853e5a79`.

The upstream FastAPI service lives in `backend/`, and its Next.js dashboard lives
in `frontend/`. Existing local improvements were preserved, including editing
style presets, configurable creative settings, safer media handling, and browser
smoke tests. The upstream configuration file was not copied because it contained
a credential; API keys must be supplied through environment variables or the
local Settings screen.

## Local development

Run the FastAPI backend:

```bash
cd backend
../venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8100
```

Run the Next.js dashboard:

```bash
cd frontend
NEXT_PUBLIC_REELMAKER_API_URL=http://127.0.0.1:8100 npm run dev -- --port 3100
```

The existing Flask workflow remains available separately on port 7860. The
alternate ports above allow both applications to run at the same time.

## End-to-end verification

With both ReelMaker services running:

```bash
REELMAKER_FRONTEND_URL=http://127.0.0.1:3100 \
REELMAKER_API_URL=http://127.0.0.1:8100/api/v1 \
backend/.venv/bin/python tests/browser_smoke.py
```
