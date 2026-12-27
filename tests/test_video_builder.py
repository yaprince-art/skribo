"""Rendu vidéo : erreurs et planification (sans encodage)."""

from pathlib import Path

import pytest

import video_builder
from video_builder import (
    ExportError,
    build_film,
    plan_timeline,
    safe_film_name,
    total_frames,
)


def test_safe_film_name():
    assert safe_film_name("Mon film") == "Mon_film"
    assert safe_film_name("  ") == "skribo_film"
    assert safe_film_name("a/b c") == "ab_c"


def test_total_frames(sample_scene):
    assert total_frames([sample_scene], 24) == 24


def test_storyboard_vide(tmp_path):
    with pytest.raises(ExportError):
        build_film([], tmp_path / "x.mp4")


def test_transition_inconnue(tmp_path, sample_scene):
    with pytest.raises(ExportError):
        build_film([sample_scene], tmp_path / "x.mp4", transition="bizarre")


def test_vitesse_invalide(tmp_path, sample_scene):
    with pytest.raises(ExportError):
        build_film([sample_scene], tmp_path / "x.mp4", speed=0)


def test_vitesse_et_voix_off_incompatibles(monkeypatch, tmp_path, sample_scene):
    monkeypatch.setattr(
        video_builder,
        "_scene_audio",
        lambda scene, number=1: (3.0, {"path": "assets/audio/imports/x.mp3", "start": 0.0, "end": 3.0})
    )

    with pytest.raises(ExportError) as error:
        build_film([sample_scene], tmp_path / "x.mp4", speed=2.0)

    assert "vitesse" in str(error.value).lower()


def test_image_introuvable(tmp_path, sample_scene):
    sample_scene["image"] = "assets/images/fantome.png"

    with pytest.raises(ExportError) as error:
        build_film([sample_scene], tmp_path / "x.mp4")

    assert "introuvable" in str(error.value).lower()


def test_image_sans_trait(tmp_path, sample_scene, workspace):
    from PIL import Image

    Image.new("RGB", (400, 400), "white").save("assets/images/blanche.png")
    sample_scene["image"] = "assets/images/blanche.png"

    with pytest.raises(ExportError) as error:
        build_film([sample_scene], tmp_path / "x.mp4")

    assert "aucun trait" in str(error.value).lower()


def test_plan_timeline_rallonge_scene_courte(monkeypatch, sample_scene):
    """Une voix plus longue que la scène ne doit jamais être coupée."""
    monkeypatch.setattr(
        video_builder,
        "_scene_audio",
        lambda scene, number=1: (3.0, {"path": "assets/audio/imports/x.mp3", "start": 0.0, "end": 3.0})
    )

    durations, audios, adjustments = plan_timeline([sample_scene])

    assert durations == [3.25]
    assert adjustments[0]["scene"] == 1
    assert adjustments[0]["audio"] == 3.0


def test_plan_timeline_sans_audio(monkeypatch, sample_scene):
    monkeypatch.setattr(
        video_builder,
        "_scene_audio",
        lambda scene, number=1: (0.0, None)
    )

    durations, audios, adjustments = plan_timeline([sample_scene])

    assert durations == [1.0]
    assert adjustments == []


def test_fondu_sortie_finit_sur_le_fond(workspace, sample_scene):
    import numpy as np

    from core.render import prepare_scene

    sketch, strokes = prepare_scene(sample_scene["image"], (200, 200))

    frames = list(
        video_builder._scene_frames(
            sketch, strokes, 1.0, 8, (200, 200),
            True, 3, "Whiteboard", "", fade_out=2
        )
    )

    assert (np.asarray(frames[-1]) == 255).all()


def test_fondu_entree_commence_sur_le_fond(workspace, sample_scene):
    import numpy as np

    from core.render import prepare_scene

    sketch, strokes = prepare_scene(sample_scene["image"], (200, 200))

    frames = list(
        video_builder._scene_frames(
            sketch, strokes, 1.0, 8, (200, 200),
            True, 3, "Whiteboard", "", fade_in=2
        )
    )

    clair = np.asarray(frames[0]).mean()
    normal = np.asarray(frames[-1]).mean()

    assert clair > normal


def test_sous_titre_incruste(workspace, sample_scene):
    import numpy as np

    from core.render import prepare_scene

    sketch, strokes = prepare_scene(sample_scene["image"], (300, 300))

    sans = list(
        video_builder._scene_frames(
            sketch, strokes, 1.0, 8, (300, 300),
            True, 3, "Whiteboard"
        )
    )[-1]

    avec = list(
        video_builder._scene_frames(
            sketch, strokes, 1.0, 8, (300, 300),
            True, 3, "Whiteboard",
            cues=[(0.0, 1.0, "Un sous-titre")]
        )
    )[-1]

    assert not np.array_equal(np.asarray(sans), np.asarray(avec))


