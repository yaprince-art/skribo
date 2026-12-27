"""Interface Streamlit : les 3 onglets et les parcours utilisateur."""

import json
from pathlib import Path

import pytest

from conftest import make_audio, run_app


def _project():
    return json.loads(Path("projects/mon-film.json").read_text(encoding="utf-8"))


def _submit(at, form_prefix):
    return next(
        b for b in at.button if form_prefix in (b.key or "")
    )


def _seed_upload():
    """Dépose une image « utilisateur » dans assets/uploads (fixture)."""
    Path("assets/uploads").mkdir(parents=True, exist_ok=True)
    Path("assets/uploads/photo-test.jpeg").write_bytes(
        Path("assets/images/Nur.jpeg").read_bytes()
    )



def _app_with_scenes(count=3):
    """Lance l'app avec un storyboard de count scènes."""
    at = run_app()
    at.session_state["scenes"] = [
        {
            "id": index,
            "duration": 2.0,
            "style": "Whiteboard",
            "image": "assets/images/Nur.jpeg",
            "script": "",
            "audio": "",
            "audio_start": 0.0,
            "audio_end": None,
        }
        for index in range(1, count + 1)
    ]
    at.session_state["selected_scene_id"] = 1
    return at.run()


def test_ecran_se_lance(workspace):
    at = run_app()

    assert at.exception == [], [str(e.value) for e in at.exception]


def test_trois_onglets(workspace):
    at = run_app()

    assert len(at.tabs) == 3


def test_ajout_de_scene_depuis_labo(workspace):
    _seed_upload()
    at = _app_with_scenes()

    next(t for t in at.text_area if (t.key or "") == "labo_script").set_value("Ma narration")
    at = _submit(at, "labo_add_scene_form").click().run()

    assert at.exception == []
    assert len(at.session_state["scenes"]) == 4
    assert _project()["scenes"][-1]["script"] == "Ma narration"


def test_ajout_de_scene_depuis_scenes(workspace):
    _seed_upload()
    at = _app_with_scenes()

    next(t for t in at.text_area if (t.key or "") == "scenes_script").set_value("Autre narration")
    at = _submit(at, "scenes_add_scene_form").click().run()

    assert len(at.session_state["scenes"]) == 4
    assert _project()["scenes"][-1]["script"] == "Autre narration"


def test_ajout_sans_image_refuse(workspace):
    at = _app_with_scenes()

    at = _submit(at, "labo_add_scene_form").click().run()

    assert len(at.session_state["scenes"]) == 3
    assert any("image" in error.value.lower() for error in at.error)


def test_modification_de_scene(workspace):
    at = _app_with_scenes()

    at = next(b for b in at.button if b.key == "edit_scene_1").click().run()
    next(t for t in at.text_area if (t.key or "") == "edit_script").set_value("Nouveau texte")

    at = next(
        b for b in at.button if "Enregistrer les modifications" in b.label
    ).click().run()

    assert at.exception == []
    assert _project()["scenes"][0]["script"] == "Nouveau texte"


def test_reorganisation(workspace):
    at = _app_with_scenes()

    avant = [scene["id"] for scene in at.session_state["scenes"]]
    at = next(b for b in at.button if b.key == "move_right_1").click().run()

    expected = [avant[1], avant[0], avant[2]]

    assert [scene["id"] for scene in at.session_state["scenes"]] == expected
    assert [scene["id"] for scene in _project()["scenes"]] == expected


def test_suppression_demande_deux_clics(workspace):
    at = _app_with_scenes()

    at = next(b for b in at.button if b.key == "delete_warn_3").click().run()

    assert len(at.session_state["scenes"]) == 3  # premier clic : confirmation

    at = next(b for b in at.button if b.key == "delete_warn_3").click().run()

    assert len(at.session_state["scenes"]) == 2
    assert len(_project()["scenes"]) == 2


def test_derniere_scene_non_supprimable(workspace):
    at = _app_with_scenes()

    at.session_state["scenes"] = at.session_state["scenes"][:1]
    at = at.run()

    at = next(b for b in at.button if b.key == "delete_warn_1").click().run()
    at = next(b for b in at.button if b.key == "delete_warn_1").click().run()

    assert len(at.session_state["scenes"]) == 1
    assert any("dernière" in error.value.lower() for error in at.error)


