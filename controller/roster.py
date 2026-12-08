"""Frozen developer roles, shared work order and launch defaults."""
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
PROJECTS = ROOT / "penguin" / "projects.json"
SYSTEM_PROMPT = ROOT / "prompts" / "system.md"
PROMPT = SYSTEM_PROMPT.read_text(encoding="utf-8")
DEVELOPMENT = json.loads(PROJECTS.read_text(encoding="utf-8"))["development"]
LANES = {lane["id"]: lane for lane in DEVELOPMENT["agents"] if "path" in lane}
CAPABILITY_PATHS = {role: (lane["path"], f"bot/lanes/{role}/") for role, lane in LANES.items()}
FAST_LANES = ("formatting", "knowledge", "answer_routing")
HEAVY_LANES = ("dialogue_state", "followup", "reasoning")
MAX_TASK_REQUESTS = 8
DEFAULT_PARALLEL = 1
DEFAULT_REQUESTS = 112
