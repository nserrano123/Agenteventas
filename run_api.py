#!/usr/bin/env python3
"""
Script to run the FastAPI admin panel API server.

Usage:
    python run_api.py
    or
    uv run python run_api.py
"""

import logging
import sys

import uvicorn

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

logger = logging.getLogger(__name__)

if __name__ == "__main__":
    logger.info("Starting Sales Voice Agent Admin API server...")

    # Run the FastAPI application
    uvicorn.run(
        "src.api:app",
        host="0.0.0.0",
        port=8000,
        reload=True,  # Enable auto-reload for development
        log_level="info",
    )
