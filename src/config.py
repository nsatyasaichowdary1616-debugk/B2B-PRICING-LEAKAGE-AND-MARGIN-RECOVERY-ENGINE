"""Run from the repository root. Use B2B_RAW_DIR for isolated test runs."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.getenv("B2B_DATA_DIR", ROOT / "data"))
RAW = Path(os.getenv("B2B_RAW_DIR", DATA / "raw"))
DB = Path(os.getenv("B2B_DB_PATH", DATA / "pricing.db"))
SEED = int(os.getenv("B2B_SEED", "42"))
ROWS = int(os.getenv("B2B_ROWS", "60000"))
