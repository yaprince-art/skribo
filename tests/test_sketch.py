"""Conversion image -> croquis."""

from pathlib import Path

import pytest
from PIL import Image

from core.sketch import convert_to_sketch

from conftest import make_test_image


def test_depuis_un_chemin(workspace):
    path = make_test_image(Path("assets/images/source.png"))

    sketch = convert_to_sketch(str(path))

    assert sketch.mode == "L"
    assert sketch.size == (640, 960)


def test_depuis_une_image_rgb(workspace):
    image = Image.open("assets/images/Nur.jpeg").convert("RGB")

    sketch = convert_to_sketch(image)

    assert sketch.size == image.size


def test_depuis_une_image_rgba(workspace):
    """Régression : un PNG en RGBA faisait planter cvtColor."""
    image = Image.open("assets/images/Nur.jpeg").convert("RGBA")
    image.putalpha(128)

    sketch = convert_to_sketch(image)

    assert sketch.mode == "L"


def test_depuis_une_image_niveaux_de_gris(workspace):
    image = Image.open("assets/images/Nur.jpeg").convert("L")

    assert convert_to_sketch(image).mode == "L"


def test_image_introuvable(workspace):
    with pytest.raises(ValueError):
        convert_to_sketch("assets/images/absent.png")


def test_fond_blanc(workspace):
    image = Image.new("RGB", (200, 200), "white")

    sketch = convert_to_sketch(image)

    # Un fond uni ne produit pas de trait : tout doit être blanc.
    assert sketch.getextrema() == (255, 255)
