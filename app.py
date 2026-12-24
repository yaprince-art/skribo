"""SKRIBO Studio — interface Streamlit.

Trois onglets seulement :
  1. Labo        — les matières premières : images, voix off, nouveaux visuels
  2. Scènes      — le storyboard : cartes, réglages, découpe de la voix
  3. Réalisateur — lire le film complet (avec son) et l'exporter
"""

import copy
import json
from pathlib import Path

import streamlit as st

from core.audio_track import (
    audio_duration,
    extract_clip,
    silence_cuts,
    waveform,
    waveform_image,
)
from core.generator import (
    BACKGROUNDS,
    CAPTIONS,
    COLORS,
    FORMATS,
    PICTOGRAM_CHOICES,
    generate_image,
    save_generated,
)
from core.paths import OUTPUT_DIR, TEMP_DIR, describe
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
        st.session_state.voice = loaded_project.get("voice", {"audio": "", "cuts": []})
        st.session_state.project_notice = f"Projet « {loaded_project['name']} » rechargé."
    else:
        st.session_state.scenes = copy.deepcopy(DEFAULT_SCENES)
        st.session_state.project_name = "Mon film"
        st.session_state.project_slug = None
        st.session_state.project_saved_at = None
        st.session_state.project_transition = "cut"
        st.session_state.voice = {"audio": "", "cuts": []}
        st.session_state.project_notice = None

if "project_error" not in st.session_state:
    st.session_state.project_error = None

if "project_transition" not in st.session_state:
    st.session_state.project_transition = "cut"

if "voice" not in st.session_state:
    st.session_state.voice = {"audio": "", "cuts": []}

if "editing_scene_id" not in st.session_state:
    st.session_state.editing_scene_id = None

if "export_result" not in st.session_state:
    st.session_state.export_result = None

if "export_signature" not in st.session_state:
    st.session_state.export_signature = None


# ============================================================
# PROJET — SAUVEGARDE ET CHARGEMENT
# ============================================================

def persist():
    """Enregistre le projet courant. Retourne True si tout va bien."""
    try:
        infos = save_project(
            st.session_state.project_name,
            st.session_state.scenes,
            slug=st.session_state.project_slug,
            transition=st.session_state.project_transition,
            voice=st.session_state.voice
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
    st.session_state.voice = project.get("voice", {"audio": "", "cuts": []})
    st.session_state.editing_scene_id = None
    st.session_state.export_result = None
    st.session_state.export_signature = None
    st.session_state.project_notice = f"Projet « {project['name']} » ouvert."


def add_scene(title, duration, style, image, caption=""):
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
        "audio": "",
        "audio_start": 0.0,
        "audio_end": None
    }

    scenes.append(scene)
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


# ------------------------------------------------------------------
# Audio : durées mises en cache, segments
# ------------------------------------------------------------------

@st.cache_data(show_spinner=False)
def _audio_total(path, mtime, size):
    return audio_duration(path)


@st.cache_data(show_spinner=False)
def _peaks(path, mtime, size):
    return waveform(path)


def audio_total(path):
    """Durée d'un fichier audio (cache par chemin + date + taille)."""
    p = Path(str(path or ""))

    if not p.exists():
        return 0.0

    try:
        stat = p.stat()
        return float(_audio_total(str(p), stat.st_mtime, stat.st_size))
    except Exception:
        return 0.0


def scene_voice_length(scene):
    """Durée du segment de voix d'une scène."""
    path = scene.get("audio")

    if not path:
        return 0.0

    total = audio_total(path)
    start = max(0.0, float(scene.get("audio_start") or 0.0))
    end = scene.get("audio_end")
    end = total if end is None else min(float(end), total)

    return max(0.0, end - start)


def voice_segments(voice, total):
    """Segments [(début, fin)] découpés par les points de coupe."""
    cuts = sorted(cut for cut in voice.get("cuts", []) if 0 < cut < total)

    segments = []
    start = 0.0

    for cut in cuts:
        segments.append((start, cut))
        start = cut

    segments.append((start, total))
    return segments


