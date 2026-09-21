
import streamlit as st
from PIL import Image

from image_processing import convert_to_sketch
from core.animation import generate_draw_animation

st.set_page_config(page_title="SKRIBO", layout="wide")

st.title("✏️ SKRIBO - Whiteboard Generator")
st.write("Premier moteur d'animation Whiteboard.")

uploaded_file = st.file_uploader(
    "Choisir une image",
    type=["png", "jpg", "jpeg"]
)

if uploaded_file:

    original = Image.open(uploaded_file)

    sketch = convert_to_sketch(original)

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Original")
        st.image(original, use_container_width=True)

    with col2:
        st.subheader("Croquis")
        st.image(sketch, use_container_width=True)

    if st.button("🎬 Générer l'animation"):

        with st.spinner("Le crayon dessine..."):

            gif_path = generate_draw_animation(sketch)

        st.success("Animation générée !")

        st.image(gif_path, use_container_width=True)