def test_enregistrer_sous(workspace):
    at = _app_with_scenes()

    next(t for t in at.text_input if t.label == "Nom du projet").set_value("Film B")
    at = next(b for b in at.button if "Enregistrer sous ce nom" in b.label).click().run()

    assert at.session_state["project_name"] == "Film B"
    assert Path("projects/film-b.json").exists()


def test_ouverture_d_un_projet(workspace):
    at = _app_with_scenes()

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
    at = _app_with_scenes()

    next(t for t in at.text_input if (t.key or "") == "gen_text").set_value("Une idée")
    at = at.run()
    at = next(b for b in at.button if b.key == "labo_gen_scene").click().run()

    derniere = at.session_state["scenes"][-1]

    assert "une-id" in derniere["image"]
    assert derniere["image"].startswith("assets/generated/")
    assert Path(derniere["image"]).exists()
    assert _project()["scenes"][-1]["image"].startswith("assets/generated/")


def test_previsualisation_affiche_le_visuel(workspace):
    at = run_app()

    avant = len(at.image)
    next(t for t in at.text_input if (t.key or "") == "gen_text").set_value("Aperçu")
    at = at.run()

    assert len(at.image) == avant + 1


def test_suppression_projet_sans_erreur_de_widget(workspace):
    """Régression : StreamlitWidgetAlreadyInstantiatedError à la suppression."""
    at = _app_with_scenes()

    at = next(b for b in at.button if "Enregistrer maintenant" in b.label).click().run()
    assert Path("projects/mon-film.json").exists()

    at = next(b for b in at.button if "Supprimer ce projet" in b.label).click().run()
    at = next(b for b in at.button if "Confirmer la suppression" in b.label).click().run()

    assert at.exception == []
    assert not Path("projects/mon-film.json").exists()
    assert at.session_state["project_slug"] is None


def test_format_video_persiste(workspace):
    at = _app_with_scenes()

    next(s for s in at.selectbox if s.label == "Format de la vidéo").set_value("9:16")
    at = at.run()

    assert at.exception == []
    assert at.session_state["project_format"] == "9:16"
    assert _project()["format"] == "9:16"


def test_format_video_par_defaut(workspace):
    at = run_app()

    assert at.session_state["project_format"] == "16:9"


def test_transition_persistee(workspace):
    at = _app_with_scenes()

    next(
        s for s in at.selectbox if s.label == "Transition entre les scènes"
    ).set_value("fade")
    at = at.run()

    assert at.session_state["project_transition"] == "fade"
    assert _project()["transition"] == "fade"


# ------------------------------------------------------------------
# Voix off : découpage dans l'onglet Scènes
# ------------------------------------------------------------------

def _with_voice(at, path, cuts):
    at.session_state["voice"] = {"audio": str(path), "cuts": list(cuts)}
    return at.run()


def test_la_voix_se_repartit_sur_les_scenes(workspace, tmp_path):
    """Le découpage séquentiel s'applique tout seul, sans bouton « Répartir »."""
    audio = make_audio(tmp_path / "voix.mp3", seconds=1.8)

    at = _app_with_scenes()
    at = _with_voice(at, audio, [0.6, 1.2])

    scenes = at.session_state["scenes"]

    assert scenes[0]["audio"] == str(audio)
    assert scenes[0]["audio_start"] == 0.0
    assert scenes[0]["audio_end"] == pytest.approx(0.6, abs=0.02)

    assert scenes[1]["audio_start"] == pytest.approx(0.6, abs=0.02)
    assert scenes[1]["audio_end"] == pytest.approx(1.2, abs=0.02)

    assert scenes[2]["audio_start"] == pytest.approx(1.2, abs=0.02)

    from core.audio_track import audio_duration

    assert scenes[2]["audio_end"] == pytest.approx(audio_duration(audio), abs=0.02)


