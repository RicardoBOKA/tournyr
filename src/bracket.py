"""Tableau final à élimination directe.

L'objectif est d'identifier les 4 demi-finalistes — on joue donc jusqu'au
tour des quarts de finale inclus. Les meilleurs seeds reçoivent un bye quand
le nombre d'équipes n'est pas une puissance de 2.

Algorithme de construction :
1. On calcule la puissance de 2 supérieure ou égale à N (taille du tableau).
2. On place les équipes selon l'ordre de seeding standard (1 vs N, etc.).
3. Pour chaque match, on calcule par analyse récursive du sous-arbre
   l'état de chacun de ses deux côtés (équipe réelle, slot vide, ou à
   déterminer). Cela permet de propager les byes au moment de la
   construction tout en distinguant les vrais "TBD" des "permanents vides".
"""

from __future__ import annotations

from typing import Literal

from .models import Bracket, Match, Round

SlotStatus = Literal["real", "empty", "tbd"]


def next_power_of_2(n: int) -> int:
    if n < 1:
        return 1
    p = 1
    while p < n:
        p *= 2
    return p


def _seed_order(size: int) -> list[int]:
    """Ordre standard d'un bracket à élimination directe.

    Exemples :
    - size 4  -> [1, 4, 2, 3]
    - size 8  -> [1, 8, 4, 5, 2, 7, 3, 6]
    - size 16 -> [1, 16, 8, 9, 4, 13, 5, 12, 2, 15, 7, 10, 3, 14, 6, 11]
    """
    if size <= 1:
        return [1]
    if size == 2:
        return [1, 2]
    half = _seed_order(size // 2)
    result: list[int] = []
    for s in half:
        result.append(s)
        result.append(size + 1 - s)
    return result


_ROUND_NAMES = {
    2: "Finale",
    4: "Demi-finales",
    8: "Quarts de finale",
    16: "1/8 de finale",
    32: "1/16 de finale",
    64: "1/32 de finale",
}


def _round_name(round_size: int) -> str:
    return _ROUND_NAMES.get(round_size, f"Tour de {round_size}")


def _survivors_per_round(
    initial: list[tuple[SlotStatus, str | None]],
) -> list[list[tuple[SlotStatus, str | None]]]:
    """Calcule, pour chaque tour, le statut du "survivant" de chaque sous-arbre.

    Statut possible :
    - ("real", team_id) : équipe connue dès la construction (via bye(s)).
    - ("empty", None)   : aucun joueur ne sortira de ce sous-arbre.
    - ("tbd", None)     : sera décidé en jouant.
    """
    survivors = [initial]
    while len(survivors[-1]) > 1:
        prev = survivors[-1]
        cur: list[tuple[SlotStatus, str | None]] = []
        for i in range(0, len(prev), 2):
            left_status, left_v = prev[i]
            right_status, right_v = prev[i + 1]
            if left_status == "empty" and right_status == "empty":
                cur.append(("empty", None))
            elif left_status == "empty" and right_status == "real":
                cur.append(("real", right_v))
            elif left_status == "real" and right_status == "empty":
                cur.append(("real", left_v))
            else:
                cur.append(("tbd", None))
        survivors.append(cur)
    return survivors


def _make_match(
    mid: str,
    left_status: SlotStatus,
    left_team: str | None,
    right_status: SlotStatus,
    right_team: str | None,
) -> Match:
    t1 = left_team if left_status == "real" else None
    t2 = right_team if right_status == "real" else None
    if left_status == "empty" and right_status == "empty":
        return {
            "id": mid,
            "team1": None,
            "team2": None,
            "score1": None,
            "score2": None,
            "winner": None,
            "bye": True,
        }
    if left_status == "empty" and right_status == "real":
        return {
            "id": mid,
            "team1": None,
            "team2": t2,
            "score1": None,
            "score2": None,
            "winner": t2,
            "bye": True,
        }
    if left_status == "real" and right_status == "empty":
        return {
            "id": mid,
            "team1": t1,
            "team2": None,
            "score1": None,
            "score2": None,
            "winner": t1,
            "bye": True,
        }
    # Toute autre combinaison correspond à un match qui devra être joué.
    # team1/team2 sont déjà résolus si le sous-arbre correspondant est un bye
    # (statut "real"), sinon laissés à None pour propagation ultérieure.
    return {
        "id": mid,
        "team1": t1,
        "team2": t2,
        "score1": None,
        "score2": None,
        "winner": None,
        "bye": False,
    }


def build_bracket(seeded_team_ids: list[str]) -> Bracket:
    """Construit le tableau à partir des seeds (du meilleur au moins bon).

    On joue tant qu'il reste plus de 4 équipes : `bracket["semifinalists"]`
    correspond aux gagnants du dernier tour joué.
    """
    n = len(seeded_team_ids)
    size = next_power_of_2(max(n, 1))
    bracket: Bracket = {"size": size, "rounds": [], "semifinalists": []}
    if n == 0:
        return bracket
    if n <= 4:
        bracket["semifinalists"] = list(seeded_team_ids)
        return bracket

    order = _seed_order(size)
    initial: list[tuple[SlotStatus, str | None]] = []
    for s in order:
        if s <= n:
            initial.append(("real", seeded_team_ids[s - 1]))
        else:
            initial.append(("empty", None))

    survivors = _survivors_per_round(initial)

    round_idx = 0
    for r_input_idx in range(0, len(survivors) - 1):
        prev = survivors[r_input_idx]
        if len(prev) <= 4:
            break
        round_idx += 1
        matches: list[Match] = []
        for i in range(0, len(prev), 2):
            mid = f"r{round_idx}_m{i // 2 + 1}"
            left_status, left_team = prev[i]
            right_status, right_team = prev[i + 1]
            matches.append(
                _make_match(mid, left_status, left_team, right_status, right_team)
            )
        bracket["rounds"].append(
            {"name": _round_name(len(prev)), "matches": matches}
        )

    bracket["semifinalists"] = _collect_semifinalists(bracket)
    return bracket


def _find_match(
    bracket: Bracket, match_id: str
) -> tuple[int, int, Match] | tuple[None, None, None]:
    for r_idx, round_obj in enumerate(bracket["rounds"]):
        for m_idx, match in enumerate(round_obj["matches"]):
            if match["id"] == match_id:
                return r_idx, m_idx, match
    return None, None, None


def record_match_result(
    bracket: Bracket, match_id: str, score1: int | None, score2: int | None
) -> Bracket:
    """Enregistre un score, déduit le gagnant et propage."""
    r_idx, m_idx, match = _find_match(bracket, match_id)
    if match is None or r_idx is None or m_idx is None:
        raise ValueError(f"Match {match_id} introuvable.")
    if match["bye"]:
        raise ValueError("Impossible de saisir un score pour un bye.")
    if match["team1"] is None or match["team2"] is None:
        raise ValueError("Les deux équipes doivent être connues pour saisir un score.")

    if score1 is None or score2 is None:
        match["score1"] = score1
        match["score2"] = score2
        match["winner"] = None
    else:
        s1, s2 = int(score1), int(score2)
        if s1 == s2:
            raise ValueError("Un match ne peut pas se terminer par une égalité.")
        match["score1"] = s1
        match["score2"] = s2
        match["winner"] = match["team1"] if s1 > s2 else match["team2"]

    _propagate(bracket, r_idx, m_idx)
    bracket["semifinalists"] = _collect_semifinalists(bracket)
    return bracket


def set_match_winner(bracket: Bracket, match_id: str, winner: str | None) -> Bracket:
    """Variante quand on ne saisit que le gagnant (sans score précis)."""
    r_idx, m_idx, match = _find_match(bracket, match_id)
    if match is None or r_idx is None or m_idx is None:
        raise ValueError(f"Match {match_id} introuvable.")
    if match["bye"]:
        raise ValueError("Impossible de modifier un bye.")
    if winner is not None and winner not in (match["team1"], match["team2"]):
        raise ValueError("Le gagnant doit être l'une des deux équipes du match.")
    match["winner"] = winner
    _propagate(bracket, r_idx, m_idx)
    bracket["semifinalists"] = _collect_semifinalists(bracket)
    return bracket


def _propagate(bracket: Bracket, round_idx: int, match_idx: int) -> None:
    """Recopie le gagnant dans le tour suivant et invalide les tours en aval
    si le gagnant a changé.
    """
    cur_match = bracket["rounds"][round_idx]["matches"][match_idx]
    winner = cur_match["winner"]
    if round_idx + 1 >= len(bracket["rounds"]):
        return
    next_match = bracket["rounds"][round_idx + 1]["matches"][match_idx // 2]
    slot = "team1" if match_idx % 2 == 0 else "team2"
    old_value = next_match[slot]
    next_match[slot] = winner
    if old_value != winner:
        if not next_match["bye"]:
            next_match["score1"] = None
            next_match["score2"] = None
            next_match["winner"] = None
        _propagate(bracket, round_idx + 1, match_idx // 2)


def _collect_semifinalists(bracket: Bracket) -> list[str]:
    if not bracket["rounds"]:
        return list(bracket.get("semifinalists") or [])
    last = bracket["rounds"][-1]
    return [m["winner"] for m in last["matches"] if m["winner"] is not None]


def get_semifinalists(bracket: Bracket) -> list[str]:
    """4 demi-finalistes une fois la phase atteinte (liste vide sinon)."""
    return _collect_semifinalists(bracket)


def is_phase_complete(bracket: Bracket) -> bool:
    """Tous les matchs du dernier tour ont un gagnant ?"""
    if not bracket["rounds"]:
        return len(bracket.get("semifinalists") or []) > 0
    last = bracket["rounds"][-1]
    return all(m["winner"] is not None for m in last["matches"])
