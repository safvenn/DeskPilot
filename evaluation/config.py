from pathlib import Path
import os

ROOT = Path(__file__).resolve().parent
API_URL = os.getenv("DESKPILOT_API_URL", "http://127.0.0.1:8000")
TIMEOUT = 120
