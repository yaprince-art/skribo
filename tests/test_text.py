"""Titres incrustés."""

from PIL import Image

from core.text import draw_caption, load_font, wrap_text


def _image(size=(800, 400), color="white"):
    return Image.new("RGB", size, color)


def test_texte_vide_ne_change_rien():
    image = _image()

    assert draw_caption(image, "") is image
    assert draw_caption(image, "   ") is image
    assert draw_caption(image, None) is image


def test_texte_ecrit_des_pixels():
    image = _image()
    result = draw_caption(image, "Bienvenue")

    assert list(result.getdata()) != list(image.getdata())


def test_retour_a_la_ligne_respecte_la_largeur():
    font = load_font(40)
    lines = wrap_text("un deux trois quatre cinq six sept huit", font, 220)

    assert len(lines) > 1
    assert all(font.getlength(line) <= 220 for line in lines)


def test_mot_unique_plus_large_que_la_zone():
    font = load_font(40)

    lines = wrap_text("anticonstitutionnellement", font, 10)

    assert lines == ["anticonstitutionnellement"]


def test_paragraphes_multiples():
    font = load_font(30)

    lines = wrap_text("premiere ligne\ndeuxieme ligne", font, 400)

    assert lines == ["premiere ligne", "deuxieme ligne"]


def test_accents_et_emoji():
    image = _image()

    result = draw_caption(image, "Le cœur pur — une histoire de Núr ✅")

    assert result.size == image.size


def test_bandeau_optionnel():
    # Sur un fond gris, le bandeau clair devient visible.
    image = _image((400, 300), "gray")

    sans = draw_caption(image, "Test", band=None)
    avec = draw_caption(image, "Test")

    assert list(sans.getdata()) != list(avec.getdata())


def test_texte_long_ne_deborde_pas():
    image = _image((300, 200))

    result = draw_caption(image, "un texte tres long " * 12)

    assert result.size == image.size
    assert result.mode == "RGB"
