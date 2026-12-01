import copy
from pathlib import Path

from PIL import Image
import streamlit as st

from core.director_preview import play_scene
from core.scenes import SCENES as DEFAULT_SCENES
from video_builder import ExportError, build_film, safe_film_name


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

if "scenes" not in st.session_state:
    st.session_state.scenes = copy.deepcopy(DEFAULT_SCENES)

if "selected_scene" not in st.session_state:
    st.session_state.selected_scene = st.session_state.scenes[0]

if "is_playing" not in st.session_state:
    st.session_state.is_playing = False

if "editing_scene_id" not in st.session_state:
    st.session_state.editing_scene_id = None

# J4.6 : Mode séquence
if "sequence_mode" not in st.session_state:
    st.session_state.sequence_mode = False

if "current_sequence_index" not in st.session_state:
    st.session_state.current_sequence_index = 0

# P1 : résultat du dernier export MP4
if "export_result" not in st.session_state:
    st.session_state.export_result = None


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
        ],
        disabled=st.session_state.is_playing
    )


# ============================================================
# COLONNE DROITE — DIRECTOR PREVIEW
# ============================================================

with right:
    st.subheader("🖥 Director Preview")

    if len(st.session_state.scenes) > 0:
        # En mode séquence, on utilise la scène à l'index courant
        if st.session_state.sequence_mode:
            scene = st.session_state.scenes[st.session_state.current_sequence_index]
        else:
            scene = st.session_state.selected_scene

        preview_path = Path(scene["image"])

        if preview_path.exists():
            preview = Image.open(preview_path)

            st.image(
                preview,
                caption=f"Projet : {scene['title']}",
                width="stretch"
            )

            # --------------------------------------------
            # GESTION DE LA LECTURE AVEC PROTECTION
            # --------------------------------------------
            
            if st.session_state.is_playing:
                # Pendant la lecture : message clair + spinner
                st.warning("🎬 Lecture en cours... Veuillez patienter.")
                # Bouton d'arrêt visible mais informatif
                st.button(
                    "⏹ Arrêter (après cette scène)",
                    disabled=True,
                    width="stretch",
                    help="L'arrêt s'effectuera automatiquement à la fin de cette scène"
                )
            else:
                # Hors lecture : boutons de contrôle normaux
                if st.session_state.sequence_mode:
                    col_play, col_next, col_stop = st.columns(3)
                    
                    with col_play:
                        if st.button(
                            f"▶ Lire : {scene['title']}",
                            width="stretch",
                            key="btn_play_scene"
                        ):
                            st.session_state.is_playing = True
                            try:
                                play_scene(
                                    str(preview_path),
                                    duration=scene["duration"]
                                )
                            except Exception as e:
                                st.error(f"Erreur lors de la lecture : {e}")
                            finally:
                                st.session_state.is_playing = False
                                st.rerun()
                    
                    with col_next:
                        is_last_scene = (st.session_state.current_sequence_index == len(st.session_state.scenes) - 1)
                        
                        if is_last_scene:
                            if st.button(
                                "🔄 Recommencer",
                                width="stretch"
                            ):
                                st.session_state.current_sequence_index = 0
                                st.rerun()
                        else:
                            if st.button(
                                "▶ Scène suivante",
                                width="stretch"
                            ):
                                st.session_state.current_sequence_index += 1
                                st.rerun()
                    
                    with col_stop:
                        if st.button(
                            "⏹ Quitter le mode séquence",
                            width="stretch"
                        ):
                            st.session_state.sequence_mode = False
                            st.session_state.current_sequence_index = 0
                            st.rerun()
                else:
                    if st.button(
                        f"▶ Lire : {scene['title']}",
                        width="stretch",
                        key="btn_play_scene"
                    ):
                        st.session_state.is_playing = True
                        try:
                            play_scene(
                                str(preview_path),
                                duration=scene["duration"]
                            )
                        except Exception as e:
                            st.error(f"Erreur lors de la lecture : {e}")
                        finally:
                            st.session_state.is_playing = False
                            st.rerun()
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
# BOUTON LIRE TOUT LE FILM (J4.6)
# ============================================================

if len(st.session_state.scenes) > 0 and not st.session_state.sequence_mode:
    if st.button(
        "🎬 Lire tout le film",
        width="stretch",
        type="primary",
        disabled=st.session_state.is_playing
    ):
        st.session_state.sequence_mode = True
        st.session_state.current_sequence_index = 0
        st.rerun()


