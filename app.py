"""Task 5: REST API with Per-User Access (local certificate edition)."""
from __future__ import annotations

import csv
import os
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse

DATA = Path(os.environ.get("DV_DATA_DIR", Path(__file__).resolve().parent / "data"))


@dataclass(frozen=True)
class Permission:
    role: str
    target: str
    valid_until: date | None

    def active(self, today: date) -> bool:
        return self.valid_until is None or today <= self.valid_until


@dataclass
class Store:
    growers: dict[str, dict[str, str]]
    bills: dict[str, list[dict]]
    access: dict[str, list[Permission]]
    clerk_cycles: frozenset[str]


def read_csv(directory: Path, filename: str) -> list[dict[str, str]]:
    with (directory / filename).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def load_data(directory: Path = DATA) -> Store:
    """Load all three CSVs once; fail startup if the supplied data is invalid."""
    directory = Path(directory)
    growers = {row["grower_code"]: row for row in read_csv(directory, "growers.csv")}

    # Each grower/cycle has one authoritative bill: the highest version.
    latest: dict[tuple[str, str], dict] = {}
    for row in read_csv(directory, "bills.csv"):
        code, cycle = row["grower_code"], row["cycle"]
        if code not in growers:
            raise ValueError("Bill references a missing grower")
        bill = {**row, "version": int(row["version"])}
        key = (code, cycle)
        if key not in latest or bill["version"] > latest[key]["version"]:
            latest[key] = bill

    bills: dict[str, list[dict]] = defaultdict(list)
    for (code, _), bill in latest.items():
        bills[code].append(bill)
    for items in bills.values():
        items.sort(key=lambda item: item["cycle"], reverse=True)

    access: dict[str, list[Permission]] = defaultdict(list)
    for row in read_csv(directory, "access.csv"):
        raw = row["valid_until"].strip()
        permission = Permission(row["role"], row["for_grower_or_centre"],
                                date.fromisoformat(raw) if raw else None)
        access[row["phone"]].append(permission)

    cycles = sorted({cycle for _, cycle in latest}, reverse=True)
    return Store(growers, dict(bills), dict(access), frozenset(cycles[:3]))


def can_view(store: Store, phone: str, code: str, cycle: str | None,
             today: date) -> bool:
    """One deny-by-default rule, with permissions checked as of each request."""
    grower = store.growers.get(code)
    if grower is None:
        return False
    for permission in store.access.get(phone, []):
        if not permission.active(today):
            continue
        if permission.role in ("grower", "helper") and permission.target == code:
            return True
        if permission.role == "clerk" and permission.target == grower["centre_id"]:
            if cycle is None or cycle in store.clerk_cycles:
                return True
    return False


def current_date() -> date:
    """For reproducible demonstrations, DV_TODAY may override the local date."""
    override = os.environ.get("DV_TODAY")
    return date.fromisoformat(override) if override else date.today()


def problem(status: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": message})


def create_app(data_directory: Path = DATA,
               today_provider: Callable[[], date] = current_date) -> FastAPI:
    store = load_data(data_directory)
    api = FastAPI(title="Task 5: REST API with Per-User Access", version="1.0.0",
                  description="Local training API; X-Phone is not secure authentication.")

    @api.middleware("http")
    async def prevent_bill_caching(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/growers/"):
            response.headers["Cache-Control"] = "private, no-store"
        return response

    @api.get("/health")
    def health():
        # Public liveness probe, exposing no grower or billing information.
        return {"status": "ok"}

    @api.get("/growers/{code}/bills")
    def get_bills(code: str, x_phone: str | None = Header(default=None, alias="X-Phone")):
        phone = (x_phone or "").strip()
        if not phone or phone not in store.access:
            return problem(401, "Phone header missing or unrecognized")
        if code not in store.growers:
            return problem(404, "Grower not found")
        today = today_provider()
        if not can_view(store, phone, code, None, today):
            return problem(403, "Access denied")
        # Re-check scope for every item; clerks only see the three newest cycles.
        allowed = [bill for bill in store.bills.get(code, [])
                   if can_view(store, phone, code, bill["cycle"], today)]
        return {"grower_code": code, "bills": allowed}

    return api


app = create_app()
