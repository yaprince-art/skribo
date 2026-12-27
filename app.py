"""SKRIBO Studio — interface Streamlit.

Trois onglets seulement :
  1. Labo        — les matières premières : images, voix off, nouveaux visuels
  2. Scènes      — le storyboard : cartes, réglages, découpe de la voix
  3. Réalisateur — lire le film complet (avec son) et l'exporter
"""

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
from core.script_import import parse_script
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
from core.scenes import STYLES
from core.image_fit import ADAPTATION_MODES
from core.hand import HAND_TONES, resolve_hand_size
from video_builder import ExportError, build_film, safe_film_name


# ============================================================
# CONFIGURATION
# ============================================================

_icone = Path("assets/images/logo_icone.png")

st.set_page_config(
    page_title="Skribo Studio",
    page_icon=str(_icone) if _icone.exists() else "✏️",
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
        st.session_state.project_format = loaded_project.get("format", "16:9")
        st.session_state.project_adaptation = loaded_project.get("mode_adaptation", "remplir")
        st.session_state.project_blur = loaded_project.get("intensite_flou", 40)
        st.session_state.project_hand_size = loaded_project.get("hand_size", "auto")
        st.session_state.project_hand_tone = loaded_project.get("hand_tone", "moyenne")
        st.session_state.voice = loaded_project.get("voice", {"audio": "", "cuts": []})
        st.session_state.project_notice = f"Projet « {loaded_project['name']} » rechargé."
    else:
        # Aucun projet enregistré : on démarre sur un storyboard vide.
        st.session_state.scenes = []
        st.session_state.project_name = "Mon film"
        st.session_state.project_slug = None
        st.session_state.project_saved_at = None
        st.session_state.project_transition = "cut"
        st.session_state.project_format = "16:9"
        st.session_state.project_adaptation = "remplir"
        st.session_state.project_blur = 40
        st.session_state.project_hand_size = "auto"
        st.session_state.project_hand_tone = "moyenne"
        st.session_state.voice = {"audio": "", "cuts": []}
        st.session_state.project_notice = None

if "project_error" not in st.session_state:
    st.session_state.project_error = None

if "project_transition" not in st.session_state:
    st.session_state.project_transition = "cut"

if "project_format" not in st.session_state:
    st.session_state.project_format = "16:9"

if "project_adaptation" not in st.session_state:
    st.session_state.project_adaptation = "remplir"

if "project_blur" not in st.session_state:
    st.session_state.project_blur = 40

if "project_hand_size" not in st.session_state:
    st.session_state.project_hand_size = "auto"

if "project_hand_tone" not in st.session_state:
    st.session_state.project_hand_tone = "moyenne"

if "labo_epoch" not in st.session_state:
    st.session_state.labo_epoch = 0

VIDEO_SIZES = {"16:9": (1280, 720), "9:16": (1080, 1920)}

ADAPTATION_LABELS = {"remplir": "Remplir", "flou": "Flou", "blanc": "Blanc"}

HAND_SIZE_LABELS = {
    "auto": "Selon le style (auto)",
    "aucune": "Aucune (crayon seul)",
    "moyenne": "Moyenne",
    "grande": "Grande",
}
HAND_TONE_LABELS = {"claire": "Claire", "moyenne": "Moyenne", "foncee": "Foncée"}

TRANSITION_LABELS = {
    "cut": "Coupure",
    "fade": "Fondu",
    "zoom": "Zoom",
    "slide": "Glissement",
}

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
            video_format=st.session_state.project_format,
            mode_adaptation=st.session_state.project_adaptation,
            intensite_flou=st.session_state.project_blur,
            hand_size=st.session_state.project_hand_size,
            hand_tone=st.session_state.project_hand_tone,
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
    st.session_state.project_format = project.get("format", "16:9")
    st.session_state.project_adaptation = project.get("mode_adaptation", "remplir")
    st.session_state.project_blur = project.get("intensite_flou", 40)
    st.session_state.project_hand_size = project.get("hand_size", "auto")
    st.session_state.project_hand_tone = project.get("hand_tone", "moyenne")
    st.session_state.voice = project.get("voice", {"audio": "", "cuts": []})
    st.session_state.editing_scene_id = None
    st.session_state.export_result = None
    st.session_state.export_signature = None
    st.session_state.project_notice = f"Projet « {project['name']} » ouvert."

    reset_project_widgets()


def add_scene(duration, style, image, script=""):
    """Ajoute une scène au storyboard et sauvegarde."""
    scenes = st.session_state.scenes

    new_id = max((scene["id"] for scene in scenes), default=0) + 1

    scene = {
        "id": new_id,
        "duration": float(duration),
        "style": style,
        "image": image,
        "script": str(script or "").strip(),
        "adaptation": "",
        "hand_size": "",
        "audio": "",
        "audio_start": 0.0,
        "audio_end": None
    }

    scenes.append(scene)
    sync_scenes_to_voice()
    persist()

    return scene


def image_choices(current=""):
    """Images proposées dans les formulaires."""
    options = available_images()

    if current and current not in options:
        options = [current] + options

    return options or [""]


def image_selector(label, current="", disabled=False, key=None):
    """Liste déroulante des images disponibles (nom de fichier lisible)."""
    options = image_choices(current)
    index = options.index(current) if current in options else 0

    return st.selectbox(
        label,
        options,
        index=index,
        disabled=disabled,
        key=key,
        format_func=lambda path: Path(path).name if path else "(aucune image)"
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


def voice_boundaries(total, count):
    """Bornes (count + 1) du découpage séquentiel de la voix.

    Les coupes vont toujours dans l'ordre des scènes : la scène i occupe
    [borne i, borne i+1]. Si le nombre de coupes ne correspond plus au
    nombre de scènes (ajout / suppression), on ajuste :
      - scène ajoutée : on coupe le dernier segment en son milieu ;
      - scène supprimée : on retire la dernière coupe.
    """
    voice = st.session_state.voice

    cuts = sorted({
        round(float(cut), 2)
        for cut in voice.get("cuts", [])
        if 0 < float(cut) < total
    })

    wanted = max(0, count - 1)

    # Aucune coupe (voix qui vient d'être importée) : partage à parts égales.
    if not cuts and wanted > 0:
        cuts = [round(total * i / count, 2) for i in range(1, count)]

    while len(cuts) > wanted:
        cuts.pop()

    while len(cuts) < wanted:
        last = cuts[-1] if cuts else 0.0
        cuts.append(round((last + total) / 2, 2))

    voice["cuts"] = cuts

    return [0.0] + cuts + [total]


def sync_scenes_to_voice():
    """Applique le découpage séquentiel de la voix aux scènes."""
    voice = st.session_state.voice
    path = voice.get("audio") or ""

    if not path or not Path(path).exists():
        return

    total = audio_total(path)

    if total <= 0:
        return

    bounds = voice_boundaries(total, len(st.session_state.scenes))

    for index, scene in enumerate(st.session_state.scenes):
        scene["audio"] = path
        scene["audio_start"] = round(bounds[index], 3)
        scene["audio_end"] = round(bounds[index + 1], 3)


def pick_cuts(candidates, total, count):
    """Choisit `count - 1` coupes parmi les silences, au plus près du partage égal."""
    wanted = max(0, count - 1)

    if wanted == 0:
        return []

    candidates = sorted({round(c, 2) for c in candidates if 0 < c < total})
    chosen = []

    for index in range(1, count):
        target = total * index / count
        remaining = [c for c in candidates if c not in chosen]

        if remaining:
            chosen.append(min(remaining, key=lambda c: abs(c - target)))
        else:
            chosen.append(round(target, 2))

    return sorted({round(c, 2) for c in chosen})[:wanted]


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


# Widgets qui gardent en session des valeurs liées au projet précédent.
PROJECT_WIDGET_KEYS = (
    "studio_upload", "labo_voice_upload",
    "gen_text", "gen_picto", "gen_format", "gen_color", "gen_background",
    "labo_duration", "labo_style", "labo_image", "labo_image_file", "labo_script",
    "scenes_duration", "scenes_style", "scenes_image", "scenes_image_file", "scenes_script",
    "global_style", "script_import_text",
    "edit_duration", "edit_style", "edit_image", "edit_image_file", "edit_script",
    "export_name", "export_fps", "export_speed", "export_subtitles",
    "export_adaptation_mode", "export_blur_strength",
    "export_hand_size", "export_hand_tone",
)


def reset_project_widgets():
    """Efface l'état des widgets qui se souviennent du projet précédent.

    Les file_uploaders sont particulièrement tenaces : leur état vit aussi
    côté navigateur, un simple pop ne suffit pas toujours. On change donc
    leur clé via `labo_epoch` pour qu'ils repartent vraiment à vide.
    """
    for key in PROJECT_WIDGET_KEYS:
        st.session_state.pop(key, None)

    # Restes liés aux scènes de l'ancien projet (ids réutilisés après reset).
    for key in list(st.session_state.keys()):
        if str(key).startswith(("delete_confirm_", "cut_end_")):
            st.session_state.pop(key, None)

    st.session_state.labo_epoch = st.session_state.get("labo_epoch", 0) + 1
    st.session_state["imported_uploads"] = set()


def start_blank_project(name):
    """Réinitialise la session sur un projet vide : aucune scène, aucune voix."""
    st.session_state.scenes = []
    st.session_state.project_name = name
    st.session_state.project_slug = None
    st.session_state.project_saved_at = None
    st.session_state.project_transition = "cut"
    st.session_state.project_format = "16:9"
    st.session_state.project_adaptation = "remplir"
    st.session_state.project_blur = 40
    st.session_state.project_hand_size = "auto"
    st.session_state.project_hand_tone = "moyenne"
    st.session_state.voice = {"audio": "", "cuts": []}
    st.session_state.editing_scene_id = None
    st.session_state.export_result = None
    st.session_state.export_signature = None
    st.session_state.selected_scene_id = None

    # Les widgets du Labo gardent leur état en session : on les vide pour que
    # le nouveau projet ne les reprenne pas automatiquement.
    reset_project_widgets()


# ============================================================
# BARRE LATÉRALE — PROJET
# ============================================================

with st.sidebar:

    logo_sombre = Path("assets/images/logo_sombre.png")

    if logo_sombre.exists():
        st.image(str(logo_sombre), width="stretch")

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
                    video_format=st.session_state.project_format,
                    mode_adaptation=st.session_state.project_adaptation,
                    intensite_flou=st.session_state.project_blur,
                    hand_size=st.session_state.project_hand_size,
                    hand_tone=st.session_state.project_hand_tone,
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
                        # Le projet courant vient d'être supprimé : on repart
                        # d'un storyboard vide, sans recréer de fichier.
                        start_blank_project(st.session_state.project_name)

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

        start_blank_project(name)

        st.session_state.project_notice = (
            "Nouveau projet vide : importez des images dans l'onglet 🎨 Labo."
        )
        st.rerun()


# ============================================================
# EN-TÊTE
# ============================================================

logo_clair = Path("assets/images/logo_clair.png")

if logo_clair.exists():
    col_logo, col_tagline = st.columns([1, 2])

    with col_logo:
        st.image(str(logo_clair), width="stretch")

    with col_tagline:
        st.write("")
        st.caption("Un trait. Une scène. Une histoire.")
else:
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
                current="",
                key=f"{prefix}_image"
            )

        new_image_file = st.file_uploader(
            "Ou importer une nouvelle image (facultatif)",
            type=["png", "jpg", "jpeg", "webp"],
            key=f"{prefix}_image_file_{st.session_state.labo_epoch}"
        )

        new_script = st.text_area(
            "Texte de la narration (optionnel)",
            value="",
            height=90,
            key=f"{prefix}_script"
        )

        submitted = st.form_submit_button("✅ Ajouter la scène au Storyboard")

    if submitted:
        image_path = new_image

        if new_image_file is not None:
            try:
                image_path = store_upload(new_image_file.getvalue(), new_image_file.name)
            except ProjectError as exc:
                st.error(str(exc))
                return

        if not image_path:
            st.error("Choisissez une image pour la scène.")
        else:
            add_scene(new_duration, new_style, image_path, script=new_script)
            st.success("Scène ajoutée au storyboard.")
            st.rerun()


# ============================================================
# LES TROIS ONGLETS
# ============================================================

# Le découpage de la voix suit l'ordre des scènes (idempotent).
sync_scenes_to_voice()


tab_labo, tab_scenes, tab_realisateur = st.tabs(
    ["🎨 Labo", "🎬 Scènes", "🎥 Réalisateur"]
)


# ============================================================
# ONGLET 1 — LABO
# ============================================================

with tab_labo:

    st.subheader("🎨 Labo")
    st.caption("Les matières premières : importer une image, générer un visuel, importer la voix off.")

    st.markdown("#### 📤 Importer des images")
    st.caption("Chaque image déposée devient une scène, dans l'ordre.")

    uploaded_files = st.file_uploader(
        "Fichiers image (plusieurs possibles)",
        type=["png", "jpg", "jpeg", "webp"],
        accept_multiple_files=True,
        key=f"studio_upload_{st.session_state.labo_epoch}"
    )

    if "imported_uploads" not in st.session_state:
        st.session_state["imported_uploads"] = set()

    processed_uploads = st.session_state["imported_uploads"]

    if uploaded_files:
        preview_paths = []
        created_count = 0

        for uploaded_file in uploaded_files:
            try:
                stored_image = store_upload(uploaded_file.getvalue(), uploaded_file.name)
            except ProjectError as exc:
                st.error(str(exc))
                continue

            preview_paths.append(stored_image)

            if stored_image in processed_uploads:
                continue

            processed_uploads.add(stored_image)
            add_scene(2.0, STYLES[0], stored_image)
            created_count += 1

        if created_count:
            st.success(f"{created_count} scène(s) créée(s) depuis les images importées.")

        for start in range(0, len(preview_paths), 5):
            cols = st.columns(5)
            for col, path in zip(cols, preview_paths[start:start + 5]):
                with col:
                    st.image(path, width="stretch")
    else:
        st.session_state["imported_uploads"] = set()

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

            add_scene(2.0, STYLES[0], stored_generated)

            st.success("Scène créée avec le visuel généré.")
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
        key=f"labo_voice_upload_{st.session_state.labo_epoch}"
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

    col_t1, col_t2, col_t3 = st.columns([1, 1, 1])

    with col_t1:
        transition_choix = list(TRANSITION_LABELS)
        transition_actuelle = st.session_state.project_transition
        if transition_actuelle not in transition_choix:
            transition_actuelle = "cut"

        transition_choice = st.selectbox(
            "Transition entre les scènes",
            transition_choix,
            index=transition_choix.index(transition_actuelle),
            format_func=lambda value: TRANSITION_LABELS[value],
            key=f"scene_transition_{st.session_state.project_slug}",
            help="Zoom et Glissement durent 0,5 s. "
                 "Coupure et Fondu gardent leur comportement d'origine."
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

    with col_t3:
        format_choice = st.selectbox(
            "Format de la vidéo",
            ["16:9", "9:16"],
            index=0 if st.session_state.project_format == "16:9" else 1,
            format_func=lambda value: (
                "Paysage 16:9" if value == "16:9" else "Portrait 9:16"
            ),
            key=f"scene_format_{st.session_state.project_slug}"
        )

        if format_choice != st.session_state.project_format:
            st.session_state.project_format = format_choice
            persist()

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
            edit_index = next(
                (i for i, s in enumerate(st.session_state.scenes, start=1)
                 if s["id"] == st.session_state.editing_scene_id),
                0
            )

            with st.container(border=True):
                st.markdown(f"### ✏️ Modifier — Scène {edit_index}")

                with st.form("edit_scene_form"):
                    col_e1, col_e2 = st.columns(2)

                    with col_e1:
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

                    edit_image_file = st.file_uploader(
                        "Ou remplacer par une nouvelle image (facultatif)",
                        type=["png", "jpg", "jpeg", "webp"],
                        key=f"edit_image_file_{st.session_state.labo_epoch}"
                    )

                    edit_script = st.text_area(
                        "Texte de la narration (script)",
                        value=scene_to_edit.get("script", ""),
                        height=120,
                        key="edit_script"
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
                    image_value = edit_image

                    if edit_image_file is not None:
                        try:
                            image_value = store_upload(
                                edit_image_file.getvalue(),
                                edit_image_file.name
                            )
                        except ProjectError as exc:
                            st.error(str(exc))
                            image_value = None

                    if image_value is not None:
                        if not image_value:
                            st.error("Choisissez une image pour la scène.")
                        else:
                            scene_to_edit["duration"] = float(edit_duration)
                            scene_to_edit["style"] = edit_style
                            scene_to_edit["image"] = image_value
                            scene_to_edit["script"] = edit_script.strip()

                            st.session_state.editing_scene_id = None
                            persist()

                            st.success(f"Scène {edit_index} mise à jour.")
                            st.rerun()

                if cancel_edits:
                    st.session_state.editing_scene_id = None
                    st.rerun()
        else:
            st.warning("La scène à modifier n'a pas été trouvée.")
            st.session_state.editing_scene_id = None

    with st.expander("➕ Ajouter une scène"):
        add_scene_form("scenes")

    with st.expander("📋 Importer un script complet"):
        st.caption(
            "Collez votre script scénarisé (SCENE 1 / Narration : ...). "
            "Chaque bloc remplira le texte de la scène correspondante."
        )

        script_import = st.text_area(
            "Script scénarisé",
            value="",
            height=200,
            key="script_import_text"
        )

        if st.button("📋 Répartir ce script dans les scènes", key="apply_full_script"):
            blocks = parse_script(script_import)

            if not blocks:
                st.error("Aucun texte détecté dans le script.")
            elif len(blocks) != len(st.session_state.scenes):
                st.error(
                    f"Le script contient {len(blocks)} scène(s), "
                    f"le storyboard en a {len(st.session_state.scenes)}."
                )
            else:
                for scene, block in zip(st.session_state.scenes, blocks):
                    scene["script"] = block

                persist()
                st.session_state.project_notice = "Script réparti dans les scènes."
                st.rerun()

    # ----------------------------------------------------------
    # Cartes des scènes
    # ----------------------------------------------------------

    scenes = st.session_state.scenes
    total_scenes = len(scenes)

    ids = [scene["id"] for scene in scenes]

    if st.session_state.get("selected_scene_id") not in ids:
        st.session_state.selected_scene_id = ids[0] if ids else None

    selected_id = st.session_state.selected_scene_id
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

                        st.markdown(f"**Scène {actual_index + 1}**")
                        st.caption(f"⏱ {scene['duration']} s · ✏️ {scene['style']}")

                        if scene.get("script"):
                            st.caption(f"📝 {scene['script'][:60]}")

                        adaptation_options = ["", *ADAPTATION_MODES]
                        current_adaptation = scene.get("adaptation") or ""

                        if current_adaptation not in adaptation_options:
                            current_adaptation = ""

                        chosen_adaptation = st.selectbox(
                            "Adaptation 9:16",
                            adaptation_options,
                            index=adaptation_options.index(current_adaptation),
                            format_func=lambda value: (
                                "Hériter du réglage global"
                                if value == ""
                                else ADAPTATION_LABELS[value]
                            ),
                            key=(
                                f"scene_adaptation_{st.session_state.project_slug}"
                                f"_{scene['id']}"
                            ),
                            help="Par défaut la scène suit le mode choisi dans le Réalisateur."
                        )

                        if chosen_adaptation != current_adaptation:
                            scene["adaptation"] = chosen_adaptation
                            persist()

                        hand_size_options = ["", "aucune", "moyenne", "grande"]
                        current_scene_hand = scene.get("hand_size") or ""

                        if current_scene_hand not in hand_size_options:
                            current_scene_hand = ""

                        chosen_scene_hand = st.selectbox(
                            "Taille de la main",
                            hand_size_options,
                            index=hand_size_options.index(current_scene_hand),
                            format_func=lambda value: (
                                "Hériter du réglage global"
                                if value == ""
                                else HAND_SIZE_LABELS[value]
                            ),
                            key=(
                                f"scene_hand_{st.session_state.project_slug}"
                                f"_{scene['id']}"
                            ),
                            help="Par défaut la scène suit le réglage du Réalisateur."
                        )

                        if chosen_scene_hand != current_scene_hand:
                            scene["hand_size"] = chosen_scene_hand
                            persist()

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

                        if scene["id"] == selected_id:
                            st.markdown("✅ **Scène sélectionnée**")
                        elif st.button(
                            "🎯 Sélectionner",
                            key=f"select_scene_{scene['id']}",
                            width="stretch"
                        ):
                            st.session_state.selected_scene_id = scene["id"]
                            st.rerun()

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
                                sync_scenes_to_voice()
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
                                sync_scenes_to_voice()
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
                                    sync_scenes_to_voice()
                                    persist()

                                    st.success(f"Scène {actual_index + 1} supprimée.")
                                    st.rerun()
    else:
        st.warning("Le storyboard est vide. Ajoutez une scène pour commencer.")

    # ----------------------------------------------------------
    # Voix off — placée SOUS les scènes
    # ----------------------------------------------------------

    st.divider()
    st.markdown("#### 🎙 Voix off — découpage")

    voice = st.session_state.voice
    voice_path = voice.get("audio", "")

    if not voice_path or not Path(voice_path).exists():
        st.info("Aucune voix off importée. Importez-la dans l'onglet 🎨 Labo.")
    else:
        total_voice = audio_total(voice_path)

        if total_voice <= 0:
            st.warning("La voix off importée est illisible ou vide.")
        elif not scenes:
            st.info("Ajoutez d'abord une scène.")
        else:
            bounds = voice_boundaries(total_voice, total_scenes)
            selected_index = ids.index(selected_id) if selected_id in ids else 0
            start, end = bounds[selected_index], bounds[selected_index + 1]

            st.caption(
                "Sélectionnez une scène ci-dessus : sa portion de voix s'allume. "
                "Le découpage suit l'ordre des scènes."
            )

            stat = Path(voice_path).stat()
            peaks = _peaks(voice_path, stat.st_mtime, stat.st_size)

            st.image(
                waveform_image(
                    peaks,
                    cuts=voice["cuts"],
                    duration=total_voice,
                    highlight=(start, end)
                ),
                width="stretch"
            )

            selected_scene = scenes[selected_index]

            st.markdown(
                f"**Scène {selected_index + 1}** — "
                f"voix de {start:.1f} s à {end:.1f} s ({end - start:.1f} s)"
            )

            if selected_index < total_scenes - 1:
                with st.form("cut_form"):
                    new_end = st.number_input(
                        "Fin de la voix de cette scène (secondes)",
                        min_value=round(start + 0.1, 2),
                        max_value=round(total_voice - 0.1, 2),
                        value=float(round(end, 2)),
                        step=0.1,
                        key=f"cut_end_{selected_id}_{round(end, 2)}"
                    )

                    if st.form_submit_button("✂️ Appliquer cette coupe"):
                        cuts = list(voice["cuts"])
                        new_value = round(float(new_end), 2)

                        if (
                            selected_index < len(cuts) - 1
                            and new_value >= cuts[selected_index + 1]
                        ):
                            # On dépasse la borne suivante : on répartit le reste.
                            cuts[selected_index] = new_value
                            remaining = len(cuts) - selected_index - 1

                            for step in range(1, remaining + 1):
                                cuts[selected_index + step] = round(
                                    new_value
                                    + (total_voice - new_value) * step / (remaining + 1),
                                    2
                                )
                        else:
                            cuts[selected_index] = new_value

                        voice["cuts"] = sorted(cuts)
                        sync_scenes_to_voice()
                        persist()
                        st.rerun()
            else:
                st.caption("Dernière scène : sa voix va jusqu'à la fin du fichier.")

            col_a, col_b = st.columns(2)

            with col_a:
                play_segment(voice_path, start, end, "▶ Écouter ce segment")

            with col_b:
                if st.button(
                    "⏱ Ajuster la durée de cette scène",
                    key="fit_selected_scene",
                    width="stretch"
                ):
                    selected_scene["duration"] = round(end - start + 0.25, 2)
                    persist()
                    st.rerun()

            col_c1, col_c2 = st.columns(2)

            with col_c1:
                if st.button("✂️ Couper aux silences", width="stretch", key="cut_silences"):
                    try:
                        candidates = silence_cuts(voice_path)
                    except Exception as exc:
                        st.error(f"Détection impossible : {exc}")
                    else:
                        picked = pick_cuts(candidates, total_voice, total_scenes)

                        if picked:
                            voice["cuts"] = picked
                            sync_scenes_to_voice()
                            persist()
                            st.rerun()
                        else:
                            st.info("Aucun silence détecté dans cette voix off.")

            with col_c2:
                if st.button("⚖️ Répartir également", width="stretch", key="even_cuts"):
                    voice["cuts"] = [
                        round(total_voice * index / total_scenes, 2)
                        for index in range(1, total_scenes)
                    ]
                    sync_scenes_to_voice()
                    persist()
                    st.rerun()

            if st.button(
                "✂️ Découper la voix selon le script",
                width="stretch",
                key="cut_from_script"
            ):
                scripts = [str(s.get("script") or "").strip() for s in scenes]
                missing = [str(i) for i, text in enumerate(scripts, start=1) if not text]

                if missing:
                    st.error(
                        "Texte de narration manquant pour : "
                        + ", ".join(f"Scène {i}" for i in missing)
                    )
                else:
                    weights = [len(text) for text in scripts]
                    total_chars = sum(weights) or 1

                    try:
                        candidates = silence_cuts(voice_path)
                    except Exception:
                        candidates = []

                    picked = []
                    cumulative = 0

                    for i in range(1, total_scenes):
                        cumulative += weights[i - 1]
                        target = total_voice * cumulative / total_chars

                        if candidates:
                            nearest = min(candidates, key=lambda c: abs(c - target))

                            if abs(nearest - target) <= 2.0:
                                target = nearest

                        picked.append(round(target, 2))

                    for i in range(1, len(picked)):
                        if picked[i] <= picked[i - 1]:
                            picked[i] = round(picked[i - 1] + 0.1, 2)

                    st.session_state.voice["cuts"] = picked
                    sync_scenes_to_voice()
                    persist()
                    st.session_state.project_notice = (
                        "Découpe selon le script appliquée (calée sur les silences)."
                    )
                    st.rerun()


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

    export_subtitles = st.checkbox(
        "Sous-titres (incrustés dans la vidéo)",
        value=False,
        key="export_subtitles",
        help="Utilise le texte de narration de chaque scène (onglet Scènes)."
    )

    # Taille de la main : auto par style, ou forcée ; surcharge par scène.
    def _effective_hand(scene):
        return resolve_hand_size(
            scene.get("style", "Whiteboard"),
            st.session_state.project_hand_size,
            scene.get("hand_size") or ""
        )

    col_h1, col_h2 = st.columns([2, 1])

    with col_h1:
        hand_size_choice = st.selectbox(
            "Taille de la main",
            list(HAND_SIZE_LABELS),
            index=list(HAND_SIZE_LABELS).index(
                st.session_state.project_hand_size
                if st.session_state.project_hand_size in HAND_SIZE_LABELS
                else "auto"
            ),
            format_func=lambda value: HAND_SIZE_LABELS[value],
            key="export_hand_size",
            help="Auto : Grande en Whiteboard, Moyenne en SpeedPaint, "
                 "Aucune (crayon seul) en Colorisation. "
                 "Une scène peut forcer sa taille dans l'onglet Scènes."
        )

        if hand_size_choice != st.session_state.project_hand_size:
            st.session_state.project_hand_size = hand_size_choice
            persist()

    hand_shown = any(
        _effective_hand(scene) != "aucune" for scene in st.session_state.scenes
    )

    if hand_shown:
        with col_h2:
            hand_tone_choice = st.selectbox(
                "Teinte de peau",
                list(HAND_TONES),
                index=list(HAND_TONES).index(
                    st.session_state.project_hand_tone
                    if st.session_state.project_hand_tone in HAND_TONES
                    else "moyenne"
                ),
                format_func=lambda value: HAND_TONE_LABELS[value],
                key="export_hand_tone",
                help="Pour la main illustrée (SpeedPaint et Colorisation)."
            )

            if hand_tone_choice != st.session_state.project_hand_tone:
                st.session_state.project_hand_tone = hand_tone_choice
                persist()

    # Adaptation des images au cadre vertical 1080×1920 (format 9:16 seulement).
    adaptation_mode = None
    blur_strength = int(st.session_state.project_blur)

    if st.session_state.project_format == "9:16":
        scene_forces_blur = any(
            scene.get("adaptation") == "flou"
            for scene in st.session_state.scenes
        )

        col_a1, col_a2 = st.columns([2, 1])

        with col_a1:
            adaptation_choice = st.selectbox(
                "Mode d'adaptation 9:16",
                list(ADAPTATION_MODES),
                index=list(ADAPTATION_MODES).index(
                    st.session_state.project_adaptation
                    if st.session_state.project_adaptation in ADAPTATION_MODES
                    else "remplir"
                ),
                format_func=lambda value: ADAPTATION_LABELS[value],
                key="export_adaptation_mode",
                help="Comment chaque image remplit le cadre vertical 1080×1920. "
                     "Une scène peut forcer son propre mode dans l'onglet Scènes."
            )

            if adaptation_choice != st.session_state.project_adaptation:
                st.session_state.project_adaptation = adaptation_choice
                persist()

        if st.session_state.project_adaptation == "flou" or scene_forces_blur:
            with col_a2:
                blur_value = st.slider(
                    "Intensité du flou",
                    min_value=0,
                    max_value=80,
                    value=int(st.session_state.project_blur),
                    step=1,
                    key="export_blur_strength"
                )

            if int(blur_value) != st.session_state.project_blur:
                st.session_state.project_blur = int(blur_value)
                persist()

            blur_strength = int(blur_value)

        adaptation_mode = st.session_state.project_adaptation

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
                size=VIDEO_SIZES[st.session_state.project_format],
                transition=st.session_state.project_transition,
                speed=export_speed,
                subtitles=export_subtitles,
                adaptation=adaptation_mode,
                intensite_flou=blur_strength,
                hand_size=st.session_state.project_hand_size,
                hand_tone=st.session_state.project_hand_tone,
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
                 export_fps, export_speed, export_subtitles,
                 st.session_state.project_hand_size, st.session_state.project_hand_tone,
                 st.session_state.project_format,
                 st.session_state.project_adaptation,
                 st.session_state.project_blur],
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
                f"Scène {adjustment['scene']} rallongée de "
                f"{adjustment['from']} s à {adjustment['to']} s "
                f"pour contenir sa voix ({adjustment['audio']} s)."
            )

        current_signature = json.dumps(
            [st.session_state.scenes, st.session_state.project_transition,
             export_fps, export_speed, export_subtitles,
                 st.session_state.project_hand_size, st.session_state.project_hand_tone,
             st.session_state.project_format,
             st.session_state.project_adaptation,
             st.session_state.project_blur],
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
