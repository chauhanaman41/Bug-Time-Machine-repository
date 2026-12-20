"""Two-phase worker state reset covering SQLite, mocks, caches, RNG, and scratch (Doc 15 §9)."""

from __future__ import annotations

import random
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from demo.dependencies import SyntheticInventoryClient
from demo.fixtures import create_synthetic_profile_db


@dataclass
class WorkerState:
    scratch_dir: Path
    generation: int = 0
    current_db: Path | None = None
    inventory: SyntheticInventoryClient | None = None
    quote_cache: dict[str, int] | None = None
    rng: random.Random | None = None


def reset_worker_state(
    state: WorkerState,
    *,
    fixture_profile_id: str = "state_good",
    dependency_profile_id: str = "dep_ok",
    seed: int = 0,
) -> dict[str, Any]:
    """Phase A teardown + Phase B clean setup inside a fresh scratch namespace."""
    # Phase A: clear previous DB (including -wal / -shm), mocks, caches, and scratch.
    if state.inventory is not None:
        state.inventory.reset()
    if state.quote_cache is not None:
        state.quote_cache.clear()
    if state.current_db is not None:
        for suffix in ("", "-wal", "-shm"):
            p = Path(f"{state.current_db}{suffix}")
            if p.exists():
                p.unlink()
    prev_gen_dir = state.scratch_dir / f"gen_{state.generation}"
    if prev_gen_dir.exists():
        shutil.rmtree(prev_gen_dir, ignore_errors=False)

    # Phase B: build clean generation namespace.
    state.generation += 1
    gen_dir = state.scratch_dir / f"gen_{state.generation}"
    gen_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    db_path = gen_dir / "orders.sqlite3"
    create_synthetic_profile_db(db_path, profile_id=fixture_profile_id)
    state.current_db = db_path

    outcomes_map: dict[str, tuple[str, ...]] = {
        "dep_ok": ("ok",),
        "dep_timeout": ("timeout",),
        "dep_unavailable": ("unavailable",),
        "dep_rejected": ("rejected",),
    }
    if dependency_profile_id not in outcomes_map:
        return {"reset_status": "unsafe", "reason": "unknown_dependency_profile"}
    state.inventory = SyntheticInventoryClient(outcomes=outcomes_map[dependency_profile_id])
    state.rng = random.Random(seed)
    return {
        "reset_status": "clean",
        "generation": state.generation,
        "db_path": db_path,
        "inventory": state.inventory,
    }
