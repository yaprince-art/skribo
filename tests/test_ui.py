"""Interface Streamlit : écrans et parcours utilisateur."""

import json
from pathlib import Path

import pytest

from conftest import run_app


SCREENS = [
    "app.py",
    "pages/01_Stroke_Lab.py",
    "pages/02_Live_Draw.py",
    "pages/03_Timeline.py",
]


@pytest.mark.parametrize("path", SCREENS)
def test_ecran_se_lance(workspace, path):
    at = run_app(path)

    assert at.exception == [], [str(e.value) for e in at.exception]


def _project():
    return json.loads(Path("projects/mon-film.json").read_text(encoding="utf-8"))


def test_ajout_de_scene(workspace):
    at = run_app()

    next(t for t in at.text_input if t.label == "Titre de la scène").set_value("Ma scène")
    at = next(b for b in at.button if "Ajouter la scène" in b.label).click().run()

    assert at.exception == []
    assert len(at.session_state["scenes"]) == 4
    assert _project()["scenes"][-1]["title"] == "Ma scène"


def test_ajout_sans_titre_refuse(workspace):
    at = run_app()

    next(t for t in at.text_input if t.label == "Titre de la scène").set_value("   ")
    at = next(b for b in at.button if "Ajouter la scène" in b.label).click().run()

    assert len(at.session_state["scenes"]) == 3
    assert any("titre" in error.value.lower() for error in at.error)


def test_modification_de_scene(workspace):
    at = run_app()

    at = next(b for b in at.button if b.key == "edit_scene_1").click().run()
    next(t for t in at.text_input if t.label == "Titre de la scène").set_value("Titre changé")
    at = next(b for b in at.button if "Enregistrer les modifications" in b.label).click().run()

    assert at.exception == []
    assert _project()["scenes"][0]["title"] == "Titre changé"


def test_reorganisation(workspace):
    at = run_app()

    avant = [scene["title"] for scene in at.session_state["scenes"]]
    at = next(b for b in at.button if b.key == "move_right_1").click().run()

    assert [scene["title"] for scene in at.session_state["scenes"]] == [
        avant[1], avant[0], avant[2]
    ]
    assert [scene["title"] for scene in _project()["scenes"]] == [
        avant[1], avant[0], avant[2]
    ]


def test_suppression_demande_deux_clics(workspace):
    at = run_app()

    at = next(b for b in at.button if b.key == "delete_warn_3").click().run()

    assert len(at.session_state["scenes"]) == 3  # premier clic : confirmation

    at = next(b for b in at.button if b.key == "delete_warn_3").click().run()

    assert len(at.session_state["scenes"]) == 2
    assert len(_project()["scenes"]) == 2


def test_derniere_scene_non_supprimable(workspace):
    at = run_app()

    at.session_state["scenes"] = at.session_state["scenes"][:1]
    at = at.run()

    at = next(b for b in at.button if b.key == "delete_warn_1").click().run()
    at = next(b for b in at.button if b.key == "delete_warn_1").click().run()

    assert len(at.session_state["scenes"]) == 1
    assert any("dernière" in error.value.lower() for error in at.error)


def test_enregistrer_sous(workspace):
    at = run_app()

    next(t for t in at.text_input if t.label == "Nom du projet").set_value("Film B")
    at = next(b for b in at.button if "Enregistrer sous ce nom" in b.label).click().run()

    assert at.session_state["project_name"] == "Film B"
    assert Path("projects/film-b.json").exists()


def test_ouverture_d_un_projet(workspace):
    at = run_app()

    # « Enregistrer sous » seul ne crée pas « Mon film » : il faut d'abord
    # enregistrer le projet courant, puis créer une seconde version.
    at = next(b for b in at.button if "Enregistrer maintenant" in b.label).click().run()

    next(t for t in at.text_input if t.label == "Nom du projet").set_value("Film B")
    at = next(b for b in at.button if "Enregistrer sous ce nom" in b.label).click().run()

    options = next(
        box.options for box in at.selectbox if box.label == "Projets enregistrés"
    )
    choix = next(option for option in options if option.startswith("Mon film"))

    next(box for box in at.selectbox if box.label == "Projets enregistrés").set_value(choix)
    at = next(b for b in at.button if "📂 Ouvrir" in b.label).click().run()

    assert at.exception == []
    assert at.session_state["project_name"] == "Mon film"


def test_generateur_cree_une_scene(workspace):
    at = run_app()

    next(t for t in at.text_input if t.label == "Texte principal").set_value("Une idée")
    at = at.run()
    at = next(b for b in at.button if "Créer une scène avec ce visuel" in b.label).click().run()

    derniere = at.session_state["scenes"][-1]

    assert derniere["title"] == "Une idée"
    assert derniere["image"].startswith("assets/generated/")
    assert Path(derniere["image"]).exists()
    assert _project()["scenes"][-1]["image"].startswith("assets/generated/")


def test_previsualisation_affiche_le_visuel(workspace):
    at = run_app()

    avant = len(at.image)
    next(t for t in at.text_input if t.label == "Texte principal").set_value("Aperçu")
    at = at.run()

    assert len(at.image) == avant + 1


def test_suppression_projet_sans_erreur_de_widget(workspace):
    """Régression : StreamlitWidgetAlreadyInstantiatedError à la suppression."""
    at = run_app()

    at = next(b for b in at.button if "Enregistrer maintenant" in b.label).click().run()
    assert Path("projects/mon-film.json").exists()

    at = next(b for b in at.button if "Supprimer ce projet" in b.label).click().run()
    at = next(b for b in at.button if "Confirmer la suppression" in b.label).click().run()

    assert at.exception == []
    assert not Path("projects/mon-film.json").exists()
    assert at.session_state["project_slug"] is None
