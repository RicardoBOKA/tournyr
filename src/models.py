"""Modèle de données du tournoi.

Le tournoi vit en mémoire comme un simple `dict` (sérialisable en JSON sans
conversion supplémentaire). Les `TypedDict` ci-dessous documentent la forme
attendue. Les helpers `new_*` produisent des structures vides cohérentes.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, TypedDict
import re
import uuid

SCHEMA_VERSION = 1

Level = Literal["A", "B", "C"]
LEVELS: tuple[Level, ...] = ("A", "B", "C")
LEVEL_ORDER: dict[Level, int] = {"A": 0, "B": 1, "C": 2}

NB_MANCHES_PHASE_1 = 3

PENALTY_BY_RANK_IN_POOL: dict[int, int] = {1: 1, 2: 2, 3: 3, 4: 3}

STEP_HOME = "home"
STEP_TEAMS = "teams"
STEP_PHASE1_PREFIX = "phase1_manche_"
STEP_BRACKET = "bracket"
STEP_DONE = "done"


class Team(TypedDict):
    id: str
    name: str
    school: str
    level: Level


class Pool(TypedDict):
    id: str
    team_ids: list[str]
    scores: dict[str, int]


class Manche(TypedDict):
    index: int
    validated: bool
    pools: list[Pool]


class Phase1(TypedDict):
    manches: list[Manche]


class Match(TypedDict):
    id: str
    team1: str | None
    team2: str | None
    score1: int | None
    score2: int | None
    winner: str | None
    bye: bool


class Round(TypedDict):
    name: str
    matches: list[Match]


class Bracket(TypedDict):
    size: int
    rounds: list[Round]
    semifinalists: list[str]


class Tournament(TypedDict):
    version: int
    name: str
    slug: str
    created_at: str
    updated_at: str
    current_step: str
    teams: list[Team]
    phase1: Phase1
    bracket: Bracket | None


def _now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def slugify(name: str) -> str:
    """Slug ascii sûr pour un nom de dossier."""
    s = name.strip().lower()
    s = re.sub(r"[^\w\s-]", "", s, flags=re.UNICODE)
    s = re.sub(r"[\s_-]+", "-", s)
    s = s.strip("-")
    return s or "tournoi"


def new_team_id() -> str:
    return f"t_{uuid.uuid4().hex[:8]}"


def new_team(name: str, school: str, level: Level) -> Team:
    return {
        "id": new_team_id(),
        "name": name.strip(),
        "school": school.strip(),
        "level": level,
    }


def new_tournament(name: str) -> Tournament:
    """Tournoi vierge prêt à recevoir des équipes."""
    now = _now_iso()
    return {
        "version": SCHEMA_VERSION,
        "name": name.strip() or "Tournoi",
        "slug": slugify(name),
        "created_at": now,
        "updated_at": now,
        "current_step": STEP_TEAMS,
        "teams": [],
        "phase1": {"manches": []},
        "bracket": None,
    }


def phase1_step(index: int) -> str:
    """`phase1_manche_1`, ..."""
    return f"{STEP_PHASE1_PREFIX}{index}"


def parse_phase1_step(step: str) -> int | None:
    if not step.startswith(STEP_PHASE1_PREFIX):
        return None
    try:
        return int(step[len(STEP_PHASE1_PREFIX) :])
    except ValueError:
        return None


def get_team(tournament: Tournament, team_id: str) -> Team | None:
    for team in tournament["teams"]:
        if team["id"] == team_id:
            return team
    return None


def team_name(tournament: Tournament, team_id: str | None) -> str:
    if team_id is None:
        return "—"
    t = get_team(tournament, team_id)
    return t["name"] if t else f"?{team_id}"


def get_manche(tournament: Tournament, index: int) -> Manche | None:
    for m in tournament["phase1"]["manches"]:
        if m["index"] == index:
            return m
    return None


def ensure_manche(tournament: Tournament, index: int, pools: list[Pool]) -> Manche:
    """Insère/écrase une manche à l'index donné."""
    existing = get_manche(tournament, index)
    if existing is not None:
        existing["pools"] = pools
        existing["validated"] = False
        return existing
    manche: Manche = {"index": index, "validated": False, "pools": pools}
    tournament["phase1"]["manches"].append(manche)
    tournament["phase1"]["manches"].sort(key=lambda m: m["index"])
    return manche
