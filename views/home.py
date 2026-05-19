"""Vue d'accueil : créer un nouveau tournoi ou importer un `tournament.json`."""

from __future__ import annotations

import streamlit as st

from src.models import STEP_TEAMS, new_tournament
from src.storage import TournamentLoadError, load_from_upload


def render() -> None:
    import app  # import différé pour éviter une dépendance circulaire

    st.title("Tournoi Beach")
    st.write(
        "Outil simple pour gérer un tournoi de beach-volley de 20 à 25 équipes : "
        "saisie des équipes, génération automatique des poules, classement après "
        "chaque manche, et tableau final à élimination directe jusqu'aux demi-finalistes."
    )

    col1, col2 = st.columns(2, gap="large")

    with col1:
        st.subheader("Nouveau tournoi")
        with st.form("new_tournament_form", clear_on_submit=False):
            name = st.text_input(
                "Nom du tournoi", value="Tournoi Beach", help="Ex : Tournoi Beach Lycée 2026"
            )
            submitted = st.form_submit_button("Créer", type="primary")
            if submitted:
                if not name.strip():
                    st.error("Le nom est requis.")
                else:
                    state = new_tournament(name)
                    state["current_step"] = STEP_TEAMS
                    app.set_tournament(state)
                    app.persist("tournoi_cree")
                    app.navigate_to("Équipes")
                    st.rerun()

    with col2:
        st.subheader("Importer un tournoi existant")
        uploaded = st.file_uploader(
            "Sélectionner un `tournament.json`",
            type=["json"],
            accept_multiple_files=False,
            label_visibility="visible",
        )
        if uploaded is not None and st.button("Charger", type="primary"):
            try:
                state = load_from_upload(uploaded.getvalue())
            except TournamentLoadError as exc:
                st.error(str(exc))
            else:
                app.set_tournament(state)
                app.persist("tournoi_importe")
                st.success(f"Tournoi « {state['name']} » chargé.")
                st.rerun()

    state = app.get_tournament()
    if state is not None:
        st.divider()
        st.subheader("Tournoi en cours")
        st.write(f"**{state['name']}** — {len(state['teams'])} équipe(s)")
        st.caption(
            f"Créé : {state['created_at']} · Dernière mise à jour : {state['updated_at']}"
        )