def test_selectionner_une_scene_et_deplacer_sa_fin(workspace, tmp_path):
    audio = make_audio(tmp_path / "voix.mp3", seconds=3.0)

    at = _app_with_scenes()
    at = _with_voice(at, audio, [1.0, 2.0])

    # La scène 1 est sélectionnée par défaut ; on passe à la scène 2.
    at = next(b for b in at.button if b.key == "select_scene_2").click().run()

    champ = next(n for n in at.number_input if (n.key or "").startswith("cut_end_2"))
    assert champ.value == pytest.approx(2.0, abs=0.05)

    champ.set_value(2.5)
    at = next(b for b in at.button if "Appliquer cette coupe" in b.label).click().run()

    scenes = at.session_state["scenes"]

    assert scenes[1]["audio_end"] == pytest.approx(2.5, abs=0.05)
    assert scenes[2]["audio_start"] == pytest.approx(2.5, abs=0.05)
    assert scenes[2]["audio_end"] == pytest.approx(3.0, abs=0.05)


def test_sans_coupes_partage_egal(workspace, tmp_path):
    audio = make_audio(tmp_path / "voix.mp3", seconds=1.8)

    at = _app_with_scenes()
    at = _with_voice(at, audio, [])

    from core.audio_track import audio_duration

    total = audio_duration(audio)

    assert at.session_state["voice"]["cuts"] == pytest.approx(
        [total / 3, 2 * total / 3], abs=0.05
    )


def test_import_du_script_complet(workspace):
    at = _app_with_scenes()

    script = (
        "SCRIPT SCENARISE (scène par scène)\n\n"
        "SCENE 1\nNarration : Premier texte.\n\n"
        "SCENE 2\nNarration : Deuxième texte.\n\n"
        "SCENE 3\nNarration : Troisième texte."
    )

    next(t for t in at.text_area if (t.key or "") == "script_import_text").set_value(script)
    at = next(b for b in at.button if b.key == "apply_full_script").click().run()

    assert [s["script"] for s in at.session_state["scenes"]] == [
        "Premier texte.", "Deuxième texte.", "Troisième texte."
    ]
    assert [s["script"] for s in _project()["scenes"]] == [
        "Premier texte.", "Deuxième texte.", "Troisième texte."
    ]


def test_decouper_la_voix_selon_le_script(workspace, tmp_path):
    audio = make_audio(tmp_path / "voix.mp3", seconds=3.0)

    at = _app_with_scenes()
    at.session_state["scenes"][0]["script"] = "x" * 40
    at.session_state["scenes"][1]["script"] = "x" * 80
    at.session_state["scenes"][2]["script"] = "x" * 80
    at = _with_voice(at, audio, [])

    from core.audio_track import audio_duration

    total = audio_duration(audio)

    at = next(b for b in at.button if b.key == "cut_from_script").click().run()

    cuts = at.session_state["voice"]["cuts"]

    assert cuts == pytest.approx([total * 40 / 200, total * 120 / 200], abs=0.05)

    scenes = at.session_state["scenes"]
    assert scenes[0]["audio_end"] == pytest.approx(cuts[0], abs=0.02)
    assert scenes[1]["audio_start"] == pytest.approx(cuts[0], abs=0.02)


def test_ajuster_duree_a_la_voix(workspace, tmp_path):
    audio = make_audio(tmp_path / "voix.mp3", seconds=1.0)

    at = _app_with_scenes()
    at.session_state["scenes"][0]["audio"] = str(audio)
    at.session_state["scenes"][0]["audio_start"] = 0.0
    at.session_state["scenes"][0]["audio_end"] = 1.0
    at = at.run()

    at = next(b for b in at.button if b.key == "fit_audio_1").click().run()

    assert at.session_state["scenes"][0]["duration"] == pytest.approx(1.25, abs=0.02)


# ------------------------------------------------------------------
# Réalisateur
# ------------------------------------------------------------------

@pytest.mark.slow
def test_realisateur_genere_le_film(workspace):
    at = _app_with_scenes()

    at.session_state["scenes"] = [at.session_state["scenes"][0]]
    at.session_state["scenes"][0]["duration"] = 0.5
    next(s for s in at.selectbox if s.label == "Format de la vidéo").set_value("9:16")
    at = at.run()

    at = next(b for b in at.button if b.key == "launch_export").click().run()

    resultat = at.session_state["export_result"]

    assert at.exception == []
    assert resultat is not None
    assert Path(resultat["path"]).exists()
    assert tuple(resultat["size"]) == (1080, 1920)


