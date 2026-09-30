from pathlib import Path

from PIL import Image

import streamlit as st

from core.director_preview import play_scene
from core.scenes import SCENES


# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="SKRIBO Studio",
    page_icon="✏️",
    layout="wide"
)


# ============================================================
# ÉTAT DE L'APPLICATION
# ============================================================

if "selected_scene" not in st.session_state:
    st.session_state.selected_scene = SCENES[0]

if "is_playing" not in st.session_state:
    st.session_state.is_playing = False


logo = Path("assets/images/logo.png")


# ============================================================
# EN-TÊTE
# ============================================================

col1, col2 = st.columns([1, 5])

with col1:
    if logo.exists():
        st.image(str(logo), width=80)

with col2:
    st.title("SKRIBO Studio")
    st.caption("Un trait. Une scène. Une histoire.")


st.divider()


# ============================================================
# COLONNES PRINCIPALES
# ============================================================

left, right = st.columns([2, 3])


# ============================================================
# COLONNE GAUCHE — PROJET
# ============================================================

with left:

    st.subheader("🎬 Projet")

    st.metric(
        "Scènes",
        len(SCENES)
    )

    st.metric(
        "Durée",
        f"{sum(scene['duration'] for scene in SCENES)} s"
    )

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


# ============================================================
# COLONNE DROITE — DIRECTOR PREVIEW
# ============================================================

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

            if st.button(
                f"▶ Lire : {scene['title']}",
                use_container_width=True
            ):

                st.session_state.is_playing = True

                play_scene(
                    preview,
                    duration=scene["duration"]
                )

                st.session_state.is_playing = False

                st.rerun()

        else:

            st.button(
                "🎬 Lecture en cours...",
                disabled=True,
                use_container_width=True
            )

    else:

        st.warning(
            f"Image introuvable : {preview_path}"
        )


# ============================================================
# STORYBOARD
# ============================================================

st.divider()

st.subheader("🎞 Storyboard")

st.caption(
    "Sélectionnez une scène pour la charger dans le Director Preview."
)


# ============================================================
# CARTES DES SCÈNES
# ============================================================

cols = st.columns(len(SCENES))


for col, scene in zip(cols, SCENES):

    with col:

        active = (
            scene["id"]
            == st.session_state.selected_scene["id"]
        )

        # --------------------------------------------
        # Carte visuelle
        # --------------------------------------------

        if active:
            st.markdown(
                """
                <div style="
                    border: 3px solid #111;
                    border-radius: 12px;
                    padding: 8px;
                    margin-bottom: 8px;
                    background-color: #f5f5f5;
                ">
                """,
                unsafe_allow_html=True
            )

        else:
            st.markdown(
                """
                <div style="
                    border: 1px solid #ccc;
                    border-radius: 12px;
                    padding: 8px;
                    margin-bottom: 8px;
                ">
                """,
                unsafe_allow_html=True
            )

        # --------------------------------------------
        # Miniature
        # --------------------------------------------

        image_path = Path(scene["image"])

        if image_path.exists():

            st.image(
                str(image_path),
                use_container_width=True
            )

        else:

            st.warning(
                "Miniature introuvable"
            )

        # --------------------------------------------
        # Informations
        # --------------------------------------------

        if active:

            st.markdown(
                f"### 🎬 {scene['title']}"
            )

        else:

            st.markdown(
                f"### {scene['title']}"
            )

        st.caption(
            f"⏱ {scene['duration']} secondes"
        )

        st.caption(
            f"✏️ {scene['style']}"
        )

        # --------------------------------------------
        # Sélection
        # --------------------------------------------

        if st.button(
            "🎯 Sélectionner",
            key=f"select_scene_{scene['id']}",
            use_container_width=True
        ):

            st.session_state.selected_scene = scene

            st.rerun()

        st.markdown(
            "</div>",
            unsafe_allow_html=True
        )


# ============================================================
# FOOTER
# ============================================================

st.divider()

st.success(
    "Bienvenue dans SKRIBO Studio Alpha 0.3 — "
    "The Hand Arrives"
)