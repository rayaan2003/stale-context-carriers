"""Spend ledger with hard budget stops.

Every API call is appended to ``results/cost_calls.csv`` (the source of truth).
Every finished run is appended to ``results/cost.csv`` with a running total.
Nothing here calls the API; it only prices the ``usage`` block of a response.
"""

from __future__ import annotations

import csv
import fcntl
import os
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

WORKING_CAP = 80.00
HARD_CAP = 100.00

MTOK = 1_000_000


@dataclass(frozen=True)
class Price:
    """Dollars per million tokens."""

    input: float
    output: float
    cache_write: float
    cache_read: float
    # Requests whose total input exceeds this many tokens are billed at
    # ``long_multiplier`` times every rate. None means no such tier.
    long_threshold: int | None = None
    long_multiplier: float = 1.0


# Read from https://platform.claude.com/docs/en/about-claude/pricing on 2026-12-16.
PRICES: dict[str, Price] = {
    "claude-haiku-5-5": Price(0.10, 0.50, 0.125, 0.01, long_threshold=100_000, long_multiplier=5.0),
    "claude-sonnet-5-5": Price(2.00, 10.00, 2.50, 0.10),
    "claude-opus-5-5": Price(4.00, 20.00, 5.00, 0.20),
}

CALL_FIELDS = [
    "timestamp", "run_id", "phase", "model",
    "input_tokens", "cache_write_tokens", "cache_read_tokens", "output_tokens", "cost_usd",
]
RUN_FIELDS = [
    "timestamp", "run_id", "phase", "model", "calls",
    "input_tokens", "cache_write_tokens", "cache_read_tokens", "output_tokens",
    "cost_usd", "running_total_usd",
]


class BudgetExceeded(RuntimeError):
    pass


def _get(usage, name: str) -> int:
    value = usage.get(name) if isinstance(usage, dict) else getattr(usage, name, None)
    return int(value or 0)


def usage_tokens(usage) -> dict[str, int]:
    """Normalise an API ``usage`` object or dict to our four counters."""
    return {
        "input_tokens": _get(usage, "input_tokens"),
        "cache_write_tokens": _get(usage, "cache_creation_input_tokens"),
        "cache_read_tokens": _get(usage, "cache_read_input_tokens"),
        "output_tokens": _get(usage, "output_tokens"),
    }


def cost_of(model: str, tokens: dict[str, int]) -> float:
    """Price one API call. Unknown models raise, so nothing runs unpriced."""
    if model not in PRICES:
        raise KeyError(f"no price for model {model!r}; add it to PRICES before running it")
    p = PRICES[model]
    total_input = tokens["input_tokens"] + tokens["cache_write_tokens"] + tokens["cache_read_tokens"]
    mult = p.long_multiplier if p.long_threshold is not None and total_input > p.long_threshold else 1.0
    dollars = (
        tokens["input_tokens"] * p.input
        + tokens["cache_write_tokens"] * p.cache_write
        + tokens["cache_read_tokens"] * p.cache_read
        + tokens["output_tokens"] * p.output
    ) / MTOK
    return dollars * mult


def worst_case_call(model: str, max_input_tokens: int, max_output_tokens: int) -> float:
    """Upper bound for one call: every input token as an uncached cache write."""
    return cost_of(model, {
        "input_tokens": 0,
        "cache_write_tokens": max_input_tokens,
        "cache_read_tokens": 0,
        "output_tokens": max_output_tokens,
    })


