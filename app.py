import copy
from pathlib import Path

from PIL import Image
import streamlit as st

from core.director_preview import play_scene
from core.generator import (
    BACKGROUNDS,
    CAPTIONS,
    COLORS,
    FORMATS,
    PICTOGRAM_CHOICES,
    generate_image,
    save_generated,
)
from core.paths import OUTPUT_DIR, describe
from core.project_store import (
    ProjectError,
    available_images,
    delete_project,
    list_projects,
    load_last_project,
    load_project,
    save_project,
    slugify,
    store_audio,
    store_upload,
)
from core.scenes import SCENES as DEFAULT_SCENES
from core.scenes import STYLES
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
    # P3 : on repart du dernier projet enregistré, sinon du storyboard par défaut.
    loaded_project = None

    try:
        loaded_project = load_last_project()
    except Exception:
        loaded_project = None

    if loaded_project:
        st.session_state.scenes = loaded_project["scenes"]
        st.session_state.project_name = loaded_project["name"]
        st.session_state.project_slug = loaded_project["slug"]
        st.session_state.project_saved_at = loaded_project["updated_at"]
        st.session_state.project_transition = loaded_project["transition"]
        st.session_state.project_notice = f"Projet « {loaded_project['name']} » rechargé."
    else:
        st.session_state.scenes = copy.deepcopy(DEFAULT_SCENES)
        st.session_state.project_name = "Mon film"
        st.session_state.project_slug = None
        st.session_state.project_saved_at = None
        st.session_state.project_transition = "cut"
        st.session_state.project_notice = None

if (
    "selected_scene" not in st.session_state
    or st.session_state.selected_scene.get("id")
    not in {scene["id"] for scene in st.session_state.scenes}
):
    st.session_state.selected_scene = st.session_state.scenes[0]

if "project_error" not in st.session_state:
    st.session_state.project_error = None

if "project_transition" not in st.session_state:
    st.session_state.project_transition = "cut"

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


# ============================================================
# PROJET — SAUVEGARDE ET CHARGEMENT (P3)
# ============================================================

def persist():
    """Enregistre le projet courant. Retourne True si tout va bien."""
    try:
        infos = save_project(
            st.session_state.project_name,
            st.session_state.scenes,
            slug=st.session_state.project_slug,
            transition=st.session_state.project_transition
        )
    except ProjectError as exc:
        st.session_state.project_error = str(exc)
        return False

    st.session_state.project_slug = infos["slug"]
    st.session_state.project_saved_at = infos["updated_at"]
    st.session_state.project_error = None
    return True


def open_project(slug):
    """Charge un projet et réinitialise l'interface."""
    project = load_project(slug)

    st.session_state.scenes = project["scenes"]
    st.session_state.project_name = project["name"]
    st.session_state.project_slug = project["slug"]
    st.session_state.project_saved_at = project["updated_at"]
    st.session_state.project_transition = project["transition"]
    st.session_state.selected_scene = project["scenes"][0]
    st.session_state.editing_scene_id = None
    st.session_state.export_result = None
    st.session_state.sequence_mode = False
    st.session_state.current_sequence_index = 0
    st.session_state.project_notice = f"Projet « {project['name']} » ouvert."

    # La transition appartient au projet : le sélecteur repart de sa valeur.
    st.session_state.pop("export_transition", None)


def add_scene(title, duration, style, image, caption="", narration="", audio=""):
    """Ajoute une scène au storyboard et sauvegarde."""
    scenes = st.session_state.scenes

    new_id = max((scene["id"] for scene in scenes), default=0) + 1

    scene = {
        "id": new_id,
        "title": title,
        "duration": float(duration),
        "style": style,
        "image": image,
        "caption": str(caption or "").strip(),
        "narration": str(narration or "").strip(),
        "audio": str(audio or "").strip()
    }

    scenes.append(scene)
    st.session_state.selected_scene = scene
    persist()

    return scene


def image_choices(current=""):
    """Images proposées dans les formulaires."""
    options = available_images()

    if current and current not in options:
        options = [current] + options

    return options or [""]


def image_selector(label, current="", disabled=False, key=None):
    """Liste déroulante des images disponibles."""
    options = image_choices(current)
    index = options.index(current) if current in options else 0

    return st.selectbox(
        label,
        options,
        index=index,
        disabled=disabled,
        key=key
    )