def test_style_speedpaint_a_l_export(workspace, sample_scene):
    import numpy as np

    from core.render import load_image, prepare_scene

    sketch, strokes = prepare_scene(sample_scene["image"], (200, 200))
    source = load_image(sample_scene["image"]).resize(sketch.size)

    frames = list(
        video_builder._scene_frames(
            sketch, strokes, 1.0, 8, (200, 200),
            False, 3, "SpeedPaint",
            source=source
        )
    )

    from PIL import Image

    expected = Image.new("RGB", (200, 200), (255, 255, 255))
    expected.paste(source, ((200 - sketch.width) // 2, (200 - sketch.height) // 2))

    assert not np.array_equal(np.asarray(frames[0]), np.asarray(expected))
    assert np.array_equal(np.asarray(frames[-1]), np.asarray(expected))


def test_style_colorisation_a_l_export(workspace, sample_scene):
    import numpy as np

    from core.render import load_image, prepare_scene

    sketch, strokes = prepare_scene(sample_scene["image"], (200, 200))
    source = load_image(sample_scene["image"]).resize(sketch.size)

    frames = list(
        video_builder._scene_frames(
            sketch, strokes, 1.0, 8, (200, 200),
            False, 3, "Colorisation",
            source=source
        )
    )

    from PIL import Image

    premier = np.asarray(frames[0])
    assert np.array_equal(premier[:, :, 0], premier[:, :, 1])

    expected = Image.new("RGB", (200, 200), (255, 255, 255))
    expected.paste(source, ((200 - sketch.width) // 2, (200 - sketch.height) // 2))
    assert np.array_equal(np.asarray(frames[-1]), np.asarray(expected))


def test_adaptation_remplir_avant_rendu(workspace, sample_scene):
    sketch, strokes, source = video_builder._prepare(
        sample_scene, (108, 192), adaptation="remplir"
    )

    assert sketch.size == (108, 192)
    assert source.size == (108, 192)


def test_adaptation_par_scene_prime_sur_le_global(workspace, sample_scene):
    import numpy as np

    from core.image_fit import adapter_format

    sample_scene["adaptation"] = "blanc"

    sketch, strokes, source = video_builder._prepare(
        sample_scene, (108, 192), adaptation="remplir", intensite_flou=40
    )

    attendu = adapter_format(sample_scene["image"], 108, 192, "blanc", 40)

    assert np.array_equal(np.asarray(source), np.asarray(attendu))


def test_sans_adaptation_comportement_inchange(workspace, sample_scene):
    sketch, strokes, source = video_builder._prepare(sample_scene, (200, 200))

    assert sketch.size == (133, 200)


def test_main_illustree_selon_la_taille(workspace, sample_scene):
    import numpy as np

    from core.render import load_image, prepare_scene

    sketch, strokes = prepare_scene(sample_scene["image"], (200, 200))
    source = load_image(sample_scene["image"]).resize(sketch.size)

    def derniere(hand_size):
        frames = list(
            video_builder._scene_frames(
                sketch, strokes, 1.0, 8, (200, 200),
                True, 3, "SpeedPaint",
                source=source, hand_size=hand_size
            )
        )
        return np.asarray(frames[-1])

    moyenne = derniere("moyenne")
    aucune = derniere("aucune")

    # une main illustrée est dessinée en Moyenne ; en Aucune, le crayon seul l'est aussi
    assert not np.array_equal(moyenne, np.asarray(source))
    assert not np.array_equal(aucune, np.asarray(source))
    assert not np.array_equal(moyenne, aucune)


def test_main_par_defaut_selon_le_style(workspace, sample_scene):
    import numpy as np

    from core.render import load_image, prepare_scene

    sketch, strokes = prepare_scene(sample_scene["image"], (200, 200))
    source = load_image(sample_scene["image"]).resize(sketch.size)

    def derniere(style):
        frames = list(
            video_builder._scene_frames(
                sketch, strokes, 1.0, 8, (200, 200),
                True, 3, style,
                source=source, hand_size="auto"
            )
        )
        return np.asarray(frames[-1])

    # en SpeedPaint auto => Moyenne (main illustrée) ; Colorisation auto => Aucune (crayon seul)
    assert not np.array_equal(derniere("SpeedPaint"), derniere("Colorisation"))
