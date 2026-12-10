"""Emplacements des données SKRIBO.

Deux familles de fichiers, volontairement séparées :

* les **assets statiques** (logo, main, image d'exemple) voyagent avec le
  code et restent relatifs au projet ;
* les **données utilisateur** (projets, imports, visuels, audio, exports)
  peuvent vivre ailleurs, grâce à la variable d'environnement
  `SKRIBO_DATA_DIR` — un disque persistant en production.

Sans variable, tout reste relatif au dossier courant : le comportement
local et les tests sont inchangés.
"""

from __future__ import annotations

import os
from pathlib import Path


ENV_VAR = "SKRIBO_DATA_DIR"

# Assets livrés avec le code (jamais sur le disque de données).
STATIC_IMAGES = Path("assets/images")


def data_root():
    """Racine des données utilisateur (`.` par défaut)."""
    raw = os.environ.get(ENV_VAR, "").strip()

    return Path(raw) if raw else Path(".")


def data_path(*parts):
    """Chemin de données résolu à l'import."""
    return data_root().joinpath(*parts)


PROJECTS_DIR = data_path("projects")
UPLOADS_DIR = data_path("assets/uploads")
GENERATED_DIR = data_path("assets/generated")
AUDIO_CACHE_DIR = data_path("assets/audio")
AUDIO_IMPORTS_DIR = data_path("assets/audio/imports")
OUTPUT_DIR = data_path("output")
TEMP_DIR = data_path("temp")


def describe():
    """Résumé lisible, affiché dans l'interface."""
    root = data_root()

    return {
        "racine": str(root.resolve() if root else root),
        "persistant": bool(os.environ.get(ENV_VAR, "").strip()),
    }
