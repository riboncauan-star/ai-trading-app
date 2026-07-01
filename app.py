"""Compatibility entrypoint for ASGI servers.

Run with:
    uvicorn app:app --reload
"""

from backend.app.main import app
