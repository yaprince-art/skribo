"""Stockage des projets SKRIBO : sauvegarde, chargement, images importées.

Un projet est un fichier JSON lisible dans `projects/`. Les images
importées sont copiées dans `assets/uploads/` et dédoublonnées par
empreinte : importer deux fois la même image ne crée pas deux fichiers.

Ce module ne dépend pas de Streamlit : il servira aussi au futur backend.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from core.paths import (
    AUDIO_IMPORTS_DIR,
    GENERATED_DIR,
    PROJECTS_DIR,
    STATIC_IMAGES,
    UPLOADS_DIR,
)
from core.image_fit import (
    ADAPTATION_MODES,
    DEFAULT_ADAPTATION,
    DEFAULT_BLUR,
    MAX_BLUR,
    MIN_BLUR,
)
from core.hand import (
    DEFAULT_HAND_SIZE,
    DEFAULT_HAND_TONE,
    HAND_SIZES,
    HAND_SIZE_CHOICES,
    HAND_TONES,
)
from core.scenes import STYLES


IMAGES_DIR = STATIC_IMAGES
AUDIO_DIR = AUDIO_IMPORTS_DIR
CURRENT_MARKER = ".current"

SCHEMA_VERSION = 8
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")
AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac", ".opus")
TRANSITIONS = ("cut", "fade", "zoom", "slide")
VIDEO_FORMATS = ("16:9", "9:16")
DEFAULT_FORMAT = "16:9"
DEFAULT_TRANSITION = "cut"
DEFAULT_DURATION = 2.0
MIN_DURATION = 0.5
MAX_DURATION = 600.0
MAX_SCRIPT = 4000


class ProjectError(Exception):
    """Erreur de projet lisible par l'utilisateur."""


# ------------------------------------------------------------------
# Utilitaires
# ------------------------------------------------------------------

def now():
    return datetime.now().isoformat(timespec="seconds")


def slugify(name):
    """« Mon Film d'été » -> « mon-film-d-ete »."""
    normalized = unicodedata.normalize("NFKD", str(name or ""))
    ascii_name = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_name).strip("-").lower()
    return slug or "projet"


def project_path(slug):
    return PROJECTS_DIR / f"{slug}.json"


def marker_path():
    return PROJECTS_DIR / CURRENT_MARKER


def _ensure_dir(path):
    path.mkdir(parents=True, exist_ok=True)
    return path


# ------------------------------------------------------------------
# Validation d'une scène
# ------------------------------------------------------------------

def normalize_scene(scene, scene_id=None):
    """Rend une scène sûre : types corrects, valeurs dans les bornes."""
    if not isinstance(scene, dict):
        raise ProjectError("Une scène doit être un dictionnaire.")

    try:
        duration = float(scene.get("duration", DEFAULT_DURATION))
    except (TypeError, ValueError):
        duration = DEFAULT_DURATION

    duration = min(max(duration, MIN_DURATION), MAX_DURATION)

    style = scene.get("style")
    if style not in STYLES:
        style = STYLES[0]

    # "" = la scène hérite du mode global du Réalisateur.
    adaptation = str(scene.get("adaptation") or "").strip().lower()
    if adaptation not in ADAPTATION_MODES:
        adaptation = ""

    # "" = la scène hérite de la taille de main globale.
    hand_size = str(scene.get("hand_size") or "").strip().lower()
    if hand_size not in HAND_SIZES:
        hand_size = ""

    try:
        number = int(scene.get("id", scene_id or 1))
    except (TypeError, ValueError):
        number = int(scene_id or 1)

    try:
        audio_start = max(0.0, float(scene.get("audio_start") or 0.0))
    except (TypeError, ValueError):
        audio_start = 0.0

    audio_end = scene.get("audio_end")

    if audio_end is not None:
        try:
            audio_end = float(audio_end)
        except (TypeError, ValueError):
            audio_end = None
        else:
            if audio_end <= audio_start:
                audio_end = None

    return {
        "id": number,
        "duration": round(duration, 2),
        "style": style,
        "image": str(scene.get("image") or "").strip(),
        "script": str(scene.get("script") or "").strip()[:MAX_SCRIPT],
        "adaptation": adaptation,
        "hand_size": hand_size,
        "audio": str(scene.get("audio") or "").strip(),
        "audio_start": round(audio_start, 3),
        "audio_end": round(audio_end, 3) if audio_end is not None else None,
    }


def normalize_blur_strength(value):
    """Intensité du flou (0–80), 40 par défaut si la valeur est invalide."""
    try:
        strength = int(round(float(value)))
    except (TypeError, ValueError):
        return DEFAULT_BLUR

    return min(max(strength, MIN_BLUR), MAX_BLUR)


