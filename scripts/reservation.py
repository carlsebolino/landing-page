"""Single-host release journal. Only the protected coordinator may write it."""

import json
import sqlite3
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path

from scripts.provenance import Run


@dataclass(frozen=True)
class Pin:
    run: Run
    manifest: str


@dataclass
class Record:
    phase: str
    deadline: int
    previous: str
    digest: str
    stage_run: str
    pair: str
    pr: int = 0
    merge: str = ""
    promotion: str = ""
    review: str = ""


def initialize(path: Path) -> None:
    """Explicit one-time provisioning. A lost journal must never recreate itself."""
    with path.open("xb"):
        pass
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
        CREATE TABLE runs (
            id TEXT PRIMARY KEY, pin TEXT NOT NULL, data TEXT NOT NULL, active INTEGER
        );
        CREATE UNIQUE INDEX one_writer ON runs(active) WHERE active = 1;
        CREATE TABLE history (id TEXT, recorded INTEGER, data TEXT);
        """)


@contextmanager
def transaction(path: Path) -> Iterator[sqlite3.Connection]:
    with (
        closing(
            sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True, timeout=1)
        ) as db,
        db,
    ):
        db.execute("BEGIN IMMEDIATE")
        yield db


def save(db: sqlite3.Connection, run: str, state: Record) -> None:
    data = json.dumps(asdict(state), sort_keys=True)
    active = int(state.phase not in {"aborted", "verified", "restored"})
    db.execute("UPDATE runs SET data=?, active=? WHERE id=?", (data, active, run))
    db.execute("INSERT INTO history VALUES (?, ?, ?)", (run, int(time.time()), data))


def reserve(path: Path, pin: Pin, state: Record) -> None:
    if state.phase != "deploying" or state.deadline <= time.time():
        raise ValueError("Invalid reservation")
    with transaction(path) as db:
        db.execute(
            "INSERT INTO runs VALUES (?, ?, '', 1)",
            (pin.run.run, json.dumps(asdict(pin), sort_keys=True)),
        )
        save(db, pin.run.run, state)


@contextmanager
def hold(
    path: Path, pin: Pin, *phases: str, recovery: bool = False
) -> Iterator[Record]:
    """Keep the write transaction across each operation, and ownership between runs."""
    with transaction(path) as db:
        row = db.execute("SELECT id,pin,data FROM runs WHERE active=1").fetchone()
        if not row or row[0] != pin.run.run or json.loads(row[1]) != asdict(pin):
            raise ValueError("Missing or different reservation")
        state = Record(**json.loads(row[2]))
        if state.phase not in phases or (
            not recovery and state.deadline <= time.time()
        ):
            raise ValueError("Wrong phase or expired reservation")
        yield state
        if not recovery and state.deadline <= time.time():
            raise ValueError("Reservation expired during operation")
        save(db, pin.run.run, state)


def invalidate(path: Path, pin: Pin) -> None:
    """Freeze a canceled or rejected candidate before draining its writers."""
    with hold(path, pin, "deploying", "staged", "qualified", recovery=True) as state:
        state.phase = "invalidated"


def reconcile(path: Path, pin: Pin, *, drained: bool, production: str) -> None:
    """Operator-only cancellation after writers stop and production is confirmed."""
    with hold(
        path,
        pin,
        "deploying",
        "staged",
        "qualified",
        "swapping",
        "health_failed",
        "recovering",
        "invalidated",
        recovery=True,
    ) as state:
        if drained is not True or production != state.previous:
            raise ValueError("Reconcile writers and both slots before releasing")
        state.phase = "aborted"