class Ledger:
    """File-backed ledger shared by every run, safe across processes."""

    def __init__(self, results_dir: str | os.PathLike, *, allow_reserve: bool = False,
                 cap: float | None = None):
        self.dir = Path(results_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.calls_path = self.dir / "cost_calls.csv"
        self.runs_path = self.dir / "cost.csv"
        self._lock_path = self.dir / ".cost.lock"
        # The reserve is released only by an explicit flag. HARD_CAP is never raised.
        self.cap = HARD_CAP if allow_reserve else WORKING_CAP
        # A phase may set a lower cap (the pilot stops at $10). It can never raise the cap.
        if cap is not None:
            self.cap = min(self.cap, cap)

    @contextmanager
    def _locked(self):
        with open(self._lock_path, "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)

    def _total_unlocked(self) -> float:
        if not self.calls_path.exists():
            return 0.0
        with open(self.calls_path, newline="") as f:
            return sum(float(row["cost_usd"]) for row in csv.DictReader(f))

    def total(self) -> float:
        with self._locked():
            return self._total_unlocked()

    @staticmethod
    def _append(path: Path, fields: list[str], row: dict) -> None:
        new = not path.exists()
        with open(path, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            if new:
                writer.writeheader()
            writer.writerow(row)
            f.flush()
            os.fsync(f.fileno())

    def check_batch(self, n_runs: int, est_cost_per_run: float) -> float:
        """Refuse a batch whose projected cost would pass the cap. Returns the projection."""
        projected = n_runs * est_cost_per_run
        total = self.total()
        if total + projected > self.cap:
            raise BudgetExceeded(
                f"batch refused: spent ${total:.2f} + projected ${projected:.2f} "
                f"({n_runs} runs at ${est_cost_per_run:.4f}) exceeds the ${self.cap:.2f} cap"
            )
        return projected

    def check_call(self, worst_case: float) -> None:
        """Call before every API request. Raises if this call could pass the cap."""
        total = self.total()
        if total + worst_case > self.cap:
            raise BudgetExceeded(
                f"stopped: spent ${total:.2f}; one more call (up to ${worst_case:.4f}) "
                f"could exceed the ${self.cap:.2f} cap"
            )

    def record_call(self, run_id: str, phase: str, model: str, usage) -> float:
        tokens = usage_tokens(usage)
        cost = cost_of(model, tokens)
        with self._locked():
            self._append(self.calls_path, CALL_FIELDS, {
                "timestamp": _now(), "run_id": run_id, "phase": phase, "model": model,
                **tokens, "cost_usd": f"{cost:.6f}",
            })
        return cost

    def close_run(self, run_id: str) -> dict:
        """Write the per-run summary row with the running total."""
        with self._locked():
            rows = []
            if self.calls_path.exists():
                with open(self.calls_path, newline="") as f:
                    rows = [r for r in csv.DictReader(f) if r["run_id"] == run_id]
            if not rows:
                raise ValueError(f"no calls recorded for run {run_id!r}")
            token_fields = ["input_tokens", "cache_write_tokens", "cache_read_tokens", "output_tokens"]
            summary = {
                "timestamp": _now(), "run_id": run_id,
                "phase": rows[0]["phase"], "model": rows[0]["model"], "calls": len(rows),
                **{k: sum(int(r[k]) for r in rows) for k in token_fields},
                "cost_usd": f"{sum(float(r['cost_usd']) for r in rows):.6f}",
                "running_total_usd": f"{self._total_unlocked():.6f}",
            }
            self._append(self.runs_path, RUN_FIELDS, summary)
        return summary


class RunMeter:
    """Per-run guard: a dollar ceiling for one run on top of the global cap."""

    def __init__(self, ledger: Ledger, run_id: str, phase: str, model: str, *,
                 max_run_cost: float, max_input_tokens: int, max_output_tokens: int):
        if model not in PRICES:
            raise KeyError(f"no price for model {model!r}")
        self.ledger, self.run_id, self.phase, self.model = ledger, run_id, phase, model
        self.max_run_cost = max_run_cost
        self.worst_case = worst_case_call(model, max_input_tokens, max_output_tokens)
        self.spent = 0.0

    def before_call(self) -> None:
        if self.spent + self.worst_case > self.max_run_cost:
            raise BudgetExceeded(
                f"run {self.run_id}: spent ${self.spent:.4f}; another call could exceed "
                f"the per-run limit of ${self.max_run_cost:.2f}"
            )
        self.ledger.check_call(self.worst_case)

    def after_call(self, usage) -> float:
        cost = self.ledger.record_call(self.run_id, self.phase, self.model, usage)
        self.spent += cost
        return cost

    def close(self) -> dict:
        return self.ledger.close_run(self.run_id)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
