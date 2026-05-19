"""Vue d'une manche de phase 1 : affiche les poules, saisit les scores,
valide la manche puis prépare la suivante (ou le tableau final)."""

from __future__ import annotations

import streamlit as st

from src.bracket import build_bracket
from src.exports import export_pools_csv
from src.models import (
    NB_MANCHES_PHASE_1,
    STEP_BRACKET,
    Tournament,
    ensure_manche,
    get_manche,
    parse_phase1_step,
    phase1_step,
    team_name,
)
from src.pools import generate_initial_pools, reseed_pools
from src.ranking import compute_pool_standings, ranked_team_ids


def _all_scores_set(manche) -> bool:
    for pool in manche["pools"]:
        for tid in pool["team_ids"]:
            if pool["scores"].get(tid) is None:
                return False
    return True


def _ensure_manche_pools(state: Tournament, manche_index: int) -> None:
    """S'assure qu'une manche existe (la crée à la volée si besoin).

    - Manche 1 : poules issues du tri par niveau.
    - Manches >= 2 : poules issues du classement général après la manche
      précédente validée.
    """
    if get_manche(state, manche_index) is not None:
        return
    if manche_index == 1:
        pools = generate_initial_pools(state["teams"], manche_index=1)
    else:
        prev = get_manche(state, manche_index - 1)
        if prev is None or not prev.get("validated"):
            st.error(
                f"La manche {manche_index - 1} doit être validée avant de générer "
                f"la manche {manche_index}."
            )
            return
        pools = reseed_pools(state["teams"], ranked_team_ids(state), manche_index)
    ensure_manche(state, manche_index, pools)


def render(manche_index: int) -> None:
    import app

    state = app.get_tournament()
    if state is None:
        st.warning("Créez ou importez un tournoi d'abord (Accueil).")
        return
    if not state["teams"]:
        st.warning("Saisissez d'abord les équipes (onglet Équipes).")
        return

    _ensure_manche_pools(state, manche_index)
    manche = get_manche(state, manche_index)
    if manche is None:
        return

    st.title(f"Phase 1 — Manche {manche_index}")
    if manche.get("validated"):
        st.success("Manche validée. Les scores ne sont plus modifiables.")
    else:
        st.caption(
            "Saisis le score brut obtenu par chaque équipe dans sa poule. Le "
            "classement de poule et les pénalités sont calculés automatiquement."
        )

    is_locked = bool(manche.get("validated"))

    pool_cols = st.columns(min(len(manche["pools"]), 3) or 1)
    for idx, pool in enumerate(manche["pools"]):
        with pool_cols[idx % len(pool_cols)]:
            with st.container(border=True):
                st.subheader(f"Poule {idx + 1}")
                for tid in pool["team_ids"]:
                    team_label = team_name(state, tid)
                    school = next(
                        (t["school"] for t in state["teams"] if t["id"] == tid),
                        "",
                    )
                    label = f"{team_label}"
                    if school:
                        label += f"  · _{school}_"
                    value = pool["scores"].get(tid)
                    new_value = st.number_input(
                        label,
                        min_value=0,
                        max_value=200,
                        step=1,
                        value=int(value) if value is not None else 0,
                        key=f"score_m{manche_index}_{pool['id']}_{tid}",
                        disabled=is_locked,
                    )
                    if not is_locked:
                        pool["scores"][tid] = int(new_value)

                standings = compute_pool_standings(pool, state)
                if standings and any(
                    pool["scores"].get(tid) is not None for tid in pool["team_ids"]
                ):
                    st.caption("Classement provisoire de la poule :")
                    for s in standings:
                        st.write(
                            f"{s['rank']}. {team_name(state, s['team_id'])} — "
                            f"{s['score']} pts (pénalité {s['penalty']})"
                        )

    st.divider()

    can_validate = not is_locked and _all_scores_set(manche)
    col_save, col_validate, col_export = st.columns([1, 1, 1])

    with col_save:
        if st.button(
            "Enregistrer les scores",
            disabled=is_locked,
            width="stretch",
        ):
            app.persist(f"scores_manche_{manche_index}")
            st.success("Scores enregistrés.")

    with col_validate:
        if st.button(
            "Valider la manche",
            type="primary",
            disabled=not can_validate,
            help=(
                "Renseigne tous les scores avant de valider."
                if not can_validate and not is_locked
                else None
            ),
            width="stretch",
        ):
            manche["validated"] = True
            event_label = f"validation_manche_{manche_index}"

            if manche_index < NB_MANCHES_PHASE_1:
                next_pools = reseed_pools(
                    state["teams"], ranked_team_ids(state), manche_index + 1
                )
                ensure_manche(state, manche_index + 1, next_pools)
                state["current_step"] = phase1_step(manche_index + 1)
                app.persist(event_label)
                app.navigate_to(f"Phase 1 — Manche {manche_index + 1}")
            else:
                seeded = ranked_team_ids(state)
                state["bracket"] = build_bracket(seeded)
                state["current_step"] = STEP_BRACKET
                app.persist(event_label)
                app.navigate_to("Tableau final")
            st.rerun()

    with col_export:
        st.download_button(
            "Exporter les poules (CSV)",
            data=export_pools_csv(state, manche_index),
            file_name=f"poules_manche_{manche_index}.csv",
            mime="text/csv",
            width="stretch",
        )
