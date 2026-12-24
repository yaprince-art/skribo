"""Styles « peinture » : SpeedPaint et Colorisation."""

import numpy as np
from PIL import Image, ImageDraw

from core.speedpaint import (
    COLOR_PHASE,
    ColorisationPainter,
    SpeedPaintPainter,
)


def _source(size=(320, 180)):
    image = Image.new("RGB", size, (250, 240, 230))
    draw = ImageDraw.Draw(image)
    draw.rectangle([20, 20, 150, 160], fill=(200, 30, 30))
    draw.rectangle([170, 20, 300, 160], fill=(30, 90, 200))
    return image


def test_speedpaint_final_identique_a_la_source():
    source = _source()
    painter = SpeedPaintPainter(source)

    final = painter.image(1.0)

    assert np.array_equal(np.asarray(final), np.asarray(source))


def test_speedpaint_progresse_du_blanc_vers_l_image():
    source = _source()
    painter = SpeedPaintPainter(source)

    debut = np.asarray(painter.image(0.0))
    milieu = np.asarray(painter.image(0.5))

    assert debut.mean() == 255.0
    assert not np.array_equal(milieu, np.asarray(source))


def test_speedpaint_touches_reparties_un_peu_partout():
    source = _source((200, 200))
    painter = SpeedPaintPainter(source)

    ys = [dab[2][1] for dab in painter.dabs]
    quart = ys[: len(ys) // 4]

    # Plus un balayage haut → bas : le premier quart touche déjà le bas.
    assert max(quart) > 100
    assert min(quart) < 100


def test_speedpaint_ordre_reproductible():
    premier = SpeedPaintPainter(_source((200, 200)))
    second = SpeedPaintPainter(_source((200, 200)))

    assert [dab[2] for dab in premier.dabs] == [dab[2] for dab in second.dabs]


def test_speedpaint_couverture_complete():
    source = _source()
    painter = SpeedPaintPainter(source)

    # juste avant la fin, toute l'image est déjà couverte par les touches
    frame = np.asarray(painter.image(0.999))
    assert np.array_equal(frame, np.asarray(source))


def test_colorisation_commence_en_noir_et_blanc():
    painter = ColorisationPainter(_source())

    frame = np.asarray(painter.image(COLOR_PHASE * 0.5))

    assert np.array_equal(frame[:, :, 0], frame[:, :, 1])
    assert np.array_equal(frame[:, :, 1], frame[:, :, 2])


def test_colorisation_finit_par_l_image_source():
    source = _source()
    painter = ColorisationPainter(source)

    assert np.array_equal(np.asarray(painter.image(1.0)), np.asarray(source))


def test_colorisation_la_couleur_arrive_progressivement():
    painter = ColorisationPainter(_source())

    debut = np.asarray(painter.image(0.1))
    tard = np.asarray(painter.image(0.8))

    assert np.array_equal(debut[:, :, 0], debut[:, :, 1])
    assert not np.array_equal(tard[:, :, 0], tard[:, :, 1])


def test_main_absente_pendant_le_noir_et_blanc():
    painter = ColorisationPainter(_source())

    assert painter.hand_position(0.1) is None
    assert painter.hand_position(0.5) is not None


def test_main_va_un_peu_partout():
    painter = SpeedPaintPainter(_source())

    positions = [painter.hand_position(p) for p in (0.2, 0.4, 0.6, 0.8)]

    assert all(position is not None for position in positions)

    ys = [position[1] for position in positions]
    # la main ne descend pas toujours : elle remonte d'un endroit à l'autre
    assert any(b < a for a, b in zip(ys, ys[1:]))