def play_segment(source, start, end, label):
    """Bouton d'écoute d'un extrait audio."""
    if st.button(label, key=f"listen_{label}_{start}"):
        destination = TEMP_DIR / "ecoute.wav"

        try:
            extract_clip(source, start, end, destination)
        except Exception as exc:
            st.error(f"Lecture impossible : {exc}")
        else:
            st.audio(str(destination))


# ============================================================
# BARRE LATÉRALE — PROJET
# ============================================================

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
                infos = save_project(
                    new_name,
                    st.session_state.scenes,
                    transition=st.session_state.project_transition,
                    voice=st.session_state.voice
                )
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

        # Suppression en deux temps, hors widget (Streamlit interdit de
        # modifier la clé d'un widget déjà instancié).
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
        st.session_state.project_transition = "cut"
        st.session_state.voice = {"audio": "", "cuts": []}
        st.session_state.editing_scene_id = None
        st.session_state.export_result = None
        st.session_state.export_signature = None
        st.session_state.project_notice = (
            "Nouveau projet : les modifications seront enregistrées automatiquement."
        )
        st.rerun()


# ============================================================
# EN-TÊTE
# ============================================================

logo = Path("assets/images/logo.png")

col1, col2 = st.columns([1, 5])

with col1:
    if logo.exists():
        st.image(str(logo), width=80)

with col2:
    st.title("SKRIBO Studio")
    st.caption("Un trait. Une scène. Une histoire.")

st.divider()


# ============================================================
# FORMULAIRE COMMUN D'AJOUT DE SCÈNE
# ============================================================

def add_scene_form(prefix):
    with st.form(f"{prefix}_add_scene_form"):
        col_f1, col_f2 = st.columns(2)

        with col_f1:
            new_title = st.text_input(
                "Titre de la scène",
                value="Nouvelle scène",
                key=f"{prefix}_title"
            )
            new_duration = st.number_input(
                "Durée (secondes)",
                min_value=0.5,
                step=0.5,
                value=2.0,
                key=f"{prefix}_duration"
            )

        with col_f2:
            new_style = st.selectbox(
                "Style",
                list(STYLES),
                key=f"{prefix}_style"
            )
            new_image = image_selector(
                "Image de la scène",
                current="assets/images/Nur.jpeg",
                key=f"{prefix}_image"
            )

        new_caption = st.text_input(
            "Titre affiché dans la vidéo (optionnel)",
            value="",
            key=f"{prefix}_caption"
        )

        submitted = st.form_submit_button("✅ Ajouter la scène au Storyboard")

    if submitted:
        if not new_title.strip():
            st.error("Le titre de la scène ne peut pas être vide.")
        elif not new_image:
            st.error("Choisissez une image pour la scène.")
        else:
            add_scene(
                new_title.strip(),
                new_duration,
                new_style,
                new_image,
                caption=new_caption
            )
            st.success(f"Scène '{new_title}' ajoutée avec succès !")
            st.rerun()


# ============================================================
# LES TROIS ONGLETS
# ============================================================

tab_labo, tab_scenes, tab_realisateur = st.tabs(
    ["🎨 Labo", "🎬 Scènes", "🎥 Réalisateur"]
)


# ============================================================
# ONGLET 1 — LABO
# ============================================================

