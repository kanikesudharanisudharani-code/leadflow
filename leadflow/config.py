import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def load_env():
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

load_env()

def get(name, default=""):
    return os.environ.get(name) or default

MAX_AUTO_MESSAGES = 3
MAX_CLARIFY_QUESTIONS = 2
CONFIDENCE_FLOOR = 0.6
MEETING_SLOTS = ["Tuesday 11:00 IST", "Wednesday 16:00 IST"]  # approved slots, edit as needed
