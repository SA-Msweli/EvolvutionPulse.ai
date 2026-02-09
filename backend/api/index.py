"""
Vercel Serverless Function Entry Point

This file serves as the entry point for Vercel's serverless environment.
It wraps the FastAPI application to work with Vercel's ASGI handler.
"""

import sys
from pathlib import Path

# Add the backend directory to the path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.main import app

# Export the app for Vercel
__all__ = ["app"]
