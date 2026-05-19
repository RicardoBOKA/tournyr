"""Vue du tableau final à élimination directe."""

from __future__ import annotations

import streamlit as st

from src.bracket import (
    build_bracket,
    get_semifinalists,
    is_phase_complete,
    record_match_result,
    set_match_winner,
)
from src.exports import export_bracket_csv
from src.models import (
    NB_MANCHES_PHASE_1,
    STEP_BRACKET,
    STEP_DONE,
    team_name,
)
from src.ranking import ranked_team_ids


def _ensure_bracket(state) -> bool:
    """Construit le bracket si toutes les manches sont validées et qu'il
    n'existe pas encore. Renvoie True si le bracket est utilisable.
    """
    validated = sum(1 for m in state["phase1"]["manches"] if m.get("validated"))
    if state.get("bracket") is None:
        if validated < NB_MANCHES_PHASE_1:
            st.info(
                f"Le tableau final sera disponible après les {NB_MANCHES_PHASE_1} "
                f"manches de phase 1 ({validated}/{NB_MANCHES_PHASE_1} validée(s))."
            )
            return False
        seeded = ranked_team_ids(state)
        state["bracket"] = build_bracket(seeded)
        state["current_step"] = STEP_BRACKET
        import app

        app.persist("tableau_final_genere")
    return True


def _render_match(state, round_obj, match):
    import app

    match_id = match["id"]
    t1 = match["team1"]
    t2 = match["team2"]
    name1 = team_name(state, t1)
    name2 = team_name(state, t2)
    winner = match["winner"]

    with st.container(border=True):
        st.markdown(f"**{name1}**  vs  **{name2}**")

        if match["bye"]:
            if winner:
                st.caption(f"Bye → {team_name(state, winner)} se qualifie automatiquement.")
            else:
                st.caption("Bye (aucun joueur de ce côté).")
            return

        if t1 is None or t2 is None:
            st.caption("En attente du résultat du match précédent.")
            return

        col1, col2 = st.columns(2)
        with col1:
            score1 = st.number_input(
                f"Score {name1}",
                min_value=0,
                max_value=200,
                step=1,
                value=int(match["score1"]) if match["score1"] is not None else 0,
                key=f"{match_id}_s1",
            )
        with col2:
            score2 = st.number_input(
                f"Score {name2}",
                min_value=0,
                max_value=200,
                step=1,
                value=int(match["score2"]) if match["score2"] is not None else 0,
                key=f"{match_id}_s2",
            )

        col_a, col_b, col_c = st.columns(3)
        with col_a:
            if st.button(
                "Enregistrer le score",
                key=f"{match_id}_save_score",
                width="stretch",
            ):
                try:
                    record_match_result(state["bracket"], match_id, int(score1), int(score2))
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    app.persist(f"match_{match_id}")
                    st.rerun()
        with col_b:
            if st.button(
                f"Victoire {name1}",
                key=f"{match_id}_win1",
                width="stretch",
                disabled=t1 is None,
            ):
                set_match_winner(state["bracket"], match_id, t1)
                app.persist(f"match_{match_id}_winner")
                st.rerun()
        with col_c:
            if st.button(
                f"Victoire {name2}",
                key=f"{match_id}_win2",
                width="stretch",
                disabled=t2 is None,
            ):
                set_match_winner(state["bracket"], match_id, t2)
                app.persist(f"match_{match_id}_winner")
                st.rerun()

        if winner:
            st.success(f"Gagnant : {team_name(state, winner)}")


def render() -> None:
    import app

    state = app.get_tournament()
    if state is None:
        st.warning("Créez ou importez un tournoi d'abord (Accueil).")
        return

    if not _ensure_bracket(state):
        return

    bracket = state["bracket"]
    st.title("Tableau final")
    st.caption(
        f"Bracket à élimination directe ({bracket['size']} places). Les "
        f"meilleurs seeds reçoivent un bye au premier tour."
    )

    semis = get_semifinalists(bracket)
    if is_phase_complete(bracket) and len(semis) == 4:
        state["current_step"] = STEP_DONE
        st.success("Les quatre demi-finalistes sont connus :")
        for i, tid in enumerate(semis, 1):
            st.write(f"**{i}.** {team_name(state, tid)}")
        app.persist("demi_finalistes_identifies")
    else:
        if semis:
            st.info(
                f"Qualifié(s) pour les demi-finales pour l'instant : "
                f"{', '.join(team_name(state, t) for t in semis)}"
            )

    for round_obj in bracket["rounds"]:
        st.subheader(round_obj["name"])
        cols = st.columns(2)
        for i, m in enumerate(round_obj["matches"]):
            with cols[i % 2]:
                _render_match(state, round_obj, m)

    st.divider()
    st.download_button(
        "Exporter le tableau (CSV)",
        data=export_bracket_csv(state),
        file_name=f"tableau_{state['slug']}.csv",
        mime="text/csv",
    )
