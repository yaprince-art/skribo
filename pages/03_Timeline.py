
import streamlit as st

from core.scenes import SCENES

st.set_page_config(page_title="Timeline", page_icon="🎞")

st.title("🎞 Timeline SKRIBO")
st.caption("Sélection des scènes du projet.")

# Mémoire de la scène sélectionnée
if "selected_scene" not in st.session_state:
    st.session_state.selected_scene = SCENES[0]

cols = st.columns(len(SCENES))

for col, scene in zip(cols, SCENES):
    with col:
        active = scene["id"] == st.session_state.selected_scene["id"]

        label = "🎬 " + scene["title"] if active else "▫️ " + scene["title"]

        if st.button(label, key=f"timeline_{scene['id']}", use_container_width=True):
            st.session_state.selected_scene = scene
            st.rerun()

        st.caption(f"{scene['duration']} s")
        st.caption(scene["style"])

st.divider()

st.subheader("Scène sélectionnée")

scene = st.session_state.selected_scene

st.write(f"**Titre :** {scene['title']}")
st.write(f"**Durée :** {scene['duration']} s")
st.write(f"**Style :** {scene['style']}")