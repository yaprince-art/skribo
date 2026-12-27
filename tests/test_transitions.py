"""Transitions Zoom et Glissement (0,5 s)."""

import numpy as np
from PIL import Image

from core.transitions import (
    TRANSITION_SECONDS,
    slide_frame,
    transition_frame_count,
    zoom_frame,
)


def _images():
    previous = Image.new("RGB", (100, 50), (200, 30, 30))
    current = Image.new("RGB", (100, 50), (30, 60, 220))
    return previous, current


def test_duree_fixe_demi_seconde():
    assert TRANSITION_SECONDS == 0.5
    assert transition_frame_count(24) == 12
    assert transition_frame_count(30) == 15
    assert transition_frame_count(8) == 4


def test_glissement_part_de_la_droite():
    previous, current = _images()

    frame = np.asarray(slide_frame(previous, current, 0.25))

    assert (frame[:, :70] == (200, 30, 30)).all()
    assert (frame[:, -20:] == (30, 60, 220)).all()


def test_glissement_finit_sur_la_scene_suivante():
    previous, current = _images()

    assert np.array_equal(
        np.asarray(slide_frame(previous, current, 1.0)), np.asarray(current)
    )
    assert np.array_equal(
        np.asarray(slide_frame(previous, current, 0.0)), np.asarray(previous)
    )


def test_zoom_commence_sur_la_precedente_et_finit_sur_la_suivante():
    previous, current = _images()

    assert np.array_equal(
        np.asarray(zoom_frame(previous, current, 0.0)), np.asarray(previous)
    )
    assert np.array_equal(
        np.asarray(zoom_frame(previous, current, 1.0)), np.asarray(current)
    )


def test_zoom_grossit_la_scene_suivante_avant_de_remplir():
    previous, current = _images()

    frame = np.asarray(zoom_frame(previous, current, 0.4)).astype(int)

    # le centre est teinté par la scène suivante, les coins restent l'ancienne
    centre = frame[25, 50]
    assert centre.tolist() != [200, 30, 30]
    assert centre.tolist() != [30, 60, 220]
    assert tuple(frame[0, 0]) == (200, 30, 30)
