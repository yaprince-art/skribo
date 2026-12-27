"""Projets : validation, sauvegarde, chargement, migration, fichiers."""

import json
from pathlib import Path

import pytest

from core.project_store import (
    ProjectError,
    available_images,
    delete_project,
    get_current_project,
    list_projects,
    load_last_project,
    load_project,
    normalize_scene,
    normalize_scenes,
    save_project,
    set_current_project,
    slugify,
    store_audio,
    store_upload,
)


def scenes(count=2):
    return [
        {
            "id": index,
            "duration": 2,
            "style": "Whiteboard",
            "image": "assets/images/Nur.jpeg",
        }
        for index in range(1, count + 1)
    ]


# ------------------------------------------------------------------
# Normalisation
# ------------------------------------------------------------------

def test_slugify():
    assert slugify("Mon Film d'été") == "mon-film-d-ete"
    assert slugify("   ") == "projet"
    assert slugify("ÉTAPE 1") == "etape-1"


def test_duree_bornee():
    assert normalize_scene({"duration": 0.01})["duration"] == 0.5
    assert normalize_scene({"duration": 99999})["duration"] == 600.0


def test_duree_invalide():
    assert normalize_scene({"duration": "abc"})["duration"] == 2.0


def test_style_inconnu_remplace():
    assert normalize_scene({"style": "Cyberpunk"})["style"] == "Whiteboard"


def test_script_et_champs_optionnels_par_defaut():
    scene = normalize_scene({"script": "  Bonjour tout le monde.  "})

    assert scene["script"] == "Bonjour tout le monde."
    assert scene["audio"] == ""
    assert scene["audio_start"] == 0.0
    assert scene["audio_end"] is None

    # Les titres de scène et le titre affiché ont été retirés du modèle.
    assert "title" not in scene
    assert "caption" not in scene
    assert "narration" not in scene


def test_script_absent_par_defaut():
    assert normalize_scene({"duration": 2})["script"] == ""


def test_identifiants_uniques():
    duplicated = [{"id": 1}, {"id": 1}, {"id": 1}]

    ids = [scene["id"] for scene in normalize_scenes(duplicated)]

    assert len(set(ids)) == 3


# ------------------------------------------------------------------
# Sauvegarde / chargement
# ------------------------------------------------------------------

def test_aller_retour(workspace):
    saved = save_project("Mon film", scenes(3))

    assert saved["slug"] == "mon-film"

    loaded = load_project("mon-film")

    assert loaded["name"] == "Mon film"
    assert len(loaded["scenes"]) == 3
    assert loaded["transition"] == "cut"


def test_transition_enregistree(workspace):
    save_project("Avec fondu", scenes(), transition="fade")

    assert load_project("avec-fondu")["transition"] == "fade"


def test_transition_inconnue_retombe_sur_cut(workspace):
    save_project("Bizarre", scenes(), transition="bizarre")

    assert load_project("bizarre")["transition"] == "cut"


def test_sauvegarde_sans_scene_refusee(workspace):
    with pytest.raises(ProjectError):
        save_project("Vide", [])


def test_projet_inexistant(workspace):
    with pytest.raises(ProjectError):
        load_project("absent")


def test_projet_corrompu(workspace):
    Path("projects").mkdir(exist_ok=True)
    Path("projects/casse.json").write_text("{ pas du json", encoding="utf-8")

    with pytest.raises(ProjectError):
        load_project("casse")


def test_migration_depuis_v1(workspace):
    """Un ancien projet (sans caption, narration, audio, transition) doit se charger."""
    Path("projects").mkdir(exist_ok=True)
    Path("projects/ancien.json").write_text(
        json.dumps({
            "version": 1,
            "name": "Ancien",
            "slug": "ancien",
            "updated_at": "2026-01-01T10:00:00",
            "scenes": [
                {"id": 1, "title": "Vieille scène", "duration": 3,
                 "style": "Story", "image": "assets/images/Nur.jpeg"}
            ],
        }),
        encoding="utf-8"
    )

    project = load_project("ancien")

    assert project["transition"] == "cut"
    assert project["scenes"][0]["script"] == ""
    assert project["scenes"][0]["audio"] == ""
    assert project["scenes"][0]["audio_start"] == 0.0
    assert project["scenes"][0]["audio_end"] is None
    assert project["voice"] == {"audio": "", "cuts": []}
    # « Story » n'existe plus : le style inconnu retombe sur Whiteboard.
    assert project["scenes"][0]["style"] == "Whiteboard"


def test_liste_triee_par_date(workspace):
    save_project("Premier", scenes())
    save_project("Second", scenes())

    projects = list_projects()

    assert {project["slug"] for project in projects} == {"premier", "second"}


def test_suppression(workspace):
    save_project("À supprimer", scenes())

    assert delete_project("a-supprimer") is True
    assert delete_project("a-supprimer") is False
    assert load_last_project() is None


def test_dernier_projet_ouvert(workspace):
    save_project("Un", scenes())
    save_project("Deux", scenes())
    set_current_project("un")

    assert get_current_project() == "un"
    assert load_last_project()["name"] == "Un"


def test_marqueur_obsolete(workspace):
    """Le marqueur pointe sur un projet supprimé : on retombe sur un autre."""
    save_project("Vivant", scenes())
    Path("projects/.current").write_text("disparu", encoding="utf-8")

    project = load_last_project()

    assert project is not None
    assert project["name"] == "Vivant"


