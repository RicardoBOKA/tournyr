"""Vue du classement général."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.exports import export_all_excel, export_ranking_csv
from src.ranking import compute_general_ranking


def render() -> None:
    import app

    state = app.get_tournament()
    if state is None:
        st.warning("Créez ou importez un tournoi d'abord (Accueil).")
        return
    if not state["teams"]:
        st.info("Saisis d'abord les équipes.")
        return

    st.title("Classement général")
    st.caption(
        "Calculé automatiquement à partir des manches validées. Critère "
        "principal : moins de pénalité. Égalités tranchées par points bruts "
        "cumulés, puis nombre de 1res places."
    )

    rows = compute_general_ranking(state)
    if not rows:
        st.info("Pas encore de données.")
        return

    validated = sum(1 for m in state["phase1"]["manches"] if m.get("validated"))
    st.write(f"Manches validées : **{validated}**")

    df = pd.DataFrame(
        [
            {
                "#": r["rank"],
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
    st.dataframe(df, hide_index=True, width="stretch")

    col1, col2 = st.columns(2)
    with col1:
        st.download_button(
            "Exporter le classement (CSV)",
            data=export_ranking_csv(state),
            file_name=f"classement_{state['slug']}.csv",
            mime="text/csv",
            width="stretch",
        )
    with col2:
        st.download_button(
            "Exporter tout (Excel)",
            data=export_all_excel(state),
            file_name=f"tournoi_{state['slug']}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