# ============================================================
# EXPORT MP4 (P1)
# ============================================================

st.divider()
st.subheader("🎥 Exporter le film")
st.caption(
    "Rendu de toutes les scènes dans un seul fichier MP4 (H.264), "
    "main animée incluse, écrit dans le dossier output/."
)

col_x1, col_x2, col_x3 = st.columns([2, 1, 1])

with col_x1:
    export_name = st.text_input(
        "Nom du film",
        value="skribo_film",
        disabled=st.session_state.is_playing,
        help="Le fichier sera enregistré sous output/<nom>.mp4"
    )

with col_x2:
    export_fps = st.selectbox(
        "Images / seconde",
        [24, 30],
        index=0,
        disabled=st.session_state.is_playing
    )

with col_x3:
    export_hand = st.checkbox(
        "Main animée",
        value=True,
        disabled=st.session_state.is_playing
    )

launch_export = st.button(
    "🎬 Générer le MP4",
    type="primary",
    width="stretch",
    disabled=(
        st.session_state.is_playing
        or len(st.session_state.scenes) == 0
    )
)

if launch_export:
    film_name = safe_film_name(export_name)
    target = Path("output") / f"{film_name}.mp4"

    status = st.empty()
    bar = st.progress(0)

    def _on_progress(fraction, message):
        bar.progress(int(fraction * 100))
        status.write(message)

    try:
        infos = build_film(
            st.session_state.scenes,
            target,
            fps=export_fps,
            with_hand=export_hand,
            progress=_on_progress
        )
    except ExportError as exc:
        st.session_state.export_result = None
        bar.empty()
        status.empty()
        st.error(f"Export impossible : {exc}")
    except Exception as exc:
        st.session_state.export_result = None
        bar.empty()
        status.empty()
        st.error(f"Erreur inattendue pendant l'export : {exc}")
    else:
        bar.progress(100)
        status.empty()
        st.session_state.export_result = infos
        st.success(
            f"Film généré en {infos['elapsed']} s : "
            f"{infos['name']} ({infos['frames']} images, {infos['duration']} s)."
        )


result = st.session_state.export_result