def normalize_voice(voice):
    """Voix off du projet : un fichier importé + ses points de coupe."""
    if not isinstance(voice, dict):
        return {"audio": "", "cuts": []}

    cuts = []

    for value in voice.get("cuts") or []:
        try:
            cut = float(value)
        except (TypeError, ValueError):
            continue

        if cut > 0:
            cuts.append(round(cut, 2))

    return {
        "audio": str(voice.get("audio") or "").strip(),
        "cuts": sorted(set(cuts)),
    }


def normalize_scenes(scenes):
    """Valide une liste de scènes et garantit des identifiants uniques."""
    if not isinstance(scenes, (list, tuple)):
        raise ProjectError("La liste des scènes est invalide.")

    normalized = []
    used = set()

    for index, scene in enumerate(scenes, start=1):
        item = normalize_scene(scene, scene_id=index)

        while item["id"] in used:
            item["id"] += 1

        used.add(item["id"])
        normalized.append(item)

    return normalized


# ------------------------------------------------------------------
# Projets
# ------------------------------------------------------------------

def list_projects():
    """Projets enregistrés, du plus récent au plus ancien."""
    if not PROJECTS_DIR.exists():
        return []

    projects = []

    for path in PROJECTS_DIR.glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue

        projects.append({
            "slug": data.get("slug") or path.stem,
            "name": data.get("name") or path.stem,
            "scenes": len(data.get("scenes") or []),
            "updated_at": data.get("updated_at") or "",
            "path": str(path),
        })

    projects.sort(key=lambda item: item["updated_at"], reverse=True)
    return projects


def save_project(name, scenes, slug=None, transition=DEFAULT_TRANSITION, voice=None,
                 video_format=DEFAULT_FORMAT, mode_adaptation=DEFAULT_ADAPTATION,
                 intensite_flou=DEFAULT_BLUR, hand_size=DEFAULT_HAND_SIZE,
                 hand_tone=DEFAULT_HAND_TONE):
    """Écrit le projet sur disque (écriture atomique)."""
    scenes = normalize_scenes(scenes)

    if not scenes:
        raise ProjectError("Impossible d'enregistrer un projet sans scène.")

    name = str(name or "").strip() or "Mon film"
    slug = slug or slugify(name)

    if transition not in TRANSITIONS:
        transition = DEFAULT_TRANSITION

    if video_format not in VIDEO_FORMATS:
        video_format = DEFAULT_FORMAT

    if mode_adaptation not in ADAPTATION_MODES:
        mode_adaptation = DEFAULT_ADAPTATION

    intensite_flou = normalize_blur_strength(intensite_flou)

    if hand_size not in HAND_SIZE_CHOICES:
        hand_size = DEFAULT_HAND_SIZE

    if hand_tone not in HAND_TONES:
        hand_tone = DEFAULT_HAND_TONE

    _ensure_dir(PROJECTS_DIR)

    data = {
        "version": SCHEMA_VERSION,
        "name": name,
        "slug": slug,
        "updated_at": now(),
        "transition": transition,
        "format": video_format,
        "mode_adaptation": mode_adaptation,
        "intensite_flou": intensite_flou,
        "hand_size": hand_size,
        "hand_tone": hand_tone,
        "voice": normalize_voice(voice),
        "scenes": scenes,
    }

    destination = project_path(slug)
    temporary = destination.with_suffix(".json.tmp")

    try:
        temporary.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        os.replace(temporary, destination)
    except OSError as exc:
        temporary.unlink(missing_ok=True)
        raise ProjectError(f"Impossible d'écrire le projet : {exc}") from exc

    set_current_project(slug)

    return {
        "slug": slug,
        "name": name,
        "updated_at": data["updated_at"],
        "scenes": len(scenes),
        "path": str(destination),
    }


