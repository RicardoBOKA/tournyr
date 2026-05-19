"""Application Streamlit — gestion d'un tournoi de beach-volley.

Point d'entrée. Tout l'état du tournoi vit dans `st.session_state["tournament"]`.
Voir `src/` pour la logique métier (totalement indépendante de Streamlit).
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from src.models import (
    NB_MANCHES_PHASE_1,
    STEP_BRACKET,
    STEP_DONE,
    STEP_HOME,
    STEP_TEAMS,
    Tournament,
    parse_phase1_step,
    phase1_step,
)
from src.storage import (
    TournamentLoadError,
    default_base_dir,
    save_tournament,
    serialize_to_bytes,
)
from views import bracket_view, home, pools_view, ranking_view, teams as teams_view

PAGE_TITLE = "Tournoi Beach"
TOURNAMENTS_ROOT = "tournaments"


def _init_session_state() -> None:
    st.session_state.setdefault("tournament", None)
    st.session_state.setdefault("base_dir", None)
    st.session_state.setdefault("last_save_event", None)
    st.session_state.setdefault("save_errors", [])
    st.session_state.setdefault("nav_override", None)


def get_tournament() -> Tournament | None:
    return st.session_state.get("tournament")


def set_tournament(state: Tournament, *, base_dir: Path | None = None) -> None:
    st.session_state["tournament"] = state
    if base_dir is not None:
        st.session_state["base_dir"] = str(base_dir)
    elif st.session_state.get("base_dir") is None:
        candidate = default_base_dir(state["slug"], root=TOURNAMENTS_ROOT)
        st.session_state["base_dir"] = str(candidate)


def persist(event_label: str) -> None:
    """Sauvegarde après une action importante.

    - Met à jour `updated_at`.
    - Tente une écriture atomique sur disque (silencieuse en cas d'échec :
      sur Streamlit Cloud, le filesystem est éphémère).
    - Garde une trace de l'événement pour l'indicateur de la sidebar.
    """
    state = get_tournament()
    if state is None:
        return
    st.session_state["last_save_event"] = event_label
    base_dir = st.session_state.get("base_dir")
    if not base_dir:
        return
    try:
        save_tournament(state, base_dir, event_label)
    except Exception as exc:  # On n'interrompt pas l'utilisateur : on remonte juste un avertissement.
        st.session_state["save_errors"].append(f"{event_label}: {exc}")


def _step_label(state: Tournament) -> str:
    step = state["current_step"]
    if step == STEP_HOME:
        return "Accueil"
    if step == STEP_TEAMS:
        return "Saisie des équipes"
    if step == STEP_BRACKET:
        return "Tableau final"
    if step == STEP_DONE:
        return "Terminé"
    idx = parse_phase1_step(step)
    if idx is not None:
        return f"Phase 1 — Manche {idx}"
    return step


def _navigation_options(state: Tournament | None) -> list[tuple[str, str]]:
    """Renvoie la liste (label, key) des sections accessibles."""
    options: list[tuple[str, str]] = [("Accueil", "home"), ("Équipes", "teams")]
    if state is None:
        return options
    manches_validated = sum(1 for m in state["phase1"]["manches"] if m.get("validated"))
    pools_created = len(state["phase1"]["manches"])
    visible_manches = max(pools_created, manches_validated + 1 if pools_created else 0)
    for i in range(1, min(NB_MANCHES_PHASE_1, max(visible_manches, 1)) + 1):
        if i <= max(visible_manches, 1) and pools_created >= i:
            options.append((f"Phase 1 — Manche {i}", phase1_step(i)))
    options.append(("Classement général", "ranking"))
    if state.get("bracket"):
        options.append(("Tableau final", STEP_BRACKET))
    return options


def _render_sidebar() -> str:
    state = get_tournament()
    with st.sidebar:
        st.header("Tournoi Beach")
        if state is not None:
            st.write(f"**{state['name']}**")
            st.caption(f"Étape : {_step_label(state)}")
        else:
            st.caption("Aucun tournoi chargé")

        st.divider()
        st.subheader("Navigation")
        options = _navigation_options(state)
        labels = [label for label, _ in options]
        key_by_label = {label: key for label, key in options}

        default_label = labels[0]
        if state is not None:
            step = state["current_step"]
            for label, key in options:
                if key == step:
                    default_label = label
                    break

        # `st.radio` est stateful via sa `key`. On pilote uniquement via
        # session_state pour éviter le conflit avec `index`.
        override = st.session_state.pop("nav_override", None)
        if override and override in labels:
            st.session_state["nav_radio"] = override
        elif "nav_radio" not in st.session_state:
            st.session_state["nav_radio"] = default_label
        elif st.session_state["nav_radio"] not in labels:
            st.session_state["nav_radio"] = default_label

        choice = st.radio(
            "Aller à",
            labels,
            label_visibility="collapsed",
            key="nav_radio",
        )
        active = key_by_label[choice]

        st.divider()
        st.subheader("Sauvegarde")
        if state is not None:
            st.download_button(
                "Télécharger tournament.json",
                data=serialize_to_bytes(state),
                file_name=f"tournament_{state['slug']}.json",
                mime="application/json",
                width="stretch",
            )
            last_event = st.session_state.get("last_save_event")
            base_dir = st.session_state.get("base_dir")
            if last_event:
                st.caption(f"Dernière action : `{last_event}`")
            if base_dir:
                st.caption(f"Dossier local : `{base_dir}`")
            if st.session_state.get("save_errors"):
                with st.expander("Avertissements de sauvegarde"):
                    for err in st.session_state["save_errors"][-5:]:
                        st.warning(err)
        else:
            st.info("Créez ou importez un tournoi depuis l'Accueil.")

    return active


def navigate_to(label: str) -> None:
    """Force la sélection d'un onglet à la prochaine exécution."""
    st.session_state["nav_override"] = label


def _route(active: str) -> None:
    state = get_tournament()
    if active == "home" or state is None:
        home.render()
        return
    if active == "teams":
        teams_view.render()
        return
    if active == "ranking":
        ranking_view.render()
        return
    if active == STEP_BRACKET:
        bracket_view.render()
        return
    manche_idx = parse_phase1_step(active)
    if manche_idx is not None:
        pools_view.render(manche_idx)
        return
    st.error(f"Section inconnue : {active}")


def main() -> None:
    st.set_page_config(page_title=PAGE_TITLE, page_icon=None, layout="wide")
    _init_session_state()
    active = _render_sidebar()
    _route(active)


if __name__ == "__main__":
    main()