def test_depart_sans_projet_est_vide(workspace):
    at = run_app()

    assert at.exception == []
    assert at.session_state["scenes"] == []


def test_nouveau_projet_est_vide(workspace):
    at = _app_with_scenes()
    assert len(at.session_state["scenes"]) == 3

    at = next(b for b in at.button if "Nouveau projet" in b.label).click().run()

    assert at.exception == []
    assert at.session_state["scenes"] == []
    assert at.session_state["voice"] == {"audio": "", "cuts": []}


def test_nouveau_projet_vide_les_widgets_du_labo(workspace):
    at = _app_with_scenes()

    next(t for t in at.text_input if (t.key or "") == "gen_text").set_value("Une idée")
    next(t for t in at.text_area if (t.key or "") == "labo_script").set_value("Ancienne narration")
    at = at.run()

    at = next(b for b in at.button if "Nouveau projet" in b.label).click().run()

    assert at.exception == []

    assert [t.value for t in at.text_input if t.key == "gen_text"] == [""]
    assert [t.value for t in at.text_area if t.key == "labo_script"] == [""]
    assert [s.value for s in at.selectbox if s.key == "gen_picto"] == ["aucun"]
    assert [s.value for s in at.selectbox if s.key == "global_style"] == ["Whiteboard"]

    # le nom du film suit le nouveau projet
    assert [t.value for t in at.text_input if t.key == "export_name"] == ["Mon film"]

    # les uploaders ont une nouvelle clé et repartent vraiment vides
    assert at.session_state["labo_epoch"] == 1
    assert at.session_state["studio_upload_1"] == []
    assert "studio_upload_0" not in at.session_state
    assert "delete_confirm_1" not in at.session_state


def test_supprimer_le_projet_courant_vide_le_storyboard(workspace):
    at = _app_with_scenes()
    at = next(b for b in at.button if "Enregistrer maintenant" in b.label).click().run()
    assert Path("projects/mon-film.json").exists()

    at = next(b for b in at.button if "Supprimer ce projet" in b.label).click().run()
    at = next(b for b in at.button if "Confirmer la suppression" in b.label).click().run()

    assert at.exception == []
    assert at.session_state["scenes"] == []
    assert not Path("projects/mon-film.json").exists()


def _format_9_16(at):
    next(s for s in at.selectbox if s.label == "Format de la vidéo").set_value("9:16")
    return at.run()


def test_mode_adaptation_9_16_persiste(workspace):
    at = _format_9_16(_app_with_scenes())

    assert any(s.label == "Mode d'adaptation 9:16" for s in at.selectbox)

    next(s for s in at.selectbox if s.label == "Mode d'adaptation 9:16").set_value("flou")
    at = at.run()

    assert at.exception == []
    assert at.session_state["project_adaptation"] == "flou"
    assert _project()["mode_adaptation"] == "flou"
    assert at.session_state["project_blur"] == 40


def test_mode_adaptation_absent_en_paysage(workspace):
    at = _app_with_scenes()

    assert not any(s.label == "Mode d'adaptation 9:16" for s in at.selectbox)


def test_curseur_flou_seulement_en_mode_flou(workspace):
    at = _format_9_16(_app_with_scenes())

    assert not any(s.label == "Intensité du flou" for s in at.slider)

    next(s for s in at.selectbox if s.label == "Mode d'adaptation 9:16").set_value("flou")
    at = at.run()

    assert any(s.label == "Intensité du flou" for s in at.slider)

    next(s for s in at.slider if s.label == "Intensité du flou").set_value(55)
    at = at.run()

    assert at.exception == []
    assert at.session_state["project_blur"] == 55
    assert _project()["intensite_flou"] == 55


def test_adaptation_par_scene_persistee(workspace):
    at = _app_with_scenes()

    scenes = [s for s in at.selectbox if (s.key or "").startswith("scene_adaptation_")]
    assert len(scenes) == 3

    scenes[0].set_value("blanc")
    at = at.run()

    assert at.exception == []
    assert at.session_state["scenes"][0]["adaptation"] == "blanc"
    assert _project()["scenes"][0]["adaptation"] == "blanc"
    assert _project()["scenes"][1]["adaptation"] == ""