def load_project(slug):
    """Charge un projet par son identifiant."""
    path = project_path(slug)

    if not path.exists():
        raise ProjectError(f"Projet introuvable : {path}")

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ProjectError(f"Projet illisible ({path.name}) : {exc}") from exc
    except OSError as exc:
        raise ProjectError(f"Impossible de lire {path.name} : {exc}") from exc

    scenes = normalize_scenes(data.get("scenes") or [])

    if not scenes:
        raise ProjectError(
            f"Le projet « {data.get('name', slug)} » ne contient aucune scène."
        )

    return {
        "slug": data.get("slug") or slug,
        "name": data.get("name") or slug,
        "updated_at": data.get("updated_at") or "",
        "transition": data.get("transition") or DEFAULT_TRANSITION,
        "format": data.get("format") if data.get("format") in VIDEO_FORMATS else DEFAULT_FORMAT,
        "mode_adaptation": (
            data.get("mode_adaptation")
            if data.get("mode_adaptation") in ADAPTATION_MODES
            else DEFAULT_ADAPTATION
        ),
        "intensite_flou": normalize_blur_strength(data.get("intensite_flou")),
        "hand_size": (
            data.get("hand_size")
            if data.get("hand_size") in HAND_SIZE_CHOICES
            else DEFAULT_HAND_SIZE
        ),
        "hand_tone": (
            data.get("hand_tone")
            if data.get("hand_tone") in HAND_TONES
            else DEFAULT_HAND_TONE
        ),
        "voice": normalize_voice(data.get("voice")),
        "scenes": scenes,
    }


def delete_project(slug):
    """Supprime un projet. Retourne True si un fichier a été supprimé."""
    path = project_path(slug)

    if not path.exists():
        return False

    path.unlink()

    if get_current_project() == slug:
        marker_path().unlink(missing_ok=True)

    return True


def get_current_project():
    """Identifiant du dernier projet ouvert, s'il existe encore."""
    path = marker_path()

    if not path.exists():
        return None

    try:
        slug = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None

    return slug if slug and project_path(slug).exists() else None


def set_current_project(slug):
    _ensure_dir(PROJECTS_DIR)

    try:
        marker_path().write_text(slug, encoding="utf-8")
    except OSError:
        # Le marqueur est un confort, pas une donnée critique.
        pass


def load_last_project():
    """Recharge le dernier projet ouvert, sinon le plus récent."""
    slug = get_current_project()

    if slug:
        try:
            return load_project(slug)
        except ProjectError:
            pass

    for project in list_projects():
        try:
            return load_project(project["slug"])
        except ProjectError:
            continue

    return None


# ------------------------------------------------------------------
# Images
# ------------------------------------------------------------------

def available_images():
    """Images utilisables dans une scène : imports + visuels générés.

    Les assets internes (logo, main, image d'exemple) n'en font pas partie :
    ce ne sont pas des choix de scène.
    """
    images = []

    for folder in (UPLOADS_DIR, GENERATED_DIR):
        if not folder.exists():
            continue

        for path in sorted(folder.iterdir()):
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
                images.append(path.as_posix())

    return images


def store_upload(data, filename):
    """Enregistre une image importée et retourne son chemin relatif."""
    if not data:
        raise ProjectError("Le fichier envoyé est vide.")

    suffix = Path(str(filename or "")).suffix.lower()

    if suffix not in IMAGE_EXTENSIONS:
        raise ProjectError(
            f"Format d'image non pris en charge : {suffix or 'inconnu'}. "
            f"Formats acceptés : {', '.join(IMAGE_EXTENSIONS)}."
        )

    digest = hashlib.sha1(data).hexdigest()[:12]
    _ensure_dir(UPLOADS_DIR)

    # Même contenu déjà importé : on réutilise le fichier (dédoublonnage).
    for existing in UPLOADS_DIR.glob(f"*-{digest}{suffix}"):
        return existing.as_posix()

    legacy = UPLOADS_DIR / f"{digest}{suffix}"

    if legacy.exists():
        return legacy.as_posix()

    # Nom lisible : le nom d'origine (nettoyé) précède l'empreinte.
    stem = slugify(Path(str(filename or "image")).stem) or "image"
    destination = UPLOADS_DIR / f"{stem}-{digest}{suffix}"

    try:
        destination.write_bytes(data)
    except OSError as exc:
        raise ProjectError(f"Impossible d'enregistrer l'image : {exc}") from exc

    return destination.as_posix()


def store_audio(data, filename):
    """Enregistre une voix off importée et retourne son chemin relatif."""
    if not data:
        raise ProjectError("Le fichier audio envoyé est vide.")

    suffix = Path(str(filename or "")).suffix.lower()

    if suffix not in AUDIO_EXTENSIONS:
        raise ProjectError(
            f"Format audio non pris en charge : {suffix or 'inconnu'}. "
            f"Formats acceptés : {', '.join(AUDIO_EXTENSIONS)}."
        )

    digest = hashlib.sha1(data).hexdigest()[:12]
    _ensure_dir(AUDIO_DIR)

    destination = AUDIO_DIR / f"{digest}{suffix}"

    if not destination.exists():
        try:
            destination.write_bytes(data)
        except OSError as exc:
            raise ProjectError(f"Impossible d'enregistrer l'audio : {exc}") from exc

    return destination.as_posix()
