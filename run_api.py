"""Root convenience launcher for the Marketing Pulse FastAPI server."""

from pathlib import Path
import sys
import uvicorn

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


if __name__ == "__main__":
    uvicorn.run("marketing_pulse.api.main:app", host="127.0.0.1", port=8000, reload=False)
