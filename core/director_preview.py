
import time
from pathlib import Path

import streamlit as st
from PIL import Image

from core.live_draw import draw_progress
from core.stroke_composer import extract_strokes
from image_processing import convert_to_sketch


HAND_PATH = Path("assets/images/hand.png")


def get_current_tip(strokes, progress):
    """
    Retourne la position actuelle de la pointe du marqueur
    en parcourant progressivement tous les points des contours.
    """
    total_points = sum(len(s["points"]) for s in strokes)

    if total_points == 0:
        return (0, 0)

    target = int(progress * (total_points - 1))

    count = 0

    for stroke in strokes:
        pts = stroke["points"]

        if count + len(pts) > target:
            return tuple(map(int, pts[target - count]))

        count += len(pts)

    last = strokes[-1]["points"][-1]
    return tuple(map(int, last))


def overlay_hand(frame, position):
    """
    Colle la main sur l'image en gardant la transparence.
    """
    if not HAND_PATH.exists():
        return frame

    hand = Image.open(HAND_PATH).convert("RGBA")
    hand = hand.resize((160, 160))

    frame = frame.convert("RGBA")

    x, y = position

    offset = (
        int(x - hand.width * 0.18),
        int(y - hand.height * 0.12)
    )

    frame.alpha_composite(hand, dest=offset)

    return frame


def play_scene(image, duration=3):
    sketch = convert_to_sketch(image)
    strokes = extract_strokes(sketch)

    frame_placeholder = st.empty()
    progress_bar = st.progress(0)

    for p in range(101):

        progress = p / 100

        frame = draw_progress(
            strokes,
            sketch.width,
            sketch.height,
            progress
        )

        tip = get_current_tip(strokes, progress)

        frame = overlay_hand(frame, tip)

        frame_placeholder.image(
            frame,
            use_container_width=True
        )

        progress_bar.progress(p)

        time.sleep(duration / 100)

    return True