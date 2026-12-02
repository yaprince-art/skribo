"""Détection et tri des traits."""

from pathlib import Path

from PIL import Image

from core.sketch import convert_to_sketch
from core.stroke_composer import extract_strokes, visualize_strokes

from conftest import make_test_image


def _sketch(workspace):
    return convert_to_sketch(str(make_test_image(Path("assets/images/source.png"))))


def test_structure_des_traits(workspace):
    strokes = extract_strokes(_sketch(workspace))

    assert strokes

    for stroke in strokes:
        assert set(stroke) == {"id", "points", "length", "priority"}
        assert len(stroke["points"]) >= 2


def test_tri_par_priorite_puis_longueur(workspace):
    strokes = extract_strokes(_sketch(workspace))

    keys = [(stroke["priority"], -stroke["length"]) for stroke in strokes]

    assert keys == sorted(keys)


def test_contours_trop_courts_ignores(workspace):
    strokes = extract_strokes(_sketch(workspace))

    assert all(stroke["length"] >= 25 for stroke in strokes)


def test_image_blanche_sans_trait(workspace):
    blank = convert_to_sketch(Image.new("RGB", (300, 300), "white"))

    assert extract_strokes(blank) == []


def test_visualisation(workspace):
    sketch = _sketch(workspace)
    strokes = extract_strokes(sketch)

    preview = visualize_strokes(sketch, strokes, limit=5)

    assert preview.size == sketch.size
    assert preview.mode == "RGB"