with tab_labo:

    st.subheader("🎨 Labo")
    st.caption("Les matières premières : importer une image, générer un visuel, importer la voix off.")

    st.markdown("#### 📤 Importer une image")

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
            st.image(stored_image, width=260)

            if st.button("➕ Créer une scène avec cette image", width="stretch", key="labo_img_scene"):
                scene_title = (
                    Path(uploaded_file.name).stem.replace("_", " ").strip()
                    or "Nouvelle scène"
                )

                add_scene(scene_title, 2.0, STYLES[0], stored_image)
                st.success(f"Scène « {scene_title} » créée.")
                st.rerun()

    st.divider()
    st.markdown("#### 🎨 Générer un visuel")

    col_gen1, col_gen2 = st.columns(2)

    with col_gen1:
        gen_text = st.text_input("Texte principal", value="", key="gen_text")

    with col_gen2:
        gen_picto = st.selectbox(
            "Pictogramme",
            PICTOGRAM_CHOICES,
            format_func=lambda key: CAPTIONS.get(key, key),
            key="gen_picto"
        )

    col_gen3, col_gen4, col_gen5 = st.columns(3)

    with col_gen3:
        gen_format = st.selectbox("Format", list(FORMATS), key="gen_format")

    with col_gen4:
        gen_color = st.selectbox("Couleur", list(COLORS), key="gen_color")

    with col_gen5:
        gen_background = st.selectbox("Fond", list(BACKGROUNDS), key="gen_background")

    if gen_text.strip() or gen_picto != "aucun":
        generated = generate_image(
            text=gen_text,
            pictogram=gen_picto,
            size=FORMATS[gen_format],
            background=BACKGROUNDS[gen_background],
            ink=COLORS[gen_color]
        )

        st.image(generated, caption="Aperçu du visuel", width="stretch")

        if st.button("➕ Créer une scène avec ce visuel", width="stretch", key="labo_gen_scene"):
            stored_generated = save_generated(
                generated,
                gen_text or CAPTIONS.get(gen_picto, "visuel")
            )
            scene_title = gen_text.strip() or CAPTIONS.get(gen_picto, "Visuel")

            add_scene(scene_title, 2.0, STYLES[0], stored_generated)

            st.success(f"Scène « {scene_title} » créée avec le visuel généré.")
            st.rerun()
    else:
        st.info("Saisissez un texte ou choisissez un pictogramme pour voir l'aperçu.")

    st.divider()
    st.markdown("#### 🎙 Importer la voix off")
    st.caption(
        "Un seul fichier pour tout le film : le découpage en segments se fait "
        "dans l'onglet Scènes."
    )

    voice_upload = st.file_uploader(
        "Fichier audio",
        type=["mp3", "wav", "m4a", "ogg", "aac", "flac", "opus"],
        key="labo_voice_upload"
    )

    if voice_upload is not None:
        try:
            stored_audio = store_audio(voice_upload.getvalue(), voice_upload.name)
        except ProjectError as exc:
            st.error(str(exc))
        else:
            if st.session_state.voice.get("audio") != stored_audio:
                st.session_state.voice = {"audio": stored_audio, "cuts": []}
                persist()
                st.rerun()

    if st.session_state.voice.get("audio"):
        voice_path = st.session_state.voice["audio"]
        total_voice = audio_total(voice_path)

        st.caption(f"Voix off : {Path(voice_path).name} — {total_voice:.1f} s")
        st.audio(voice_path)

        if st.button("🗑 Retirer la voix off", key="labo_remove_voice"):
            st.session_state.voice = {"audio": "", "cuts": []}

            for scene in st.session_state.scenes:
                scene["audio"] = ""
                scene["audio_start"] = 0.0
                scene["audio_end"] = None

            persist()
            st.rerun()

    st.divider()
    st.markdown("#### ➕ Ajouter une scène")
    add_scene_form("labo")


# ============================================================
# ONGLET 2 — SCÈNES
# ============================================================

