"""Lecture d'une scène dans le Director Preview.

Les images ne sont plus recalculées à chaque frame : elles viennent du
cache de `core/playback.py`. La durée de la scène est respectée même si
l'affichage prend un peu de retard, et la vitesse de lecture est réglable.
"""

import time
from pathlib import Path

import streamlit as st

from core.hand import get_current_tip, overlay_hand
from core.playback import DEFAULT_FPS, get_frames


# Ré-exportés pour compatibilité avec les anciens imports
# (`from core.director_preview import overlay_hand`).
__all__ = ["play_scene", "get_current_tip", "overlay_hand"]


def _resolve_path(image):
    """Retrouve le chemin du fichier derrière une image PIL."""
    if isinstance(image, (str, Path)):
        return str(image)

    filename = getattr(image, "filename", None)

    if filename:
        return str(filename)

    raise TypeError(
        "play_scene attend un chemin d'image ou une image ouverte depuis un fichier."
    )


def play_scene(
    image,
    duration=3,
    fps=DEFAULT_FPS,
    with_hand=True,
    speed=1.0,
    style="Whiteboard",
    caption=""
):
    """Joue une scène image par image dans le navigateur."""
    with st.spinner("Préparation de l'animation…"):
        frames = get_frames(
            _resolve_path(image),
            duration,
            fps=fps,
            with_hand=with_hand,
            style=style,
            caption=caption
        )

    frame_placeholder = st.empty()
    progress_bar = st.progress(0)

    count = len(frames)
    speed = max(float(speed), 0.1)
    frame_duration = float(duration) / speed / count
    started = time.perf_counter()

    for index, frame in enumerate(frames):
        frame_placeholder.image(frame, width="stretch")
        progress_bar.progress(int((index + 1) / count * 100))

        # On vise l'heure de fin de cette image : si l'affichage a pris du
        # retard, on ne dort pas (et on ne cumule pas le retard).
        target = started + (index + 1) * frame_duration
        remaining = target - time.perf_counter()

        if remaining > 0:
            time.sleep(remaining)

    return True
