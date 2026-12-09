"""Root convenience launcher for the Marketing Pulse FastAPI server."""

from pathlib import Path
import sys
import uvicorn

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


if __name__ == "__main__":
    from marketing_pulse.config import load_server_config

    server_config = load_server_config()
    uvicorn.run(
        "marketing_pulse.api.main:app",
        host=server_config.host,
        port=server_config.port,
        reload=False,
    )
