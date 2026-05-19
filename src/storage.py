"""Persistance robuste du tournoi.

- `save_tournament` : écriture atomique de `tournament.json` + backup horodaté.
- `load_tournament` : lecture + validation minimale du schéma.
- `serialize_to_bytes` / `deserialize_from_bytes` : pour les boutons Streamlit
  (download/upload) qui n'ont pas besoin du système de fichiers.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import SCHEMA_VERSION, Tournament, _now_iso

TOURNAMENT_FILENAME = "tournament.json"
BACKUPS_DIRNAME = "backups"


class TournamentLoadError(Exception):
    """Lecture/validation impossible d'un `tournament.json`."""


def serialize_to_bytes(state: Tournament) -> bytes:
    """JSON UTF-8 indenté, stable pour les diffs."""
    return json.dumps(state, ensure_ascii=False, indent=2, sort_keys=False).encode(
        "utf-8"
    )


def deserialize_from_bytes(data: bytes) -> Tournament:
    try:
        parsed = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TournamentLoadError(f"JSON invalide : {exc}") from exc
    _validate_schema(parsed)
    return parsed  # type: ignore[return-value]


def _validate_schema(data: Any) -> None:
    if not isinstance(data, dict):
        raise TournamentLoadError("Le fichier doit contenir un objet JSON.")
    required = {"version", "name", "teams", "phase1", "current_step"}
    missing = required - data.keys()
    if missing:
        raise TournamentLoadError(
            f"Champs requis manquants : {', '.join(sorted(missing))}"
        )
    if data["version"] != SCHEMA_VERSION:
        raise TournamentLoadError(
            f"Version de schéma incompatible : {data['version']} (attendu {SCHEMA_VERSION})."
        )
    if not isinstance(data["teams"], list):
        raise TournamentLoadError("`teams` doit être une liste.")
    if not isinstance(data["phase1"], dict) or "manches" not in data["phase1"]:
        raise TournamentLoadError("`phase1` mal formé.")


def tournament_path(base_dir: str | os.PathLike[str]) -> Path:
    return Path(base_dir) / TOURNAMENT_FILENAME


def backups_dir(base_dir: str | os.PathLike[str]) -> Path:
    return Path(base_dir) / BACKUPS_DIRNAME


def load_tournament(path: str | os.PathLike[str]) -> Tournament:
    p = Path(path)
    if not p.exists():
        raise TournamentLoadError(f"Fichier introuvable : {p}")
    return deserialize_from_bytes(p.read_bytes())


def _safe_event_label(label: str) -> str:
    cleaned = "".join(c if (c.isalnum() or c in "._-") else "_" for c in label.strip())
    return cleaned or "save"


def _backup_existing(base_path: Path, event_label: str) -> Path | None:
    """Copie `tournament.json` vers `backups/backup_<timestamp>_<label>.json`."""
    current = tournament_path(base_path)
    if not current.exists():
        return None
    backups = backups_dir(base_path)
    backups.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    dest = backups / f"backup_{ts}_{_safe_event_label(event_label)}.json"
    shutil.copy2(current, dest)
    return dest


def _atomic_write_bytes(target: Path, data: bytes) -> None:
    """Écriture atomique : tmp dans le même dossier puis `os.replace`."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(
        prefix=".tournament_", suffix=".json.tmp", dir=str(target.parent)
    )
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        os.replace(tmp_path, target)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def save_tournament(
    state: Tournament,
    base_dir: str | os.PathLike[str],
    event_label: str = "save",
) -> Path:
    """Sauvegarde robuste : backup + écriture atomique de `tournament.json`.

    Renvoie le chemin du `tournament.json` écrit. Met à jour `updated_at`
    sur l'objet `state` en place.
    """
    base_path = Path(base_dir)
    base_path.mkdir(parents=True, exist_ok=True)

    state["updated_at"] = _now_iso()

    _backup_existing(base_path, event_label)
    target = tournament_path(base_path)
    _atomic_write_bytes(target, serialize_to_bytes(state))
    return target


def load_from_upload(uploaded_bytes: bytes) -> Tournament:
    """Helper pour `st.file_uploader`."""
    return deserialize_from_bytes(uploaded_bytes)


def to_download_buffer(state: Tournament) -> io.BytesIO:
    """`BytesIO` prêt pour `st.download_button`."""
    return io.BytesIO(serialize_to_bytes(state))


def default_base_dir(slug: str, root: str | os.PathLike[str] = "tournaments") -> Path:
    return Path(root) / slug