def test_curseur_flou_si_une_scene_force_flou(workspace):
    at = _format_9_16(_app_with_scenes())

    next(
        s for s in at.selectbox if (s.key or "").startswith("scene_adaptation_")
    ).set_value("flou")
    at = at.run()

    assert any(s.label == "Intensité du flou" for s in at.slider)


# ------------------------------------------------------------------
# Taille de la main + teinte de peau
# ------------------------------------------------------------------

def test_taille_main_par_defaut_auto(workspace):
    at = run_app()

    assert at.session_state["project_hand_size"] == "auto"
    assert at.session_state["project_hand_tone"] == "moyenne"


def test_taille_main_persistee(workspace):
    at = _app_with_scenes()

    boite = next(s for s in at.selectbox if (s.key or "") == "export_hand_size")
    assert boite.options == [
        "Selon le style (auto)", "Aucune (crayon seul)", "Moyenne", "Grande"
    ]

    boite.set_value("grande")
    at = at.run()

    assert at.exception == []
    assert at.session_state["project_hand_size"] == "grande"
    assert _project()["hand_size"] == "grande"


def test_taille_main_par_scene_persistee(workspace):
    at = _app_with_scenes()

    scenes_main = [
        s for s in at.selectbox if (s.key or "").startswith("scene_hand_")
    ]
    assert len(scenes_main) == 3

    scenes_main[0].set_value("moyenne")
    at = at.run()

    assert at.exception == []
    assert at.session_state["scenes"][0]["hand_size"] == "moyenne"
    assert _project()["scenes"][0]["hand_size"] == "moyenne"
    assert _project()["scenes"][1]["hand_size"] == ""


def test_teinte_affichee_seulement_si_une_main_est_affichee(workspace):
    at = _app_with_scenes()  # Whiteboard + auto => Grande => une main est là

    assert any((s.key or "") == "export_hand_tone" for s in at.selectbox)

    next(s for s in at.selectbox if (s.key or "") == "export_hand_size").set_value("aucune")
    at = at.run()
    # le projet vient d'être enregistré : son slug change, les clés des
    # widgets par scène sont recréées au rendu suivant.
    at = at.run()

    assert not any((s.key or "") == "export_hand_tone" for s in at.selectbox)

    # une scène qui force Grande : la main (et la teinte) revient
    next(
        s for s in at.selectbox if (s.key or "").startswith("scene_hand_")
    ).set_value("grande")
    at = at.run()

    assert any((s.key or "") == "export_hand_tone" for s in at.selectbox)

    next(s for s in at.selectbox if (s.key or "") == "export_hand_tone").set_value("foncee")
    at = at.run()

    assert at.session_state["project_hand_tone"] == "foncee"
    assert _project()["hand_tone"] == "foncee"


def test_teinte_absente_en_colorisation_auto(workspace):
    at = _app_with_scenes()

    for scene in at.session_state["scenes"]:
        scene["style"] = "Colorisation"

    at = at.run()

    # Colorisation + auto => Aucune (crayon seul) => pas de main, pas de teinte
    assert not any((s.key or "") == "export_hand_tone" for s in at.selectbox)


def test_transition_zoom_et_glissement(workspace):
    at = _app_with_scenes()

    boite = next(
        s for s in at.selectbox if s.label == "Transition entre les scènes"
    )
    assert boite.options == ["Coupure", "Fondu", "Zoom", "Glissement"]

    boite.set_value("zoom")
    at = at.run()
    # le projet vient d'être enregistré : son slug change, les clés des
    # widgets sont recréées au rendu suivant.
    at = at.run()

    assert at.session_state["project_transition"] == "zoom"
    assert _project()["transition"] == "zoom"

    next(
        s for s in at.selectbox if s.label == "Transition entre les scènes"
    ).set_value("slide")
    at = at.run()

    assert at.session_state["project_transition"] == "slide"
    assert _project()["transition"] == "slide"
