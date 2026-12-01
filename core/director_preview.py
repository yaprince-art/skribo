import time

import streamlit as st

from core.hand import get_current_tip, overlay_hand
from core.live_draw import draw_progress
from core.stroke_composer import extract_strokes
from image_processing import convert_to_sketch


# Ré-exporté pour compatibilité avec les anciens imports
# (`from core.director_preview import overlay_hand`).
__all__ = ["play_scene", "get_current_tip", "overlay_hand"]


def draw_frame(strokes, width, height, progress, hand=True):
    """Construit une image de l'animation à un instant donné."""
    frame = draw_progress(strokes, width, height, progress)

    if hand:
        frame = overlay_hand(frame, get_current_tip(strokes, progress))

    return frame


def play_scene(image, duration=3):
    sketch = convert_to_sketch(image)
    strokes = extract_strokes(sketch)

    frame_placeholder = st.empty()
    progress_bar = st.progress(0)

    for p in range(101):

        progress = p / 100

        frame = draw_frame(strokes, sketch.width, sketch.height, progress)

        frame_placeholder.image(
            frame,
            width="stretch"
        )

        progress_bar.progress(p)

        time.sleep(duration / 100)

    return True
