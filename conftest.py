import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Also import backend.app immediately so sys.modules['app'] is locked to backend/app
try:
    import app  # noqa: F401
except Exception as e:
    pass

