"""Root FastAPI entrypoint for Vercel zero-config FastAPI deployment and local uvicorn."""
from backend.server import app

__all__ = ["app"]