with st.sidebar:

    st.header("💾 Projet")

    st.markdown(f"**{st.session_state.project_name}**")
    st.caption(
        f"{len(st.session_state.scenes)} scènes · "
        + (
            f"sauvegardé le {st.session_state.project_saved_at.replace('T', ' à ')}"
            if st.session_state.project_saved_at
            else "pas encore sauvegardé"
        )
    )

    if describe()["persistant"]:
        st.caption("💾 Stockage persistant")
    else:
        st.caption("💾 Stockage local (non persistant)")

    if st.session_state.project_notice:
        st.info(st.session_state.project_notice)
        st.session_state.project_notice = None

    if st.session_state.project_error:
        st.error(st.session_state.project_error)
        st.session_state.project_error = None

    if st.button("💾 Enregistrer maintenant", width="stretch"):
        if persist():
            st.success("Projet enregistré.")
            st.rerun()

    with st.form("save_as_form"):
        st.caption("Enregistrer sous un autre nom")
        save_as_name = st.text_input("Nom du projet", value=st.session_state.project_name)

        if st.form_submit_button("📝 Enregistrer sous ce nom", width="stretch"):
            new_name = save_as_name.strip() or "Mon film"

            try:
                infos = save_project(new_name, st.session_state.scenes)
            except ProjectError as exc:
                st.error(str(exc))
            else:
                st.session_state.project_name = infos["name"]
                st.session_state.project_slug = infos["slug"]
                st.session_state.project_saved_at = infos["updated_at"]
                st.session_state.project_notice = f"Projet enregistré sous « {infos['name']} »."
                st.rerun()

    st.divider()

    projects = list_projects()

    if projects:
        st.subheader("📂 Ouvrir un projet")

        labels = {
            f"{p['name']} — {p['scenes']} sc. — {p['updated_at'][:16].replace('T', ' ')}": p["slug"]
            for p in projects
        }

        choice = st.selectbox("Projets enregistrés", list(labels), key="open_project_choice")

        if st.button("📂 Ouvrir", width="stretch"):
            try:
                open_project(labels[choice])
            except ProjectError as exc:
                st.error(str(exc))
            else:
                st.rerun()

        # Suppression en deux temps : un état simple, hors widget, pour
        # éviter StreamlitWidgetAlreadyInstantiatedError.
        pending = st.session_state.get("delete_project_pending")

        if pending and pending != labels[choice]:
            pending = None

        delete_label = (
            "🗑 Confirmer la suppression"
            if pending == labels[choice]
            else "🗑 Supprimer ce projet"
        )

        if st.button(delete_label, width="stretch"):
            if pending == labels[choice]:
                try:
                    delete_project(labels[choice])
                except (ProjectError, OSError) as exc:
                    st.error(str(exc))
                else:
                    st.session_state.delete_project_pending = None
                    st.session_state.pop("open_project_choice", None)

                    if st.session_state.project_slug == labels[choice]:
                        st.session_state.project_slug = None
                        st.session_state.project_saved_at = None

                    st.session_state.project_notice = (
                        f"Projet « {choice.split(' — ')[0]} » supprimé."
                    )
                    st.rerun()
            else:
                st.session_state.delete_project_pending = labels[choice]
                st.rerun()

    st.divider()

    if st.button("🆕 Nouveau projet", width="stretch"):
        existing = {p["slug"] for p in projects}
        name = "Mon film"
        counter = 2

        while slugify(name) in existing:
            name = f"Mon film {counter}"
            counter += 1

        st.session_state.scenes = copy.deepcopy(DEFAULT_SCENES)
        st.session_state.project_name = name
        st.session_state.project_slug = None
        st.session_state.project_saved_at = None
        st.session_state.selected_scene = st.session_state.scenes[0]
        st.session_state.editing_scene_id = None
        st.session_state.export_result = None
        st.session_state.sequence_mode = False
        st.session_state.current_sequence_index = 0
        st.session_state.project_notice = (
            "Nouveau projet : les modifications seront enregistrées automatiquement."
        )
        st.rerun()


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

    st.subheader("⚡ Lecture")

    preview_speed = st.selectbox(
        "Vitesse de lecture",
        [0.5, 1.0, 1.5, 2.0],
        index=1,
        format_func=lambda value: f"{value:g}×",
        key="preview_speed",
        disabled=st.session_state.is_playing
    )

    st.subheader("✨ Styles")

    global_style = st.selectbox(
        "Style",
        list(STYLES),
        key="global_style",
        disabled=st.session_state.is_playing
    )

    if st.button(
        "Appliquer ce style à toutes les scènes",
        width="stretch",
        disabled=st.session_state.is_playing
    ):
        for scene_to_style in st.session_state.scenes:
            scene_to_style["style"] = global_style

        persist()
        st.rerun()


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
                                    duration=scene["duration"],
                                    speed=preview_speed,
                                    style=scene["style"],
                                    caption=scene.get("caption", "")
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
                                duration=scene["duration"],
                                speed=preview_speed,
                                style=scene["style"],
                                caption=scene.get("caption", "")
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
# EXPORT MP4 (P1, enrichi en P4)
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

col_x4, col_x5, col_x6 = st.columns([1, 1, 2])

