"""Laboratoire Live Draw : peinture progressive des traits.

La peinture est incrémentale (core/render.py) : chaque image ne dessine
que les nouveaux segments, au lieu de tout redessiner.
"""

import time

import streamlit as st
from PIL import Image

from core.hand import get_current_tip, hand_size_for, overlay_hand
from core.render import StrokePainter, prepare_scene


PREVIEW_SIZE = (960, 960)
FRAMES = 101

st.set_page_config(page_title="Live Draw", page_icon="✏️")

st.title("✏️ Live Stroke Engine")

uploaded = st.file_uploader(
    "Choisir une image",
    type=["png", "jpg", "jpeg"]
)

if uploaded:

    original = Image.open(uploaded).convert("RGB")

    sketch, strokes = prepare_scene(original, PREVIEW_SIZE)

    hand_size = hand_size_for(sketch.width, sketch.height)

    st.subheader("Mode Manuel")

    progress = st.slider(
        "Progression",
        0,
        100,
        30,
        key="manual_slider"
    )

    manual = StrokePainter(
        strokes,
        sketch.width,
        sketch.height
    ).image(progress / 100)

    manual = overlay_hand(
        manual,
        get_current_tip(strokes, progress / 100),
        size=hand_size
    ).convert("RGB")

    st.image(manual, width="stretch")

    st.divider()

    st.subheader("▶ Lecture automatique")

    if st.button("▶ Dessiner automatiquement"):

        painter = StrokePainter(
            strokes,
            sketch.width,
            sketch.height
        )

        image_placeholder = st.empty()
        progress_bar = st.progress(0)
        status = st.empty()

        for p in range(1, FRAMES + 1):

            frame = painter.image(p / FRAMES)

            frame = overlay_hand(
                frame,
                get_current_tip(strokes, p / FRAMES),
                size=hand_size
            ).convert("RGB")

            image_placeholder.image(frame, width="stretch")
            progress_bar.progress(int(p / FRAMES * 100))
            status.write(f"Dessin : {int(p / FRAMES * 100)}%")

            time.sleep(0.03)

        status.success("🎉 Dessin terminé !")
