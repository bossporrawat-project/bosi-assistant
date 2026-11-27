"""Vercel Python Serverless entrypoint exporting the FastAPI app."""
from backend.server import app

__all__ = ["app"]
