
import time
import streamlit as st
from PIL import Image

from image_processing import convert_to_sketch
from core.stroke_composer import (
    extract_strokes,
    visualize_strokes,
)

st.set_page_config(page_title="Stroke Lab", page_icon="🧪")

st.title("🧪 Laboratoire SKRIBO")

st.write("Cette page permet d'observer comment le moteur détecte les contours avant de les animer.")


uploaded = st.file_uploader(
    "Choisir une image",
    type=["png", "jpg", "jpeg"]
)

if uploaded:

    original = Image.open(uploaded)
    sketch = convert_to_sketch(original)

    start = time.perf_counter()
    strokes = extract_strokes(sketch)
    duration = (time.perf_counter() - start) * 1000

    preview = visualize_strokes(sketch, strokes)

    st.subheader("Contours détectés")
    st.image(preview, use_container_width=True)

    col1, col2 = st.columns(2)
    col1.metric("Contours", len(strokes))
    col2.metric("Analyse", f"{duration:.1f} ms")

    priority_icons = {
        1: "⭐",
        2: "🟡",
        3: "🔵",
        4: "⚪"
    }

    st.subheader("Les 10 plus grands contours")

    for i, stroke in enumerate(strokes[:10], start=1):

        icon = priority_icons.get(stroke["priority"], "•")

        st.write(
            f"{i}. {icon} Priorité {stroke['priority']} — Longueur : {stroke['length']:.1f}"
        )