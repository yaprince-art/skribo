"""Voix off : synthèse gTTS et cache des fichiers audio.

Les fichiers sont stockés dans assets/audio/ et nommés par empreinte du
texte : une même phrase n'est synthétisée qu'une fois.
"""

from __future__ import annotations

import hashlib
from pathlib import Path


from core.paths import AUDIO_CACHE_DIR


AUDIO_DIR = AUDIO_CACHE_DIR
DEFAULT_LANG = "fr"


class VoiceError(Exception):
    """Erreur de synthèse vocale lisible par l'utilisateur."""


def audio_path(text, lang=DEFAULT_LANG):
    """Chemin de cache pour un texte donné."""
    digest = hashlib.sha1(f"{lang}|{text}".encode("utf-8")).hexdigest()[:16]
    return AUDIO_DIR / f"{digest}.mp3"


def synthesize(text, lang=DEFAULT_LANG, force=False):
    """Génère (ou récupère) le MP3 d'un texte. Retourne None si vide."""
    text = str(text or "").strip()

    if not text:
        return None

    path = audio_path(text, lang)

    if path.exists() and not force:
        return path

    try:
        from gtts import gTTS
    except ImportError as exc:
        raise VoiceError(
            "Le module gTTS n'est pas installé : pip install gTTS"
        ) from exc

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".part")

    try:
        gTTS(text=text, lang=lang).save(str(temporary))
        temporary.replace(path)
    except Exception as exc:
        temporary.unlink(missing_ok=True)
        raise VoiceError(
            "Synthèse vocale impossible (connexion Internet requise pour gTTS) : "
            f"{exc}"
        ) from exc

    return path


def audio_duration(path):
    """Durée d'un fichier audio, en secondes."""
    from moviepy import AudioFileClip

    with AudioFileClip(str(path)) as clip:
        return float(clip.duration)


def narration_duration(text, lang=DEFAULT_LANG):
    """Durée de la narration d'une scène (0 si pas de texte)."""
    path = synthesize(text, lang)

    if path is None:
        return 0.0, None

    return audio_duration(path), path


def clear_cache():
    """Supprime tous les MP3 générés."""
    removed = 0

    if AUDIO_DIR.exists():
        for path in AUDIO_DIR.glob("*.mp3"):
            path.unlink(missing_ok=True)
            removed += 1

    return removed