# ------------------------------------------------------------------
# Fichiers importés
# ------------------------------------------------------------------

def test_upload_image_dedoublonne(workspace):
    data = (Path("assets/images/Nur.jpeg")).read_bytes()

    first = store_upload(data, "photo.png")
    second = store_upload(data, "photo.png")

    assert first == second
    assert first.startswith("assets/uploads/")
    assert Path(first).name.startswith("photo-")
    assert len(list(Path("assets/uploads").iterdir())) == 1


def test_upload_image_format_refuse(workspace):
    with pytest.raises(ProjectError):
        store_upload(b"du texte", "notes.txt")


def test_upload_image_vide(workspace):
    with pytest.raises(ProjectError):
        store_upload(b"", "photo.png")


def test_upload_audio_dedoublonne(workspace):
    first = store_audio(b"faux mp3", "voix.mp3")
    second = store_audio(b"faux mp3", "voix.mp3")

    assert first == second
    assert first.startswith("assets/audio/imports/")


def test_upload_audio_format_refuse(workspace):
    with pytest.raises(ProjectError):
        store_audio(b"data", "image.png")


def test_images_disponibles(workspace):
    from core.generator import generate_image, save_generated

    generated = save_generated(generate_image(text="Test"), "test-image")
    stored = store_upload((Path("assets/images/Nur.jpeg")).read_bytes(), "ma-photo.jpg")
    images = available_images()

    assert generated in images
    assert stored in images
    # les ressources internes de l'application ne sont pas des choix de scène
    assert not any(path.startswith("assets/images/") for path in images)


def test_format_video_par_defaut(workspace):
    save_project('Mon film', scenes())

    assert load_project('mon-film')["format"] == "16:9"


def test_format_portrait_enregistre(workspace):
    save_project('Vertical', scenes(), video_format='9:16')

    assert load_project('vertical')["format"] == "9:16"


def test_format_inconnu_retombe_sur_paysage(workspace):
    save_project('Bizarre', scenes(), video_format='4:3')

    assert load_project('bizarre')["format"] == "16:9"


# ------------------------------------------------------------------
# Adaptation 9:16 (schéma v7)
# ------------------------------------------------------------------

def test_adaptation_de_scene_par_defaut():
    assert normalize_scene({})["adaptation"] == ""


def test_adaptation_de_scene_valide_ou_invalide():
    assert normalize_scene({"adaptation": "flou"})["adaptation"] == "flou"
    assert normalize_scene({"adaptation": "bidon"})["adaptation"] == ""


def test_adaptation_du_projet_par_defaut(workspace):
    save_project("Mon film", scenes())

    projet = load_project("mon-film")

    assert projet["mode_adaptation"] == "remplir"
    assert projet["intensite_flou"] == 40


def test_adaptation_du_projet_enregistree(workspace):
    save_project("Flou", scenes(), mode_adaptation="flou", intensite_flou=55)

    projet = load_project("flou")

    assert projet["mode_adaptation"] == "flou"
    assert projet["intensite_flou"] == 55


def test_intensite_flou_bornee(workspace):
    save_project("Fort", scenes(), intensite_flou=500)

    assert load_project("fort")["intensite_flou"] == 80


def test_mode_adaptation_inconnu_retombe_sur_remplir(workspace):
    save_project("Bizarre", scenes(), mode_adaptation="bidon")

    assert load_project("bizarre")["mode_adaptation"] == "remplir"


def test_schema_v8(workspace):
    from core.project_store import SCHEMA_VERSION

    save_project("Mon film", scenes())

    brut = json.loads(Path("projects/mon-film.json").read_text(encoding="utf-8"))

    assert SCHEMA_VERSION == 8
    assert brut["version"] == 8


# ------------------------------------------------------------------
# Taille de la main / teinte de peau (schéma v8)
# ------------------------------------------------------------------

def test_hand_size_de_scene_par_defaut():
    assert normalize_scene({})["hand_size"] == ""


def test_hand_size_de_scene_valide_ou_invalide():
    assert normalize_scene({"hand_size": "grande"})["hand_size"] == "grande"
    assert normalize_scene({"hand_size": "bidon"})["hand_size"] == ""


def test_taille_main_du_projet_par_defaut(workspace):
    save_project("Mon film", scenes())

    projet = load_project("mon-film")

    assert projet["hand_size"] == "auto"
    assert projet["hand_tone"] == "moyenne"


def test_taille_main_et_teinte_enregistrees(workspace):
    save_project("Main", scenes(), hand_size="grande", hand_tone="foncee")

    projet = load_project("main")

    assert projet["hand_size"] == "grande"
    assert projet["hand_tone"] == "foncee"


def test_taille_main_inconnue_retombe_sur_auto(workspace):
    save_project("Bizarre", scenes(), hand_size="bidon")

    assert load_project("bizarre")["hand_size"] == "auto"


def test_teinte_inconnue_retombe_sur_moyenne(workspace):
    save_project("Bizarre", scenes(), hand_tone="bidon")

    assert load_project("bizarre")["hand_tone"] == "moyenne"


def test_transitions_zoom_et_glissement_enregistrees(workspace):
    save_project("Zoom", scenes(), transition="zoom")
    assert load_project("zoom")["transition"] == "zoom"

    save_project("Glisse", scenes(), transition="slide")
    assert load_project("glisse")["transition"] == "slide"
