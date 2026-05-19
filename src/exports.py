"""Exports CSV et Excel à partir du `tournament.json`.

Sortie en mémoire (`bytes`) pour intégration directe avec `st.download_button`.
Les exports sont en lecture seule : ils ne modifient jamais l'état.
"""

from __future__ import annotations

import io

import pandas as pd

from .bracket import get_semifinalists
from .models import Tournament, team_name
from .ranking import compute_general_ranking, compute_pool_standings


def _df_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8-sig")


def teams_dataframe(tournament: Tournament) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Équipe": t["name"],
                "Établissement": t["school"],
                "Niveau": t["level"],
            }
            for t in tournament["teams"]
        ]
    )


def pools_dataframe(tournament: Tournament, manche_index: int) -> pd.DataFrame:
    manche = next(
        (m for m in tournament["phase1"]["manches"] if m["index"] == manche_index),
        None,
    )
    if manche is None:
        return pd.DataFrame()
    rows = []
    for pool in manche["pools"]:
        standings = compute_pool_standings(pool, tournament)
        ranks = {s["team_id"]: s["rank"] for s in standings}
        penalties = {s["team_id"]: s["penalty"] for s in standings}
        for tid in pool["team_ids"]:
            rows.append(
                {
                    "Poule": pool["id"],
                    "Équipe": team_name(tournament, tid),
                    "Score": pool["scores"].get(tid, ""),
                    "Rang poule": ranks.get(tid, ""),
                    "Pénalité": penalties.get(tid, ""),
                }
            )
    return pd.DataFrame(rows)


def ranking_dataframe(tournament: Tournament) -> pd.DataFrame:
    rows = compute_general_ranking(tournament)
    return pd.DataFrame(
        [
            {
                "Classement": r["rank"],
                "Équipe": r["name"],
                "Établissement": r["school"],
                "Niveau": r["level"],
                "Pénalité": r["penalty"],
                "Points bruts": r["raw_points"],
                "1res places": r["first_places"],
                "Manches jouées": r["manches_played"],
            }
            for r in rows
        ]
    )


def bracket_dataframe(tournament: Tournament) -> pd.DataFrame:
    bracket = tournament.get("bracket")
    if not bracket:
        return pd.DataFrame()
    rows = []
    for round_obj in bracket["rounds"]:
        for m in round_obj["matches"]:
            rows.append(
                {
                    "Tour": round_obj["name"],
                    "Match": m["id"],
                    "Équipe 1": team_name(tournament, m["team1"]),
                    "Score 1": m["score1"] if m["score1"] is not None else "",
                    "Équipe 2": team_name(tournament, m["team2"]),
                    "Score 2": m["score2"] if m["score2"] is not None else "",
                    "Gagnant": team_name(tournament, m["winner"]) if m["winner"] else "",
                    "Bye": "oui" if m["bye"] else "",
                }
            )
    semis = get_semifinalists(bracket)
    if semis:
        rows.append({"Tour": "Demi-finalistes", "Match": "", "Équipe 1": "", "Score 1": "", "Équipe 2": "", "Score 2": "", "Gagnant": ", ".join(team_name(tournament, t) for t in semis), "Bye": ""})
    return pd.DataFrame(rows)


def export_teams_csv(tournament: Tournament) -> bytes:
    return _df_to_csv_bytes(teams_dataframe(tournament))


def export_pools_csv(tournament: Tournament, manche_index: int) -> bytes:
    return _df_to_csv_bytes(pools_dataframe(tournament, manche_index))


def export_ranking_csv(tournament: Tournament) -> bytes:
    return _df_to_csv_bytes(ranking_dataframe(tournament))


def export_bracket_csv(tournament: Tournament) -> bytes:
    return _df_to_csv_bytes(bracket_dataframe(tournament))


def export_all_excel(tournament: Tournament) -> bytes:
    """Fichier `.xlsx` multi-onglets résumant tout le tournoi."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        teams_dataframe(tournament).to_excel(writer, sheet_name="Équipes", index=False)
        for manche in tournament["phase1"]["manches"]:
            sheet = f"Poules M{manche['index']}"
            pools_dataframe(tournament, manche["index"]).to_excel(
                writer, sheet_name=sheet[:31], index=False
            )
        ranking_dataframe(tournament).to_excel(
            writer, sheet_name="Classement", index=False
        )
        if tournament.get("bracket"):
            bracket_dataframe(tournament).to_excel(
                writer, sheet_name="Tableau final", index=False
            )
    return buffer.getvalue()