with col_x4:
    export_transition = st.selectbox(
        "Transition",
        ["cut", "fade"],
        index=0 if st.session_state.project_transition == "cut" else 1,
        format_func=lambda value: "Coupure" if value == "cut" else "Fondu",
        disabled=st.session_state.is_playing,
        key="export_transition"
    )

with col_x5:
    export_speed = st.selectbox(
        "Vitesse",
        [1.0, 1.5, 2.0],
        index=0,
        format_func=lambda value: f"{value:g}×",
        disabled=st.session_state.is_playing,
        key="export_speed"
    )

with col_x6:
    export_voiceover = st.checkbox(
        "Voix off (importée ou gTTS)",
        value=False,
        disabled=st.session_state.is_playing,
        help=(
            "Utilise la voix off importée de chaque scène ; à défaut, "
            "synthétise sa narration (connexion Internet requise)."
        )
    )

if export_voiceover and export_speed != 1.0:
    st.warning(
        "La voix off impose une vitesse de 1× : "
        f"la vitesse {export_speed:g}× sera ignorée."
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
    target = OUTPUT_DIR / f"{film_name}.mp4"

    speed = export_speed if not export_voiceover else 1.0

    # La transition fait partie du projet : on la mémorise.
    if st.session_state.project_transition != export_transition:
        st.session_state.project_transition = export_transition
        persist()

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
            transition=export_transition,
            speed=speed,
            voiceover=export_voiceover,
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

    if result.get("voiceover"):
        st.caption("🔊 Piste audio incluse.")

    for adjustment in result.get("adjustments") or []:
        st.info(
            f"Scène « {adjustment['title']} » rallongée de "
            f"{adjustment['from']} s à {adjustment['to']} s "
            f"pour contenir sa narration ({adjustment['audio']} s)."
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
                        list(STYLES),
                        index=list(STYLES).index(scene_to_edit["style"]),
                        disabled=st.session_state.is_playing
                    )
                    edit_image = image_selector(
                        "Image de la scène",
                        current=scene_to_edit["image"],
                        disabled=st.session_state.is_playing
                    )

                edit_caption = st.text_input(
                    "Titre affiché dans la vidéo (optionnel)",
                    value=scene_to_edit.get("caption", ""),
                    disabled=st.session_state.is_playing
                )
                edit_narration = st.text_area(
                    "Narration (voix off, optionnel)",
                    value=scene_to_edit.get("narration", ""),
                    height=90,
                    disabled=st.session_state.is_playing
                )

                edit_audio_file = st.file_uploader(
                    "Voix off importée (facultatif — remplace la narration)",
                    type=["mp3", "wav", "m4a", "ogg", "aac", "flac"],
                    key=f"edit_audio_{scene_to_edit['id']}",
                    disabled=st.session_state.is_playing
                )

                if scene_to_edit.get("audio"):
                    st.caption(f"🔊 Voix off actuelle : {scene_to_edit['audio']}")
                    edit_remove_audio = st.checkbox(
                        "Supprimer cette voix off",
                        key=f"remove_audio_{scene_to_edit['id']}",
                        disabled=st.session_state.is_playing
                    )
                else:
                    edit_remove_audio = False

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
                    elif not edit_image:
                        st.error("Choisissez une image pour la scène.")
                    else:
                        audio_value = (
                            "" if edit_remove_audio
                            else scene_to_edit.get("audio", "")
                        )
                        audio_error = False

                        if edit_audio_file is not None:
                            try:
                                audio_value = store_audio(
                                    edit_audio_file.getvalue(),
                                    edit_audio_file.name
                                )
                            except ProjectError as exc:
                                st.error(str(exc))
                                audio_error = True

                        if not audio_error:
                            scene_to_edit["title"] = edit_title.strip()
                            scene_to_edit["duration"] = float(edit_duration)
                            scene_to_edit["style"] = edit_style
                            scene_to_edit["image"] = edit_image.strip()
                            scene_to_edit["caption"] = edit_caption.strip()
                            scene_to_edit["narration"] = edit_narration.strip()
                            scene_to_edit["audio"] = audio_value

                            if st.session_state.selected_scene["id"] == scene_to_edit["id"]:
                                st.session_state.selected_scene = scene_to_edit

                            st.session_state.editing_scene_id = None
                            persist()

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
# IMPORT D'IMAGE (P3)
# ============================================================

with st.expander("📤 Importer une image", expanded=False):
    st.caption(
        "PNG, JPG ou WEBP. L'image est copiée dans assets/uploads/ "
        "et devient disponible dans les formulaires de scène."
    )

    uploaded_file = st.file_uploader(
        "Fichier image",
        type=["png", "jpg", "jpeg", "webp"],
        key="studio_upload"
    )

    if uploaded_file is not None:
        try:
            stored_image = store_upload(uploaded_file.getvalue(), uploaded_file.name)
        except ProjectError as exc:
            st.error(str(exc))
        else:
            st.success(f"Image importée : {stored_image}")
            st.image(stored_image, width=260)

            if st.button("➕ Créer une scène avec cette image", width="stretch"):
                scene_title = (
                    Path(uploaded_file.name).stem.replace("_", " ").strip()
                    or "Nouvelle scène"
                )

                add_scene(scene_title, 2.0, STYLES[0], stored_image)

                st.success(f"Scène « {scene_title} » créée.")
                st.rerun()


# ============================================================
# GÉNÉRATEUR D'IMAGE
# ============================================================

with st.expander("🎨 Générer une image", expanded=False):
    st.caption(
        "Aucun fichier sous la main ? Composez un visuel : un texte, "
        "un pictogramme au trait, un format, une couleur."
    )

    col_gen1, col_gen2 = st.columns(2)

    with col_gen1:
        gen_text = st.text_input(
            "Texte principal",
            value="",
            key="gen_text",
            disabled=st.session_state.is_playing
        )

    with col_gen2:
        gen_picto = st.selectbox(
            "Pictogramme",
            PICTOGRAM_CHOICES,
            format_func=lambda key: CAPTIONS.get(key, key),
            key="gen_picto",
            disabled=st.session_state.is_playing
        )

    col_gen3, col_gen4, col_gen5 = st.columns(3)

    with col_gen3:
        gen_format = st.selectbox("Format", list(FORMATS), key="gen_format")

    with col_gen4:
        gen_color = st.selectbox("Couleur", list(COLORS), key="gen_color")

    with col_gen5:
        gen_background = st.selectbox(
            "Fond", list(BACKGROUNDS), key="gen_background"
        )

    if gen_text.strip() or gen_picto != "aucun":
        generated = generate_image(
            text=gen_text,
            pictogram=gen_picto,
            size=FORMATS[gen_format],
            background=BACKGROUNDS[gen_background],
            ink=COLORS[gen_color]
        )

        st.image(generated, caption="Aperçu du visuel", width="stretch")

        if st.button("➕ Créer une scène avec ce visuel", width="stretch"):
            stored_image = save_generated(
                generated,
                gen_text or CAPTIONS.get(gen_picto, "visuel")
            )
            scene_title = gen_text.strip() or CAPTIONS.get(gen_picto, "Visuel")

            add_scene(scene_title, 2.0, STYLES[0], stored_image)

            st.success(f"Scène « {scene_title} » créée avec le visuel généré.")
            st.rerun()
    else:
        st.info("Saisissez un texte ou choisissez un pictogramme pour voir l'aperçu.")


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
                list(STYLES),
                disabled=st.session_state.is_playing
            )
            new_image = image_selector(
                "Image de la scène",
                current="assets/images/Nur.jpeg",
                disabled=st.session_state.is_playing
            )

        new_caption = st.text_input(
            "Titre affiché dans la vidéo (optionnel)",
            value="",
            disabled=st.session_state.is_playing
        )
        new_narration = st.text_area(
            "Narration (voix off, optionnel)",
            value="",
            height=90,
            disabled=st.session_state.is_playing
        )
        new_audio = st.file_uploader(
            "Voix off importée (facultatif — remplace la narration ci-dessus)",
            type=["mp3", "wav", "m4a", "ogg", "aac", "flac"],
            key="new_scene_audio",
            disabled=st.session_state.is_playing
        )

        submitted = st.form_submit_button(
            "✅ Ajouter la scène au Storyboard",
            disabled=st.session_state.is_playing
        )

        if submitted:
            if not new_title.strip():
                st.error("Le titre de la scène ne peut pas être vide.")
            elif not new_image:
                st.error("Choisissez une image pour la scène.")
            else:
                stored_audio = ""

                if new_audio is not None:
                    try:
                        stored_audio = store_audio(
                            new_audio.getvalue(),
                            new_audio.name
                        )
                    except ProjectError as exc:
                        st.error(str(exc))
                        stored_audio = None

                if stored_audio is not None:
                    add_scene(
                        new_title.strip(),
                        new_duration,
                        new_style,
                        new_image,
                        caption=new_caption,
                        narration=new_narration,
                        audio=stored_audio
                    )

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

                if scene.get("caption"):
                    st.caption(f"🖊 {scene['caption'][:42]}")

                if scene.get("narration") and not scene.get("audio"):
                    st.caption(f"🔊 {scene['narration'][:42]}")

                if scene.get("audio"):
                    st.caption("🎧 Voix off importée")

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
                        persist()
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
                        persist()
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
                            persist()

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
    "SKRIBO Studio — générateur de visuels et voix off importée"
)