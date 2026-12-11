import os
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BACKEND_DIR.parent
WORKSPACE_DIR = PROJECT_DIR.parent
DATASETS_DIR = Path(os.getenv("DATASETS_DIR", str(WORKSPACE_DIR / "DATASETS")))
FRONTEND_DIST_DIR = Path(os.getenv("FRONTEND_DIST_DIR", str(PROJECT_DIR / "frontend" / "dist")))

