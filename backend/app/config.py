"""Settings from environment (.env supported) and YAML policy files in config/."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = REPO_ROOT / "config"
DATA_DIR = REPO_ROOT / "data"


def _load_dotenv() -> None:
    env = REPO_ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


_load_dotenv()


DEFAULT_SECRET = "change-me-demo-only"
DEFAULT_PASSWORD = "demo1234"


class Settings:
    def __init__(self) -> None:
        self.database_url = os.environ.get("DATABASE_URL", f"sqlite:///{REPO_ROOT / 'roadresq.db'}")
        self.demo_mode = os.environ.get("DEMO_MODE", "true").lower() == "true"
        self.secret_key = os.environ.get("SECRET_KEY", DEFAULT_SECRET)
        self.demo_password = os.environ.get("DEMO_PASSWORD", DEFAULT_PASSWORD)
        self.token_ttl_s = int(os.environ.get("TOKEN_TTL_S", "43200"))
        self.routing_provider = os.environ.get("ROUTING_PROVIDER", "auto")
        self.sos_rate_limit_per_min = int(os.environ.get("SOS_RATE_LIMIT_PER_MIN", "5"))
        self.cors_origins = os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",")
        self.start_workers = os.environ.get("START_WORKERS", "true").lower() == "true"
        self.graph_path = Path(os.environ.get("GRAPH_PATH", DATA_DIR / "graph" / "bbsr_ctc.json.gz"))


settings = Settings()


@lru_cache
def policy(name: str) -> dict[str, Any]:
    """Load config/<name>.yaml. Reference defaults, not official policy."""
    with open(CONFIG_DIR / f"{name}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)
