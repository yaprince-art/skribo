
from pathlib import Path

import streamlit as st

st.set_page_config(
    page_title="SKRIBO Studio",
    page_icon="✏️",
    layout="wide"
)

logo = Path("assets/images/logo.png")

col1, col2 = st.columns([1,5])

with col1:
    if logo.exists():
        st.image(str(logo), width=80)

with col2:
    st.title("SKRIBO Studio")
    st.caption("Un trait. Une scène. Une histoire.")

st.divider()

left, right = st.columns([2,3])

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

with right:

    st.subheader("🖼 Aperçu")

    st.info(
        "L'aperçu du projet apparaîtra ici."
    )

st.divider()

st.subheader("Timeline")

st.markdown(
    """
    **🎬 Introduction** — 2 s

    **🎬 Le cœur pur** — 3 s

    **🎬 Conclusion** — 2 s
    """
)

st.success("Bienvenue dans SKRIBO Studio Alpha 0.2")