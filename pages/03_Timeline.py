
import time

import streamlit as st
from PIL import Image

from core.timeline import Scene, Timeline
from core.stroke_composer import extract_strokes
from core.live_draw import draw_progress
from image_processing import convert_to_sketch

st.set_page_config(page_title="Timeline", page_icon="🎬")

st.title("🎬 Timeline SKRIBO")

if "timeline" not in st.session_state:
    st.session_state.timeline = Timeline()

uploaded = st.file_uploader(
    "Image de la scène",
    type=["png", "jpg", "jpeg"]
)

title = st.text_input("Titre de la scène")

duration = st.slider(
    "Durée (secondes)",
    1,
    10,
    3
)

style = st.selectbox(
    "Style",
    [
        "whiteboard",
        "whiteboard_color",
        "story",
        "mixte"
    ]
)

if st.button("Ajouter la scène") and uploaded:

    scene = Scene(
        title=title or f"Scène {len(st.session_state.timeline.scenes)+1}",
        image=Image.open(uploaded),
        style=style,
        duration=duration
    )

    st.session_state.timeline.add_scene(scene)

st.divider()

st.subheader("Timeline")

for i, scene in enumerate(st.session_state.timeline.scenes):

    st.write(f"🎬 {i+1}. {scene.title}")
    st.caption(f"{scene.style} — {scene.duration}s")

st.metric(
    "Durée totale",
    f"{st.session_state.timeline.total_duration()} s"
)

st.divider()

st.subheader("▶ Lire le projet")

if st.button("▶ Lancer la timeline"):

    image_placeholder = st.empty()
    info_placeholder = st.empty()
    progress = st.progress(0)

    total = len(st.session_state.timeline.scenes)

    for index, scene in enumerate(st.session_state.timeline.scenes):

        info_placeholder.write(
            f"Lecture : {scene.title}"
        )

        sketch = convert_to_sketch(scene.image)

        strokes = extract_strokes(sketch)

        for p in range(101):

            frame = draw_progress(
                strokes,
                sketch.width,
                sketch.height,
                p/100
            )

            image_placeholder.image(
                frame,
                use_container_width=True
            )

            progress.progress(
                int(((index + p/100) / total) * 100)
            )

            time.sleep(scene.duration / 100)

    info_placeholder.success(
        "🎉 Projet terminé !"
    )