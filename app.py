
from pathlib import Path
from PIL import Image

import streamlit as st

from core.director_preview import play_scene
from core.scenes import SCENES

st.set_page_config(
    page_title="SKRIBO Studio",
    page_icon="✏️",
    layout="wide"
)

# ---------------------------
# État de l'application
# ---------------------------

if "selected_scene" not in st.session_state:
    st.session_state.selected_scene = SCENES[0]

if "is_playing" not in st.session_state:
    st.session_state.is_playing = False

logo = Path("assets/images/logo.png")

# ---------------------------
# En-tête
# ---------------------------

col1, col2 = st.columns([1, 5])

with col1:
    if logo.exists():
        st.image(str(logo), width=80)

with col2:
    st.title("SKRIBO Studio")
    st.caption("Un trait. Une scène. Une histoire.")

st.divider()

# ---------------------------
# Deux colonnes principales
# ---------------------------

left, right = st.columns([2, 3])

# ===== Colonne gauche =====

with left:
    st.subheader("🎬 Projet")

    st.metric("Scènes", len(SCENES))
    st.metric("Durée", f"{sum(s['duration'] for s in SCENES)} s")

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

# ===== Colonne droite =====

with right:
    st.subheader("🖼 Director Preview")

    scene = st.session_state.selected_scene
    preview_path = Path(scene["image"])

    if preview_path.exists():
        preview = Image.open(preview_path)

        st.image(
            preview,
            caption=f"Projet : {scene['title']}",
            use_container_width=True
        )

        if not st.session_state.is_playing:

            if st.button(f"▶ Lire : {scene['title']}"):
                st.session_state.is_playing = True

                play_scene(preview, duration=scene["duration"])

                st.session_state.is_playing = False
                st.rerun()

        else:
            st.button("🎬 Lecture en cours...", disabled=True)

    else:
        st.warning(f"Image introuvable : {preview_path}")

# ---------------------------
# Timeline
# ---------------------------

st.divider()
st.subheader("🎞 Timeline")

cols = st.columns(len(SCENES))

for col, scene in zip(cols, SCENES):
    with col:

        active = scene["id"] == st.session_state.selected_scene["id"]

        label = "🎬 " + scene["title"] if active else "▫️ " + scene["title"]

        if st.button(label, key=f"scene_{scene['id']}", use_container_width=True):
            st.session_state.selected_scene = scene
            st.rerun()

        st.caption(f"{scene['duration']} s")
        st.caption(scene["style"])

st.success("Bienvenue dans SKRIBO Studio Alpha 0.3 — The Hand Arrives")