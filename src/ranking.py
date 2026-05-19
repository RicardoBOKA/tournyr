"""Calcul des classements de poule et du classement général."""

from __future__ import annotations

from typing import TypedDict

from .models import (
    PENALTY_BY_RANK_IN_POOL,
    Manche,
    Pool,
    Team,
    Tournament,
    get_team,
)


class PoolStanding(TypedDict):
    team_id: str
    rank: int
    score: int
    penalty: int


class RankingEntry(TypedDict):
    team_id: str
    name: str
    school: str
    level: str
    penalty: int
    raw_points: int
    first_places: int
    manches_played: int
    rank: int


def pool_penalty(rank_in_pool: int, pool_size: int) -> int:
    """1er → 1 pt, 2e → 2 pts, 3e (et 4e si pool de 4) → 3 pts."""
    if rank_in_pool in PENALTY_BY_RANK_IN_POOL:
        return PENALTY_BY_RANK_IN_POOL[rank_in_pool]
    return max(PENALTY_BY_RANK_IN_POOL.values())


def compute_pool_standings(
    pool: Pool, tournament: Tournament | None = None
) -> list[PoolStanding]:
    """Classement d'une poule. Égalités tranchées par nom d'équipe (asc),
    puis par id pour rester déterministe.
    """
    if not pool["team_ids"]:
        return []

    def _name_for(tid: str) -> str:
        if tournament is None:
            return tid
        team = get_team(tournament, tid)
        return team["name"].lower() if team else tid

    entries = []
    for tid in pool["team_ids"]:
        score = int(pool["scores"].get(tid, 0))
        entries.append((tid, score))
    entries.sort(key=lambda e: (-e[1], _name_for(e[0]), e[0]))

    pool_size = len(pool["team_ids"])
    standings: list[PoolStanding] = []
    for rank, (tid, score) in enumerate(entries, start=1):
        standings.append(
            {
                "team_id": tid,
                "rank": rank,
                "score": score,
                "penalty": pool_penalty(rank, pool_size),
            }
        )
    return standings


def _pool_is_played(pool: Pool) -> bool:
    """Une poule est jouée dès qu'au moins un score y est saisi."""
    return any(v is not None for v in pool["scores"].values())


def _manche_pool_standings(
    manche: Manche, tournament: Tournament | None = None
) -> list[PoolStanding]:
    all_standings: list[PoolStanding] = []
    for pool in manche["pools"]:
        if not _pool_is_played(pool):
            continue
        all_standings.extend(compute_pool_standings(pool, tournament))
    return all_standings


def compute_general_ranking(tournament: Tournament) -> list[RankingEntry]:
    """Classement général basé sur les manches validées (ou jouées).

    Règles :
    - on cumule les pénalités, les points bruts et le nombre de 1res places ;
    - tri : pénalité asc, points bruts desc, 1res places desc, nom asc.
    """
    aggregate: dict[str, dict[str, int]] = {}
    for team in tournament["teams"]:
        aggregate[team["id"]] = {
            "penalty": 0,
            "raw_points": 0,
            "first_places": 0,
            "manches_played": 0,
        }

    for manche in tournament["phase1"]["manches"]:
        if not manche.get("validated"):
            continue
        standings = _manche_pool_standings(manche, tournament)
        for s in standings:
            tid = s["team_id"]
            if tid not in aggregate:
                continue
            aggregate[tid]["penalty"] += s["penalty"]
            aggregate[tid]["raw_points"] += s["score"]
            aggregate[tid]["manches_played"] += 1
            if s["rank"] == 1:
                aggregate[tid]["first_places"] += 1

    rows: list[RankingEntry] = []
    for team in tournament["teams"]:
        agg = aggregate[team["id"]]
        rows.append(
            {
                "team_id": team["id"],
                "name": team["name"],
                "school": team["school"],
                "level": team["level"],
                "penalty": agg["penalty"],
                "raw_points": agg["raw_points"],
                "first_places": agg["first_places"],
                "manches_played": agg["manches_played"],
                "rank": 0,
            }
        )

    # Les équipes qui n'ont pas encore joué doivent apparaître en bas pour ne
    # pas profiter d'un faux 0 pénalité.
    has_any_validated = any(
        m.get("validated") for m in tournament["phase1"]["manches"]
    )
    rows.sort(
        key=lambda r: (
            0 if r["manches_played"] > 0 or not has_any_validated else 1,
            r["penalty"],
            -r["raw_points"],
            -r["first_places"],
            r["name"].lower(),
            r["team_id"],
        )
    )

    for i, row in enumerate(rows, start=1):
        row["rank"] = i
    return rows


def ranked_team_ids(tournament: Tournament) -> list[str]:
    """Liste des ids du meilleur au moins bon, utile pour le re-seed."""
    return [r["team_id"] for r in compute_general_ranking(tournament)]
