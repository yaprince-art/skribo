"""Peinture incrémentale et styles."""

import numpy as np
import pytest

from core.render import (
    STYLE_LOOKS,
    StrokePainter,
    fit_size,
    frame_count,
    painter_for,
    style_look,
)


def make_strokes():
    return [
        {"id": 0, "points": [[10, 10], [200, 10], [200, 200]], "length": 400, "priority": 1},
        {"id": 1, "points": [[10, 50], [150, 50]], "length": 140, "priority": 3},
        {"id": 2, "points": [[10, 90], [150, 90]], "length": 140, "priority": 4},
    ]


def ink_pixels(canvas, background=(255, 255, 255)):
    return int((canvas != np.array(background)).any(axis=2).sum())


def test_fit_size_conserve_le_ratio():
    assert fit_size(2000, 1000, 1000, 1000) == (1000, 500)
    assert fit_size(1000, 2000, 1000, 1000) == (500, 1000)
    assert fit_size(1000, 1000, 1000, 1000) == (1000, 1000)


def test_frame_count():
    assert frame_count(2.0, 24) == 48
    assert frame_count(0.0, 24) == 1
    assert frame_count(0.01, 24) == 1


def test_progress_zero_est_vide():
    painter = StrokePainter(make_strokes(), 300, 300)

    assert ink_pixels(painter.frame(0.0)) == 0


def test_progress_un_dessine_tout():
    painter = StrokePainter(make_strokes(), 300, 300)

    assert ink_pixels(painter.frame(1.0)) > 0


def test_trait_partiel_s_arrete_avant_la_fin():
    """Régression : l'ancien moteur dessinait le trait entier d'un coup."""
    points = [[x, 50] for x in range(100)]
    painter = StrokePainter(
        [{"id": 0, "points": points, "length": 100, "priority": 2}],
        120,
        100
    )

    canvas = painter.frame(0.2)
    columns = np.where((canvas != 255).any(axis=2))[1]

    assert len(columns) > 0
    assert columns.max() < 50  # le trait s'arrête bien avant la moitié

    complet = painter.frame(1.0)
    assert np.where((complet != 255).any(axis=2))[1].max() >= 95


def test_retour_arriere_reinitialise():
    painter = StrokePainter(make_strokes(), 300, 300)

    plein = painter.frame(1.0)
    vide = painter.frame(0.0)

    assert ink_pixels(plein) > 0
    assert ink_pixels(vide) == 0


def test_style_inconnu_retombe_sur_whiteboard():
    assert style_look("Inexistant") == STYLE_LOOKS["Whiteboard"]


def test_chaque_style_a_ses_couleurs():
    backgrounds = {tuple(look["background"]) for look in STYLE_LOOKS.values()}
    inks = {tuple(look["ink"]) for look in STYLE_LOOKS.values()}

    assert len(inks) >= 3
    assert len(backgrounds) >= 2


def test_painter_for_utilise_le_fond_du_style():
    painter = painter_for(make_strokes(), 200, 200, style="Story")

    canvas = painter.frame(0.0)

    assert tuple(canvas[0, 0]) == tuple(STYLE_LOOKS["Story"]["background"])


def test_mixte_colorie_plusieurs_traits():
    painter = painter_for(make_strokes(), 300, 300, style="Mixte")

    canvas = painter.frame(1.0)
    colors = {
        tuple(pixel)
        for row in canvas[::10]
        for pixel in row[::10]
        if tuple(pixel) != (255, 255, 255)
    }

    assert len(colors) >= 2


def test_strokes_vides():
    assert ink_pixels(StrokePainter([], 100, 100).frame(0.7)) == 0


def test_whiteboard_couleur_utilise_les_couleurs_des_traits():
    strokes = [dict(stroke, color=(200, 30, 30)) for stroke in make_strokes()]

    painter = painter_for(strokes, 300, 300, style="Whiteboard Couleur")

    assert painter.color_for(0) == (200, 30, 30)


def test_whiteboard_reste_en_noir():
    painter = painter_for(make_strokes(), 300, 300, style="Whiteboard")

    assert painter.color_for(0) == (0, 0, 0)


def test_prepare_scene_attribue_une_couleur_par_trait(workspace):
    from PIL import Image, ImageDraw

    from core.render import prepare_scene

    image = Image.new("RGB", (400, 400), "white")
    ImageDraw.Draw(image).rectangle([80, 80, 320, 320], fill=(220, 30, 30))

    sketch, strokes = prepare_scene(image, (400, 400))

    assert strokes
    assert all("color" in stroke for stroke in strokes)

    reds = [
        stroke["color"] for stroke in strokes
        if stroke["color"] and stroke["color"][0] > 120 and stroke["color"][1] < 90
    ]

    assert reds