if result and Path(result["path"]).exists():
    st.video(result["path"])

    with open(result["path"], "rb") as video_file:
        video_bytes = video_file.read()

    st.download_button(
        "⬇️ Télécharger le MP4",
        data=video_bytes,
        file_name=result["name"],
        mime="video/mp4",
        width="stretch"
    )

    st.caption(
        f"📁 {result['path']} — {result['scenes']} scènes · "
        f"{result['frames']} images · {result['fps']} i/s · "
        f"{result['size'][0]}×{result['size'][1]} · "
        f"{result['bytes'] / (1024 * 1024):.1f} Mo"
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
                        value=scene_to_edit["title"],
                        disabled=st.session_state.is_playing
                    )
                    edit_duration = st.number_input(
                        "Durée (secondes)",
                        min_value=0.5,
                        step=0.5,
                        value=float(scene_to_edit["duration"]),
                        disabled=st.session_state.is_playing
                    )

                with col_e2:
                    edit_style = st.selectbox(
                        "Style",
                        ["Whiteboard", "Whiteboard Couleur", "Story", "Mixte"],
                        index=["Whiteboard", "Whiteboard Couleur", "Story", "Mixte"].index(scene_to_edit["style"]),
                        disabled=st.session_state.is_playing
                    )
                    edit_image = st.text_input(
                        "Chemin de l'image",
                        value=scene_to_edit["image"],
                        disabled=st.session_state.is_playing
                    )

                col_submit, col_cancel = st.columns(2)

                with col_submit:
                    save_edits = st.form_submit_button(
                        "💾 Enregistrer les modifications",
                        width="stretch",
                        disabled=st.session_state.is_playing
                    )

                with col_cancel:
                    cancel_edits = st.form_submit_button(
                        "❌ Annuler",
                        width="stretch",
                        disabled=st.session_state.is_playing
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
            if st.button("Fermer", width="stretch"):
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
            new_title = st.text_input(
                "Titre de la scène", 
                value="Nouvelle scène",
                disabled=st.session_state.is_playing
            )
            new_duration = st.number_input(
                "Durée (secondes)", 
                min_value=0.5, 
                step=0.5, 
                value=2.0,
                disabled=st.session_state.is_playing
            )

        with col_f2:
            new_style = st.selectbox(
                "Style",
                ["Whiteboard", "Whiteboard Couleur", "Story", "Mixte"],
                disabled=st.session_state.is_playing
            )
            new_image = st.text_input(
                "Chemin de l'image", 
                value="assets/images/Nur.jpeg",
                disabled=st.session_state.is_playing
            )

        submitted = st.form_submit_button(
            "✅ Ajouter la scène au Storyboard",
            disabled=st.session_state.is_playing
        )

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
# CARTES DES SCÈNES (STORYBOARD DYNAMIQUE EN GRILLE)
# ============================================================

scenes = st.session_state.scenes
total_scenes = len(scenes)
MAX_COLS_PER_ROW = 4

if total_scenes > 0:
    for row_start in range(0, total_scenes, MAX_COLS_PER_ROW):
        row_scenes = scenes[row_start : row_start + MAX_COLS_PER_ROW]
        
        cols = st.columns(len(row_scenes))
        
        for col_idx, (col, scene) in enumerate(zip(cols, row_scenes)):
            actual_index = row_start + col_idx
            
            with col:
                # En mode séquence, la scène active est celle à l'index courant
                if st.session_state.sequence_mode:
                    active = (actual_index == st.session_state.current_sequence_index)
                else:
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
                    st.image(str(image_path), width="stretch")
                else:
                    st.warning("Miniature introuvable")

                # --------------------------------------------
                # Informations
                # --------------------------------------------
                if active:
                    st.markdown(f"### 🎬 {scene['title']}")
                else:
                    st.markdown(f"### {scene['title']}")

                st.caption(f"📍 Position {actual_index + 1} / {total_scenes}")
                st.caption(f"⏱ {scene['duration']} secondes")
                st.caption(f"✏️ {scene['style']}")

                # --------------------------------------------
                # Sélection (désactivée en mode séquence ou pendant lecture)
                # --------------------------------------------
                if st.button(
                    "🎯 Sélectionner",
                    key=f"select_scene_{scene['id']}",
                    width="stretch",
                    disabled=(st.session_state.sequence_mode or st.session_state.is_playing)
                ):
                    st.session_state.selected_scene = scene
                    st.rerun()

                # --------------------------------------------
                # Réorganisation (désactivée en mode séquence ou pendant lecture)
                # --------------------------------------------
                col_left, col_right = st.columns(2)

                with col_left:
                    if st.button(
                        "⬅️",
                        key=f"move_left_{scene['id']}",
                        disabled=(actual_index == 0 or st.session_state.sequence_mode or st.session_state.is_playing),
                        help="Déplacer la scène vers la gauche (précédente)",
                        width="stretch"
                    ):
                        scenes[actual_index - 1], scenes[actual_index] = scenes[actual_index], scenes[actual_index - 1]
                        st.rerun()

                with col_right:
                    if st.button(
                        "➡️",
                        key=f"move_right_{scene['id']}",
                        disabled=(actual_index == total_scenes - 1 or st.session_state.sequence_mode or st.session_state.is_playing),
                        help="Déplacer la scène vers la droite (suivante)",
                        width="stretch"
                    ):
                        scenes[actual_index + 1], scenes[actual_index] = scenes[actual_index], scenes[actual_index + 1]
                        st.rerun()

                # --------------------------------------------
                # Modification (désactivée en mode séquence ou pendant lecture)
                # --------------------------------------------
                if st.button(
                    "✏️ Modifier",
                    key=f"edit_scene_{scene['id']}",
                    width="stretch",
                    disabled=(st.session_state.sequence_mode or st.session_state.is_playing)
                ):
                    st.session_state.editing_scene_id = scene["id"]
                    st.rerun()

                # --------------------------------------------
                # Suppression (désactivée en mode séquence ou pendant lecture)
                # --------------------------------------------
                delete_key = f"delete_confirm_{scene['id']}"

                if delete_key not in st.session_state:
                    st.session_state[delete_key] = False

                if st.button(
                    "⚠️ Supprimer",
                    key=f"delete_warn_{scene['id']}",
                    width="stretch",
                    disabled=(st.session_state.sequence_mode or st.session_state.is_playing)
                ):
                    if not st.session_state[delete_key]:
                        st.session_state[delete_key] = True
                        st.rerun()
                    else:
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
    "SKRIBO Studio — P1 : thème SKRIBO appliqué et export MP4 opérationnel"
)