with tab_scenes:

    st.subheader("🎬 Scènes")
    st.caption("Le storyboard : les visuels, leur durée, et la voix qui les accompagne.")

    col_t1, col_t2 = st.columns([1, 1])

    with col_t1:
        transition_choice = st.selectbox(
            "Transition entre les scènes",
            ["cut", "fade"],
            index=0 if st.session_state.project_transition == "cut" else 1,
            format_func=lambda value: "Coupure" if value == "cut" else "Fondu",
            key=f"scene_transition_{st.session_state.project_slug}"
        )

        if transition_choice != st.session_state.project_transition:
            st.session_state.project_transition = transition_choice
            persist()

    with col_t2:
        style_name = st.selectbox("Style de toutes les scènes", list(STYLES), key="global_style")

        if st.button("Appliquer ce style à toutes les scènes", width="stretch"):
            for scene in st.session_state.scenes:
                scene["style"] = style_name

            persist()
            st.rerun()

    st.divider()

    # ----------------------------------------------------------
    # Voix off : forme d'onde, points de coupe, segments
    # ----------------------------------------------------------

    voice = st.session_state.voice
    voice_path = voice.get("audio", "")

    if voice_path and Path(voice_path).exists():
        total_voice = audio_total(voice_path)

        if total_voice > 0:
            cuts = sorted(cut for cut in voice.get("cuts", []) if 0 < cut < total_voice)
            segments = voice_segments(voice, total_voice)

            st.markdown("#### 🎙 Voix off")
            st.caption(
                f"{len(cuts) + 1} segment(s) · durée totale {total_voice:.1f} s. "
                "Les traits rouges sont les points de coupe."
            )

            stat = Path(voice_path).stat()
            peaks = _peaks(voice_path, stat.st_mtime, stat.st_size)

            st.image(
                waveform_image(peaks, cuts=cuts, duration=total_voice),
                width="stretch"
            )

            col_v1, col_v2 = st.columns(2)

            with col_v1:
                if st.button("✂️ Couper aux silences", width="stretch", key="cut_silences"):
                    try:
                        proposed = silence_cuts(voice_path)
                    except Exception as exc:
                        st.error(f"Détection impossible : {exc}")
                    else:
                        kept = sorted({round(c, 2) for c in proposed if 0 < c < total_voice})

                        if kept:
                            st.session_state.voice["cuts"] = kept
                            persist()
                            st.rerun()
                        else:
                            st.info("Aucun silence détecté dans cette voix off.")

            with col_v2:
                if st.button("🧹 Effacer les coupes", width="stretch", key="clear_cuts"):
                    st.session_state.voice["cuts"] = []
                    persist()
                    st.rerun()

            with st.form("add_cut_form"):
                new_cut = st.number_input(
                    "Couper à (secondes)",
                    min_value=0.1,
                    max_value=float(max(0.1, total_voice - 0.1)),
                    step=0.1,
                    value=float(round(total_voice / 2, 1)),
                    key="new_cut_position"
                )

                if st.form_submit_button("➕ Ajouter une coupe"):
                    st.session_state.voice["cuts"] = sorted(
                        set(cuts) | {round(float(new_cut), 2)}
                    )
                    persist()
                    st.rerun()

            for index, cut in enumerate(cuts):
                col_c1, col_c2 = st.columns([4, 1])
                col_c1.write(f"Coupe {index + 1} — {cut:.2f} s")

                if col_c2.button("🗑", key=f"del_cut_{index}"):
                    remaining = [value for value in cuts if value != cut]
                    st.session_state.voice["cuts"] = remaining
                    persist()
                    st.rerun()

            for index, (start, end) in enumerate(segments, start=1):
                play_segment(
                    voice_path,
                    start,
                    end,
                    f"▶ Écouter le segment {index} ({start:.1f} → {end:.1f} s)"
                )

            if st.button(
                "🎯 Répartir ces segments sur les scènes",
                type="primary",
                width="stretch",
                key="apply_segments"
            ):
                for index, scene in enumerate(st.session_state.scenes):
                    if index < len(segments):
                        scene["audio"] = voice_path
                        scene["audio_start"] = round(segments[index][0], 3)
                        scene["audio_end"] = round(segments[index][1], 3)
                    else:
                        scene["audio"] = ""
                        scene["audio_start"] = 0.0
                        scene["audio_end"] = None

                persist()
                st.success("Segments répartis : le segment 1 va à la scène 1, etc.")
                st.rerun()
        else:
            st.warning("La voix off importée est illisible ou vide.")
    else:
        st.info("Aucune voix off importée. Importez-la dans l'onglet 🎨 Labo.")

    st.divider()

    # ----------------------------------------------------------
    # Édition d'une scène
    # ----------------------------------------------------------

    is_editing = st.session_state.editing_scene_id is not None

    if is_editing:
        scene_to_edit = next(
            (s for s in st.session_state.scenes if s["id"] == st.session_state.editing_scene_id),
            None
        )

        if scene_to_edit:
            with st.container(border=True):
                st.markdown(f"### ✏️ Modifier : {scene_to_edit['title']}")

                with st.form("edit_scene_form"):
                    col_e1, col_e2 = st.columns(2)

                    with col_e1:
                        edit_title = st.text_input(
                            "Titre de la scène",
                            value=scene_to_edit["title"],
                            key="edit_title"
                        )
                        edit_duration = st.number_input(
                            "Durée (secondes)",
                            min_value=0.5,
                            step=0.5,
                            value=float(scene_to_edit["duration"]),
                            key="edit_duration"
                        )

                    with col_e2:
                        edit_style = st.selectbox(
                            "Style",
                            list(STYLES),
                            index=list(STYLES).index(scene_to_edit["style"]),
                            key="edit_style"
                        )
                        edit_image = image_selector(
                            "Image de la scène",
                            current=scene_to_edit["image"],
                            key="edit_image"
                        )

                    edit_caption = st.text_input(
                        "Titre affiché dans la vidéo (optionnel)",
                        value=scene_to_edit.get("caption", ""),
                        key="edit_caption"
                    )

                    col_submit, col_cancel = st.columns(2)

                    with col_submit:
                        save_edits = st.form_submit_button(
                            "💾 Enregistrer les modifications",
                            width="stretch"
                        )

                    with col_cancel:
                        cancel_edits = st.form_submit_button(
                            "❌ Annuler",
                            width="stretch"
                        )

                if save_edits:
                    if not edit_title.strip():
                        st.error("Le titre de la scène ne peut pas être vide.")
                    elif not edit_image:
                        st.error("Choisissez une image pour la scène.")
                    else:
                        scene_to_edit["title"] = edit_title.strip()
                        scene_to_edit["duration"] = float(edit_duration)
                        scene_to_edit["style"] = edit_style
                        scene_to_edit["image"] = edit_image
                        scene_to_edit["caption"] = edit_caption.strip()

                        st.session_state.editing_scene_id = None
                        persist()

                        st.success(f"Scène '{edit_title}' mise à jour.")
                        st.rerun()

                if cancel_edits:
                    st.session_state.editing_scene_id = None
                    st.rerun()
        else:
            st.warning("La scène à modifier n'a pas été trouvée.")
            st.session_state.editing_scene_id = None

    with st.expander("➕ Ajouter une scène"):
        add_scene_form("scenes")

    # ----------------------------------------------------------
    # Cartes des scènes
    # ----------------------------------------------------------

    scenes = st.session_state.scenes
    total_scenes = len(scenes)
    MAX_COLS_PER_ROW = 4

    if total_scenes > 0:
        for row_start in range(0, total_scenes, MAX_COLS_PER_ROW):
            row_scenes = scenes[row_start: row_start + MAX_COLS_PER_ROW]
            cols = st.columns(len(row_scenes))

            for col_idx, (col, scene) in enumerate(zip(cols, row_scenes)):
                actual_index = row_start + col_idx

                with col:
                    with st.container(border=True):
                        image_path = Path(scene["image"])

                        if image_path.exists():
                            st.image(str(image_path), width="stretch")
                        else:
                            st.warning("Miniature introuvable")

                        st.markdown(f"**{scene['title']}**")
                        st.caption(f"📍 {actual_index + 1} / {total_scenes}")
                        st.caption(f"⏱ {scene['duration']} s · ✏️ {scene['style']}")

                        if scene.get("caption"):
                            st.caption(f"🖊 {scene['caption'][:42]}")

                        if scene.get("audio"):
                            voice_length = scene_voice_length(scene)

                            st.caption(
                                f"🎙 Voix : {voice_length:.1f} s · scène : {scene['duration']} s"
                            )

                            if st.button(
                                "⏱ Ajuster la durée à la voix",
                                key=f"fit_audio_{scene['id']}",
                                width="stretch"
                            ):
                                scene["duration"] = round(voice_length + 0.25, 2)
                                persist()
                                st.rerun()

                            play_segment(
                                scene["audio"],
                                float(scene.get("audio_start") or 0.0),
                                scene["audio_end"] if scene.get("audio_end") is not None
                                else scene_voice_length(scene) + float(scene.get("audio_start") or 0.0),
                                f"▶ Écouter la voix — {scene['id']}"
                            )

                        col_left, col_right = st.columns(2)

                        with col_left:
                            if st.button(
                                "⬅️",
                                key=f"move_left_{scene['id']}",
                                disabled=actual_index == 0,
                                help="Déplacer la scène vers la gauche (précédente)",
                                width="stretch"
                            ):
                                scenes[actual_index - 1], scenes[actual_index] = (
                                    scenes[actual_index], scenes[actual_index - 1]
                                )
                                persist()
                                st.rerun()

                        with col_right:
                            if st.button(
                                "➡️",
                                key=f"move_right_{scene['id']}",
                                disabled=actual_index == total_scenes - 1,
                                help="Déplacer la scène vers la droite (suivante)",
                                width="stretch"
                            ):
                                scenes[actual_index + 1], scenes[actual_index] = (
                                    scenes[actual_index], scenes[actual_index + 1]
                                )
                                persist()
                                st.rerun()

                        if st.button(
                            "✏️ Modifier",
                            key=f"edit_scene_{scene['id']}",
                            width="stretch"
                        ):
                            st.session_state.editing_scene_id = scene["id"]
                            st.rerun()

                        delete_key = f"delete_confirm_{scene['id']}"

                        if delete_key not in st.session_state:
                            st.session_state[delete_key] = False

                        if st.button(
                            "⚠️ Supprimer",
                            key=f"delete_warn_{scene['id']}",
                            width="stretch"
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
                                    st.session_state[delete_key] = False
                                    persist()

                                    st.success(f"Scène '{scene['title']}' supprimée.")
                                    st.rerun()
    else:
        st.warning("Le storyboard est vide. Ajoutez une scène pour commencer.")


# ============================================================
# ONGLET 3 — RÉALISATEUR
# ============================================================

with tab_realisateur:

    st.subheader("🎥 Réalisateur")
    st.caption("Lire le film complet, avec la voix, puis l'exporter.")

    has_audio = any(scene.get("audio") for scene in scenes)

    col_r1, col_r2 = st.columns([2, 1])

    with col_r1:
        export_name = st.text_input(
            "Nom du film",
            value=st.session_state.project_name,
            key="export_name"
        )

    with col_r2:
        export_fps = st.selectbox(
            "Images / seconde",
            [24, 30],
            index=0,
            key="export_fps"
        )

    with st.expander("⚙️ Options avancées"):
        export_hand = st.checkbox("Main animée", value=True, key="export_hand")

        if has_audio:
            export_speed = 1.0
            st.caption("Vitesse 1× — imposée par la voix off.")
        else:
            export_speed = st.selectbox(
                "Vitesse",
                [1.0, 1.5, 2.0],
                index=0,
                format_func=lambda value: f"{value:g}×",
                key="export_speed"
            )

    launch_export = st.button(
        "🎬 Générer le film",
        type="primary",
        width="stretch",
        disabled=len(scenes) == 0,
        key="launch_export"
    )

    if launch_export:
        film_name = safe_film_name(export_name or "skribo_film")
        target = OUTPUT_DIR / f"{film_name}.mp4"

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
                transition=st.session_state.project_transition,
                speed=export_speed,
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
            st.session_state.export_signature = json.dumps(
                [st.session_state.scenes, st.session_state.project_transition,
                 export_fps, export_hand, export_speed],
                ensure_ascii=False, default=str
            )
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
            width="stretch",
            key="download_mp4"
        )

        st.caption(
            f"📁 {result['path']} — {result['scenes']} scènes · "
            f"{result['frames']} images · {result['fps']} i/s · "
            f"{result['size'][0]}×{result['size'][1]} · "
            f"{result['bytes'] / (1024 * 1024):.1f} Mo"
        )

        if result.get("audio"):
            st.caption("🔊 Piste audio incluse.")

        for adjustment in result.get("adjustments") or []:
            st.info(
                f"Scène « {adjustment['title']} » rallongée de "
                f"{adjustment['from']} s à {adjustment['to']} s "
                f"pour contenir sa voix ({adjustment['audio']} s)."
            )

        current_signature = json.dumps(
            [st.session_state.scenes, st.session_state.project_transition,
             export_fps, export_hand, export_speed],
            ensure_ascii=False, default=str
        )

        if st.session_state.export_signature and current_signature != st.session_state.export_signature:
            st.warning("Le storyboard a changé depuis la génération : régénérez pour voir le résultat à jour.")
    else:
        st.info("Lancez la génération pour lire le film complet.")


# ============================================================
# PIED DE PAGE
# ============================================================

st.divider()
st.caption("SKRIBO Studio — Un trait. Une scène. Une histoire.")
