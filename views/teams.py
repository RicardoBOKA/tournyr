"""Vue de saisie des équipes."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.models import LEVELS, STEP_TEAMS, new_team, new_team_id, phase1_step
from src.pools import generate_initial_pools


def _teams_to_dataframe(state) -> pd.DataFrame:
    if not state["teams"]:
        return pd.DataFrame(
            columns=["Équipe", "Établissement", "Niveau"]
        )
    return pd.DataFrame(
        [
            {
                "Équipe": t["name"],
                "Établissement": t["school"],
                "Niveau": t["level"],
            }
            for t in state["teams"]
        ]
    )


def _dataframe_to_teams(df: pd.DataFrame, existing) -> list:
    """Re-sérialise le DataFrame édité en liste d'équipes.

    Conserve les `id` existants quand on retrouve la même ligne (par nom +
    établissement). Ignore les lignes vides.
    """
    by_key: dict[tuple[str, str], str] = {}
    for t in existing:
        by_key[(t["name"].strip().lower(), t["school"].strip().lower())] = t["id"]

    result = []
    for _, row in df.iterrows():
        name = str(row.get("Équipe", "")).strip()
        school = str(row.get("Établissement", "")).strip()
        level = str(row.get("Niveau", "")).strip().upper()
        if not name:
            continue
        if level not in LEVELS:
            level = "B"
        key = (name.lower(), school.lower())
        tid = by_key.get(key) or new_team_id()
        result.append(
            {"id": tid, "name": name, "school": school, "level": level}
        )
    return result


def render() -> None:
    import app

    state = app.get_tournament()
    if state is None:
        st.warning("Créez ou importez un tournoi d'abord (Accueil).")
        return

    st.title("Équipes")
    st.caption(
        "Saisis les équipes : nom, établissement et niveau estimé (A = fort, "
        "B = moyen, C = débutant). 20 à 25 équipes recommandées."
    )

    df = _teams_to_dataframe(state)
    edited = st.data_editor(
        df,
        num_rows="dynamic",
        column_config={
            "Équipe": st.column_config.TextColumn("Équipe", required=True),
            "Établissement": st.column_config.TextColumn("Établissement"),
            "Niveau": st.column_config.SelectboxColumn(
                "Niveau", options=list(LEVELS), required=True
            ),
        },
        hide_index=True,
        width="stretch",
        key="teams_editor",
    )

    col_save, col_gen = st.columns([1, 2])
    with col_save:
        if st.button("Enregistrer la liste", width="stretch"):
            state["teams"] = _dataframe_to_teams(edited, state["teams"])
            if state["current_step"] == "home":
                state["current_step"] = STEP_TEAMS
            app.persist("equipes_modifiees")
            st.success(f"{len(state['teams'])} équipe(s) enregistrée(s).")
            st.rerun()

    n = len(state["teams"])
    with col_gen:
        already_started = any(
            m.get("validated") for m in state["phase1"]["manches"]
        )
        gen_disabled = n < 3 or already_started
        gen_help = None
        if n < 3:
            gen_help = "Il faut au moins 3 équipes pour générer des poules."
        elif already_started:
            gen_help = "La phase 1 a déjà commencé : régénérer les poules effacerait les scores."
        if st.button(
            "Générer les poules de la manche 1",
            type="primary",
            disabled=gen_disabled,
            help=gen_help,
            width="stretch",
        ):
            # On synchronise d'abord la liste avec ce qui est affiché.
            state["teams"] = _dataframe_to_teams(edited, state["teams"])
            if len(state["teams"]) < 3:
                st.error("Il faut au moins 3 équipes.")
            else:
                pools = generate_initial_pools(state["teams"], manche_index=1)
                state["phase1"]["manches"] = [
                    {"index": 1, "validated": False, "pools": pools}
                ]
                state["current_step"] = phase1_step(1)
                state["bracket"] = None
                app.persist("poules_manche_1_generees")
                app.navigate_to("Phase 1 — Manche 1")
                st.rerun()

    st.caption(f"Total : **{n}** équipe(s)")
    if n and (n < 20 or n > 25):
        st.info(
            "Le programme est optimisé pour 20–25 équipes mais fonctionne aussi "
            "en dehors de cette plage."
        )
