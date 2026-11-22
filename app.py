import copy
from pathlib import Path

from PIL import Image
import streamlit as st

from core.director_preview import play_scene
from core.scenes import SCENES as DEFAULT_SCENES


# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="SKRIBO Studio",
    page_icon="✏️",
    layout="wide"
)


# ============================================================
# ÉTAT DE L'APPLICATION (SESSION STATE)
# ============================================================

# Initialisation des scènes dynamiques à partir du modèle par défaut
if "scenes" not in st.session_state:
    st.session_state.scenes = copy.deepcopy(DEFAULT_SCENES)

# Initialisation de la scène sélectionnée
if "selected_scene" not in st.session_state:
    st.session_state.selected_scene = st.session_state.scenes[0]

if "is_playing" not in st.session_state:
    st.session_state.is_playing = False

# J4.4 : ID de la scène en cours d'édition (None si aucune)
if "editing_scene_id" not in st.session_state:
    st.session_state.editing_scene_id = None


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
        len(st.session_state.scenes)
    )

    st.metric(
        "Durée",
        f"{sum(scene['duration'] for scene in st.session_state.scenes)} s"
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
    st.subheader("🖥 Director Preview")

    if len(st.session_state.scenes) > 0:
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
    else:
        st.warning(
            "Aucune scène dans le storyboard. Ajoutez une scène pour commencer."
        )


# ============================================================
# STORYBOARD — TITRE
# ============================================================

st.divider()
st.subheader("🎞 Storyboard")
st.caption(
    "Sélectionnez une scène pour la charger dans le Director Preview. "
    "Utilisez ⬅️ et ➡️ pour réorganiser votre film."
)


# ============================================================
# FORMULAIRE D'ÉDITION DE SCÈNE (J4.4)
# ============================================================

is_editing = st.session_state.editing_scene_id is not None

with st.expander("✏️ Modifier une scène", expanded=is_editing):
    if is_editing:
        scene_to_edit = next(
            (s for s in st.session_state.scenes if s["id"] == st.session_state.editing_scene_id),
            None
        )

        if scene_to_edit:
            with st.form("edit_scene_form"):
                st.markdown(f"**Modification de la scène :** {scene_to_edit['title']}")

                col_e1, col_e2 = st.columns(2)

                with col_e1:
                    edit_title = st.text_input(
                        "Titre de la scène",
                        value=scene_to_edit["title"]
                    )
                    edit_duration = st.number_input(
                        "Durée (secondes)",
                        min_value=0.5,
                        step=0.5,
                        value=float(scene_to_edit["duration"])
                    )

                with col_e2:
                    edit_style = st.selectbox(
                        "Style",
                        ["Whiteboard", "Whiteboard Couleur", "Story", "Mixte"],
                        index=["Whiteboard", "Whiteboard Couleur", "Story", "Mixte"].index(scene_to_edit["style"])
                    )
                    edit_image = st.text_input(
                        "Chemin de l'image",
                        value=scene_to_edit["image"]
                    )

                col_submit, col_cancel = st.columns(2)

                with col_submit:
                    save_edits = st.form_submit_button(
                        "💾 Enregistrer les modifications",
                        use_container_width=True
                    )

                with col_cancel:
                    cancel_edits = st.form_submit_button(
                        "❌ Annuler",
                        use_container_width=True
                    )

                if save_edits:
                    if not edit_title.strip():
                        st.error("Le titre de la scène ne peut pas être vide.")
                    else:
                        scene_to_edit["title"] = edit_title.strip()
                        scene_to_edit["duration"] = float(edit_duration)
                        scene_to_edit["style"] = edit_style
                        scene_to_edit["image"] = edit_image.strip()

                        if st.session_state.selected_scene["id"] == scene_to_edit["id"]:
                            st.session_state.selected_scene = scene_to_edit

                        st.session_state.editing_scene_id = None

                        st.success(f"Scène '{edit_title}' mise à jour.")
                        st.rerun()

                if cancel_edits:
                    st.session_state.editing_scene_id = None
                    st.rerun()
        else:
            st.warning("La scène à modifier n'a pas été trouvée.")
            if st.button("Fermer", use_container_width=True):
                st.session_state.editing_scene_id = None
                st.rerun()
    else:
        st.info("Cliquez sur le bouton ✏️ Modifier d'une scène dans le Storyboard ci-dessous.")


# ============================================================
# FORMULAIRE D'AJOUT DE SCÈNE (J4.2)
# ============================================================

with st.expander("➕ Ajouter une nouvelle scène", expanded=False):
    with st.form("add_scene_form"):
        col_f1, col_f2 = st.columns(2)

        with col_f1:
            new_title = st.text_input("Titre de la scène", value="Nouvelle scène")
            new_duration = st.number_input("Durée (secondes)", min_value=0.5, step=0.5, value=2.0)

        with col_f2:
            new_style = st.selectbox(
                "Style",
                ["Whiteboard", "Whiteboard Couleur", "Story", "Mixte"]
            )
            new_image = st.text_input("Chemin de l'image", value="assets/images/Nur.jpeg")

        submitted = st.form_submit_button("✅ Ajouter la scène au Storyboard")

        if submitted:
            if not new_title.strip():
                st.error("Le titre de la scène ne peut pas être vide.")
            else:
                max_id = max((scene["id"] for scene in st.session_state.scenes), default=0)
                new_id = max_id + 1

                new_scene = {
                    "id": new_id,
                    "title": new_title.strip(),
                    "duration": float(new_duration),
                    "style": new_style,
                    "image": new_image.strip()
                }

                st.session_state.scenes.append(new_scene)
                st.session_state.selected_scene = new_scene

                st.success(f"Scène '{new_title}' ajoutée avec succès !")
                st.rerun()


# ============================================================
# CARTES DES SCÈNES (STORYBOARD DYNAMIQUE)
# ============================================================

scenes = st.session_state.scenes
total_scenes = len(scenes)

if total_scenes > 0:
    cols = st.columns(total_scenes)

    for index, (col, scene) in enumerate(zip(cols, scenes)):
        with col:
            active = (scene["id"] == st.session_state.selected_scene["id"])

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
                st.image(str(image_path), use_container_width=True)
            else:
                st.warning("Miniature introuvable")

            # --------------------------------------------
            # Informations
            # --------------------------------------------
            if active:
                st.markdown(f"### 🎬 {scene['title']}")
            else:
                st.markdown(f"### {scene['title']}")

            st.caption(f"📍 Position {index + 1} / {total_scenes}")
            st.caption(f"⏱ {scene['duration']} secondes")
            st.caption(f"✏️ {scene['style']}")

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

            # --------------------------------------------
            # Réorganisation horizontale (J4.5)
            # --------------------------------------------
            col_left, col_right = st.columns(2)

            with col_left:
                if st.button(
                    "⬅️",
                    key=f"move_left_{scene['id']}",
                    disabled=(index == 0),
                    help="Déplacer la scène vers la gauche",
                    use_container_width=True
                ):
                    scenes[index - 1], scenes[index] = scenes[index], scenes[index - 1]
                    st.rerun()

            with col_right:
                if st.button(
                    "➡️",
                    key=f"move_right_{scene['id']}",
                    disabled=(index == total_scenes - 1),
                    help="Déplacer la scène vers la droite",
                    use_container_width=True
                ):
                    scenes[index + 1], scenes[index] = scenes[index], scenes[index + 1]
                    st.rerun()

            # --------------------------------------------
            # Modification (J4.4)
            # --------------------------------------------
            if st.button(
                "✏️ Modifier",
                key=f"edit_scene_{scene['id']}",
                use_container_width=True
            ):
                st.session_state.editing_scene_id = scene["id"]
                st.rerun()

            # --------------------------------------------
            # Suppression avec double confirmation (J4.3)
            # --------------------------------------------
            delete_key = f"delete_confirm_{scene['id']}"

            if delete_key not in st.session_state:
                st.session_state[delete_key] = False

            if not st.session_state[delete_key]:
                if st.button(
                    "⚠️ Supprimer",
                    key=f"delete_warn_{scene['id']}",
                    use_container_width=True
                ):
                    st.session_state[delete_key] = True
                    st.rerun()
            else:
                col_del1, col_del2 = st.columns(2)

                with col_del1:
                    if st.button(
                        "🗑 Confirmer",
                        key=f"delete_confirm_btn_{scene['id']}",
                        use_container_width=True
                    ):
                        if len(st.session_state.scenes) == 1:
                            st.error("Impossible de supprimer la dernière scène restante.")
                            st.session_state[delete_key] = False
                        else:
                            if st.session_state.editing_scene_id == scene["id"]:
                                st.session_state.editing_scene_id = None

                            st.session_state.scenes = [
                                s for s in st.session_state.scenes
                                if s["id"] != scene["id"]
                            ]

                            if st.session_state.selected_scene["id"] == scene["id"]:
                                st.session_state.selected_scene = st.session_state.scenes[0]

                            st.session_state[delete_key] = False

                            st.success(f"Scène '{scene['title']}' supprimée.")
                            st.rerun()

                with col_del2:
                    if st.button(
                        "❌ Annuler",
                        key=f"delete_cancel_{scene['id']}",
                        use_container_width=True
                    ):
                        st.session_state[delete_key] = False
                        st.rerun()

            st.markdown("</div>", unsafe_allow_html=True)
else:
    st.warning(
        "Le storyboard est vide. Ajoutez une scène pour commencer."
    )


# ============================================================
# FOOTER
# ============================================================

st.divider()
st.success(
    "SKRIBO Studio — J4.5 : Réorganisation des scènes validée"
)