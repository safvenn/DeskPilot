from pathlib import Path
import os

ROOT = Path(__file__).resolve().parent
API_URL = os.getenv("DESKPILOT_API_URL", "http://127.0.0.1:8000")
TIMEOUT = 120


def evaluation_delay():
    value = float(os.getenv("EVAL_DELAY_SECONDS", "60"))
    if not 0 <= value <= 3600:
        raise ValueError("EVAL_DELAY_SECONDS must be between 0 and 3600")
    return value
