"""Timeline du dernier projet enregistré (lecture seule).

Cette page a été la première Timeline de SKRIBO. Elle lit désormais le
projet réellement enregistré, au lieu d'une liste figée dans le code.
L'édition se fait dans le Studio (app.py).
"""

import streamlit as st

from core.project_store import ProjectError, load_last_project


st.set_page_config(page_title="Timeline", page_icon="🎞")

st.title("🎞 Timeline SKRIBO")
st.caption(
    "Aperçu du dernier projet enregistré. "
    "La modification des scènes se fait dans SKRIBO Studio."
)

try:
    project = load_last_project()
except ProjectError as exc:
    project = None
    st.error(f"Projet illisible : {exc}")

if not project:
    st.info(
        "Aucun projet enregistré pour l'instant. "
        "Ouvrez SKRIBO Studio et créez une scène."
    )
    st.stop()

scenes = project["scenes"]

st.markdown(f"**Projet :** {project['name']} · {len(scenes)} scènes")
st.caption(f"Dernière sauvegarde : {project['updated_at'].replace('T', ' à ')}")

cols = st.columns(min(len(scenes), 4))

for index, scene in enumerate(scenes):
    with cols[index % len(cols)]:
        st.markdown(f"**{index + 1}. {scene['title']}**")
        st.caption(f"⏱ {scene['duration']} s · ✏️ {scene['style']}")

        if scene.get("caption"):
            st.caption(f"🖊 {scene['caption'][:40]}")

        if scene.get("audio"):
            st.caption("🎧 voix off importée")

            try:
                from core.voice import audio_duration

                st.caption(f"durée audio : {audio_duration(scene['audio']):.1f} s")
            except Exception:
                st.caption("fichier audio introuvable")

        elif scene.get("narration"):
            st.caption(f"🔊 {scene['narration'][:40]}")

            try:
                from core.voice import narration_duration

                length, _ = narration_duration(scene["narration"])
                st.caption(f"durée audio : {length:.1f} s")
            except Exception:
                st.caption("voix off : sera générée à l'export")

        image = scene.get("image")

        if image:
            from pathlib import Path

            if Path(image).exists():
                st.image(image, width="stretch")

st.divider()

st.subheader("Durées")

total = sum(float(scene["duration"]) for scene in scenes)

st.write(f"**Total storyboard :** {total:.1f} s")
st.write(f"**Transition :** {'Fondu' if project.get('transition') == 'fade' else 'Coupure'}")
