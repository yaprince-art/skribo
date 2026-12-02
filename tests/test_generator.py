"""Générateur de visuels."""

import pytest
from PIL import Image

from core.generator import (
    CAPTIONS,
    COLORS,
    FORMATS,
    PICTOGRAM_CHOICES,
    PICTOGRAMS,
    generate_image,
    safe_slug,
    save_generated,
)


@pytest.mark.parametrize("name", list(PICTOGRAMS))
def test_chaque_pictogramme_se_dessine(name):
    image = generate_image(text="", pictogram=name, size=(300, 300))

    assert image.size == (300, 300)
    assert image.mode == "RGB"

    # Un pictogramme doit réellement tracer quelque chose.
    colors = image.getcolors(maxcolors=100000)
    assert len(colors) >= 2


@pytest.mark.parametrize("name", list(PICTOGRAMS))
def test_pictogramme_reste_dans_le_cadre(name):
    image = generate_image(pictogram=name, size=(200, 200))
    pixels = image.load()

    # Les bords doivent rester au fond : rien ne déborde de la zone.
    assert pixels[0, 0] == (255, 255, 255)
    assert pixels[199, 199] == (255, 255, 255)


def test_texte_seul():
    image = generate_image(text="Une idée", pictogram="aucun", size=(400, 200))

    assert len(image.getcolors(maxcolors=100000)) >= 2


def test_pictogramme_seul():
    image = generate_image(text="", pictogram="etoile", size=(300, 300))

    assert len(image.getcolors(maxcolors=100000)) >= 2


def test_texte_et_pictogramme():
    image = generate_image(text="Trois étapes", pictogram="fleche", size=(640, 360))

    assert image.size == (640, 360)


def test_image_vide():
    image = generate_image(text="", pictogram="aucun", size=(200, 100))

    assert len(image.getcolors(maxcolors=100)) == 1


def test_formats():
    for size in FORMATS.values():
        image = generate_image(text="Test", size=size)
        assert image.size == size


def test_couleurs():
    for ink in COLORS.values():
        image = generate_image(text="Couleur", ink=ink, size=(300, 200))
        colors = {color for _, color in image.getcolors(maxcolors=100000)}
        assert ink in colors


def test_safe_slug():
    assert safe_slug("Mon Visuel d'été") == "mon-visuel-d-t"
    assert safe_slug("") == "visuel"
    assert safe_slug("!!!") == "visuel"


def test_save_generated_dedoublonne(workspace):
    image = generate_image(text="Même image", size=(200, 100))

    first = save_generated(image, "test")
    second = save_generated(image, "test")

    assert first == second
    assert (workspace / first).exists()
    assert len(list((workspace / "assets/generated").iterdir())) == 1


def test_save_generated_noms_differents(workspace):
    a = save_generated(generate_image(text="A", size=(200, 100)), "a")
    b = save_generated(generate_image(text="B", size=(200, 100)), "b")

    assert a != b
    assert len(list((workspace / "assets/generated").iterdir())) == 2


def test_captions_completes():
    assert set(CAPTIONS) == set(PICTOGRAM_CHOICES)
