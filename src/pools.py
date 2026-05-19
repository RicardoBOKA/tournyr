"""Génération et re-seed des poules par serpentin.

- `compute_pool_sizes` : décide combien de poules de 3 et 4 pour `n` équipes.
- `generate_initial_pools` : poules de la manche 1 (tri par niveau A>B>C).
- `reseed_pools` : poules d'une manche suivante (tri par classement général).

Toutes les fonctions sont pures et déterministes.
"""

from __future__ import annotations

from typing import Iterable

from .models import LEVEL_ORDER, Pool, Team


def compute_pool_sizes(n_teams: int) -> list[int]:
    """Décompose `n_teams` en un mélange de poules de 3 et de 4.

    On résout `3a + 4b = n` avec `b = n % 3` (qui donne le plus petit nombre
    de poules de 4 possible). Les poules de 4 sont placées en premier afin
    que, après distribution en serpentin, elles reçoivent un mix équilibré
    (meilleur seed + seeds moyens + seed faible).

    Raises:
        ValueError: si `n_teams` est trop petit (< 3) pour former une poule.
    """
    if n_teams < 3:
        raise ValueError(
            f"Impossible de former des poules de 3 ou 4 avec {n_teams} équipes."
        )
    b = n_teams % 3
    a = (n_teams - 4 * b) // 3
    if a < 0:
        # Cas pathologique pour de très petits n (ex: n=5 → b=2, a=-1).
        # On retombe sur une seule poule.
        return [n_teams]
    return [4] * b + [3] * a


def _distribute_serpentine(team_ids: list[str], pool_sizes: list[int]) -> list[list[str]]:
    """Distribution en serpentin sur des poules de tailles potentiellement
    différentes. Les équipes sont consommées dans l'ordre donné (meilleures
    en premier).
    """
    pools: list[list[str]] = [[] for _ in pool_sizes]
    max_size = max(pool_sizes) if pool_sizes else 0
    cursor = 0
    n_teams = len(team_ids)
    for row in range(max_size):
        order = range(len(pool_sizes))
        if row % 2 == 1:
            order = reversed(order)
        for pool_idx in order:
            if cursor >= n_teams:
                return pools
            if len(pools[pool_idx]) < pool_sizes[pool_idx]:
                pools[pool_idx].append(team_ids[cursor])
                cursor += 1
    return pools


def _row_of_team(pool: list[str], team_id: str) -> int:
    """Position de l'équipe dans la poule (~ "niveau" approximatif)."""
    return pool.index(team_id)


def _has_school_collision(pool: list[str], teams_by_id: dict[str, Team]) -> bool:
    seen: set[str] = set()
    for tid in pool:
        s = teams_by_id[tid]["school"]
        if s and s in seen:
            return True
        if s:
            seen.add(s)
    return False


def _try_resolve_school_collisions(
    pools: list[list[str]], teams_by_id: dict[str, Team]
) -> list[list[str]]:
    """Tente quelques swaps pour réduire les collisions d'établissement.

    Best-effort, non bloquant : si aucun swap valide n'est trouvé, on laisse
    la collision en place.
    """
    pools = [list(p) for p in pools]
    max_passes = 4
    for _ in range(max_passes):
        changed = False
        for i, pool_a in enumerate(pools):
            schools_a: dict[str, list[str]] = {}
            for tid in pool_a:
                s = teams_by_id[tid]["school"]
                if not s:
                    continue
                schools_a.setdefault(s, []).append(tid)
            duplicates = [tids for tids in schools_a.values() if len(tids) > 1]
            if not duplicates:
                continue
            for dup_group in duplicates:
                victim = dup_group[-1]  # On déplace l'équipe la plus basse dans la poule.
                row = _row_of_team(pool_a, victim)
                for j, pool_b in enumerate(pools):
                    if j == i:
                        continue
                    if row >= len(pool_b):
                        continue
                    candidate = pool_b[row]
                    if teams_by_id[candidate]["school"] == teams_by_id[victim]["school"]:
                        continue
                    new_a = pool_a.copy()
                    new_b = pool_b.copy()
                    new_a[new_a.index(victim)] = candidate
                    new_b[row] = victim
                    if _has_school_collision(new_a, teams_by_id):
                        continue
                    if _has_school_collision(new_b, teams_by_id):
                        continue
                    pools[i] = new_a
                    pools[j] = new_b
                    changed = True
                    break
                if changed:
                    break
            if changed:
                break
        if not changed:
            break
    return pools


def _build_pool_objects(
    distribution: Iterable[Iterable[str]], manche_index: int
) -> list[Pool]:
    pools: list[Pool] = []
    for idx, team_ids in enumerate(distribution, start=1):
        pool: Pool = {
            "id": f"m{manche_index}_p{idx}",
            "team_ids": list(team_ids),
            "scores": {},
        }
        pools.append(pool)
    return pools


def generate_initial_pools(teams: list[Team], manche_index: int = 1) -> list[Pool]:
    """Crée les poules de la manche 1 par tri niveau (A>B>C) + serpentin."""
    if not teams:
        return []
    teams_by_id = {t["id"]: t for t in teams}
    sorted_teams = sorted(
        teams,
        key=lambda t: (LEVEL_ORDER[t["level"]], t["name"].lower(), t["id"]),
    )
    sorted_ids = [t["id"] for t in sorted_teams]
    pool_sizes = compute_pool_sizes(len(sorted_ids))
    distribution = _distribute_serpentine(sorted_ids, pool_sizes)
    distribution = _try_resolve_school_collisions(distribution, teams_by_id)
    return _build_pool_objects(distribution, manche_index)


def reseed_pools(
    teams: list[Team],
    ranked_team_ids: list[str],
    manche_index: int,
) -> list[Pool]:
    """Poules d'une manche suivante en repartant du classement provisoire.

    `ranked_team_ids` doit être ordonné du meilleur (seed 1) au moins bon.
    """
    if not teams:
        return []
    teams_by_id = {t["id"]: t for t in teams}
    known = {t["id"] for t in teams}
    sorted_ids = [tid for tid in ranked_team_ids if tid in known]
    # Filet de sécurité : on ajoute toute équipe absente du classement
    # (ne devrait pas arriver) en fin de liste, triée par nom.
    missing = [tid for tid in known if tid not in sorted_ids]
    missing.sort(key=lambda tid: teams_by_id[tid]["name"].lower())
    sorted_ids.extend(missing)
    pool_sizes = compute_pool_sizes(len(sorted_ids))
    distribution = _distribute_serpentine(sorted_ids, pool_sizes)
    distribution = _try_resolve_school_collisions(distribution, teams_by_id)
    return _build_pool_objects(distribution, manche_index)
