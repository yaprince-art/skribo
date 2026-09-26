
from pathlib import Path
from PIL import Image

import streamlit as st

from core.director_preview import play_scene

st.set_page_config(
    page_title="SKRIBO Studio",
    page_icon="✏️",
    layout="wide"
)

logo = Path("assets/images/logo.png")

# En-tête
col1, col2 = st.columns([1, 5])

with col1:
    if logo.exists():
        st.image(str(logo), width=80)

with col2:
    st.title("SKRIBO Studio")
    st.caption("Un trait. Une scène. Une histoire.")

st.divider()

# Deux colonnes principales
left, right = st.columns([2, 3])

# Colonne gauche
with left:
    st.subheader("🎬 Projet")

    st.metric("Scènes", "3")
    st.metric("Durée", "7 s")

    st.subheader("✨ Styles")

    st.radio(
        "Style principal",
        [
            "Whiteboard",
            "Whiteboard Couleur",
            "Story",
            "Mixte"
        ]
    )

# Colonne droite
with right:
    st.subheader("🖼 Director Preview")

    preview_path = Path("assets/images/Nur.jpeg")

    if preview_path.exists():
        preview = Image.open(preview_path)

        st.image(
            preview,
            caption="Projet prêt",
            use_container_width=True
        )

        if st.button("▶ Lire l'aperçu"):
            play_scene(preview, duration=3)

    else:
        st.info("Ajoute 'assets/images/Nur.jpeg' pour activer le Director Preview.")

st.divider()

# Timeline

from core.scenes import SCENES

st.divider()
st.subheader("🎞 Timeline")

cols = st.columns(len(SCENES))

for col, scene in zip(cols, SCENES):
    with col:
        st.button(
            f"🎬 {scene['title']}",
            use_container_width=True
        )
        st.caption(f"{scene['duration']} s")
        st.caption(scene["style"])

st.success("Bienvenue dans SKRIBO Studio Alpha 0.2")