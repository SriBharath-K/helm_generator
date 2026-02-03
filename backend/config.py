from pathlib import Path

# Resolve paths deterministically from this file (backend/)
BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent

# Candidate locations to look for the static helm chart (ordered)
_CANDIDATES = [
    PROJECT_ROOT / "helm_templates" / "api-app",
    PROJECT_ROOT / "helm",
    PROJECT_ROOT / "backend" / "helm",
]

STATIC_CHART_PATH = None
for _p in _CANDIDATES:
    if _p.exists():
        STATIC_CHART_PATH = _p
        break

if STATIC_CHART_PATH is None:
    checked = ", ".join(str(p) for p in _CANDIDATES)
    raise RuntimeError(
        f"Static Helm chart directory not found. Checked: {checked}"
    )

