"""Settings. Defaults are the configuration measured on 2026-11-30 (runs/rebuild-bench-20261130)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parent.parent
PACKAGE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class ModelSettings:
    name: str = "qwen3.8:27b"
    url: str = "http://127.0.0.1:11434"
    # 12288 since 2026-12-13 (owner; journal 146, 150): with the Hungarian notes the fixed instructions take about
    # 4,400 tokens, so posts over about 8,500 characters no longer fit 8192. Same memory, same answers on normal posts.
    num_ctx: int = 12288
    # Above what the capped quote and reason can need, so an answer is never cut off mid-way, while a
    # broken one is still bounded.
    num_predict: int = 900
    temperature: float = 0.0
    # Required. On this model's engine temperature=0 alone gave different answers on repeat calls.
    top_k: int = 1
    top_p: float = 1.0
    seed: int = 20261130
    keep_alive: str = "30m"
    timeout_s: int = 300

    def __post_init__(self) -> None:
        host = urlsplit(self.url).hostname
        if host not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError(f"Model server must be on this machine; refusing '{self.url}'")

    def options(self) -> dict:
        return {"temperature": self.temperature, "top_k": self.top_k, "top_p": self.top_p,
                "seed": self.seed, "num_ctx": self.num_ctx, "num_predict": self.num_predict}


@dataclass(frozen=True)
class Settings:
    data_dir: Path = REPO / "runs" / "checker"
    box_dir: Path = Path("/Users/Shared/Projects/spot_box/check")
    model: ModelSettings = field(default_factory=ModelSettings)
    # A longer post could silently lose its end inside num_ctx, so it is reported, never truncated.
    max_post_chars: int = 14000
    max_attempts: int = 3
    # This many rows failing in a row means the system is broken, not the rows.
    breaker_failures: int = 5
    # This many batches in a row held, stopped early or blocked pauses the worker: something is wrong.
    breaker_bad_batches: int = 2
    # The same for unexpected program errors in a row, so it cannot loop on one forever.
    breaker_errors: int = 5
    # Memory guard: pause when free memory is under min_free_pct, or swap grew by max_swap_growth_gb.
    # The swap limit sits well above the model server's normal overshoot: after every load its cache of past
    # requests fills memory once (up to about 8.5 GB of swap growth seen), then clears itself and settles.
    # At 6 GB the guard reloaded the model at that peak, which started the next overshoot (47 times on the
    # night of 2026-12-02). Free memory under min_free_pct still pauses at once.
    min_free_pct: int = 8
    resume_free_pct: int = 40
    max_swap_growth_gb: float = 16.0
    # False: a batch that fails a check is written to box/held, not box/out.
    deliver_when_checks_fail: bool = False
    # Which exact model is behind each AI role and version (The Judge v1 ...). Client files name only the roles.
    model_register: Path = REPO / "docs" / "model_versions.json"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "checker.sqlite3"
