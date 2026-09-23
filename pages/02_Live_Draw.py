
import time
import streamlit as st
from PIL import Image

from image_processing import convert_to_sketch
from core.stroke_composer import extract_strokes
from core.live_draw import draw_progress

st.set_page_config(page_title="Live Draw", page_icon="✏️")

st.title("✏️ Live Stroke Engine")

uploaded = st.file_uploader(
    "Choisir une image",
    type=["png", "jpg", "jpeg"]
)

if uploaded:

    original = Image.open(uploaded)
    sketch = convert_to_sketch(original)
    strokes = extract_strokes(sketch)

    st.subheader("Mode Manuel")

    progress = st.slider(
        "Progression",
        0,
        100,
        30,
        key="manual_slider"
    )

    manual = draw_progress(
        strokes,
        sketch.width,
        sketch.height,
        progress / 100
    )

    st.image(manual, use_container_width=True)

    st.divider()

    st.subheader("▶ Lecture automatique")

    if st.button("▶ Dessiner automatiquement"):

        image_placeholder = st.empty()
        progress_bar = st.progress(0)
        status = st.empty()

        for p in range(101):

            frame = draw_progress(
                strokes,
                sketch.width,
                sketch.height,
                p / 100
            )

            image_placeholder.image(frame, use_container_width=True)
            progress_bar.progress(p)
            status.write(f"Dessin : {p}%")

            time.sleep(0.03)

        status.success("🎉 Dessin terminé !")