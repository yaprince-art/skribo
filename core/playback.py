"""Séquence d'images d'aperçu, calculée une fois puis réutilisée.

L'aperçu du Director Preview recalculait chaque image à la volée : un film
de démonstration mettait 8,5 fois plus de temps que sa durée. Ici, les
images d'une scène sont calculées une seule fois, encodées en PNG et
gardées en cache : la lecture suivante est instantanée et ne coûte plus
que l'affichage.

Ce module ne dépend pas de Streamlit.
"""

from __future__ import annotations

from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import Image

from core.hand import get_current_tip, hand_size_for, overlay_hand
from core.render import frame_count, painter_for, prepare_scene
from core.text import draw_caption


PREVIEW_SIZE = (960, 960)
DEFAULT_FPS = 24
MAX_CACHED_SCENES = 8
CAPTION_INK = (25, 25, 25)


def _stat_signature(path):
    """Empreinte du fichier : chemin + date de modification."""
    path = Path(path)

    try:
        stat = path.stat()
    except OSError:
        return (str(path), 0.0, 0)

    return (str(path.resolve()), round(stat.st_mtime, 3), stat.st_size)


@lru_cache(maxsize=MAX_CACHED_SCENES)
def _render_frames(
    image_path,
    signature,
    size,
    fps,
    duration,
    with_hand,
    thickness,
    style,
    caption
):
    """Calcule et encode toutes les images d'une scène (mise en cache)."""
    sketch, strokes = prepare_scene(image_path, size)

    painter = painter_for(
        strokes,
        sketch.width,
        sketch.height,
        style=style,
        thickness=thickness
    )

    hand_size = hand_size_for(sketch.width, sketch.height)
    count = frame_count(duration, fps)

    frames = []

    for index in range(count):
        progress = (index + 1) / count

        image = painter.image(progress)

        if with_hand:
            image = overlay_hand(
                image,
                get_current_tip(strokes, progress),
                size=hand_size
            ).convert("RGB")

        if caption:
            image = draw_caption(image, caption, ink=CAPTION_INK)

        buffer = BytesIO()
        image.save(buffer, format="PNG", compress_level=1)
        frames.append(buffer.getvalue())

    return tuple(frames)


def get_frames(
    image_path,
    duration,
    size=PREVIEW_SIZE,
    fps=DEFAULT_FPS,
    with_hand=True,
    thickness=2,
    style="Whiteboard",
    caption=""
):
    """Images d'une scène, encodées en PNG et mises en cache."""
    signature = _stat_signature(image_path)

    return _render_frames(
        signature[0],
        signature,
        size,
        fps,
        float(duration),
        with_hand,
        thickness,
        style,
        str(caption or "")
    )


def clear_cache():
    """Vide le cache (après modification d'une image ou d'un réglage)."""
    _render_frames.cache_clear()


def cache_info():
    return _render_frames.cache_info()
