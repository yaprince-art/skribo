
import time

import streamlit as st

from core.stroke_composer import extract_strokes
from core.live_draw import draw_progress
from image_processing import convert_to_sketch


def play_scene(image, duration=3):

    sketch = convert_to_sketch(image)
    strokes = extract_strokes(sketch)

    frame_placeholder = st.empty()
    progress = st.progress(0)

    for p in range(101):

        frame = draw_progress(
            strokes,
            sketch.width,
            sketch.height,
            p / 100
        )

        frame_placeholder.image(
            frame,
            use_container_width=True
        )

        progress.progress(p)

        time.sleep(duration / 100)

    return True