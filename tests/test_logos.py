"""Logos Skribo : fichiers transparents et icône de l'app."""

from pathlib import Path

from PIL import Image


def test_logos_presents_et_transparents(workspace):
    for nom in ("logo_clair.png", "logo_sombre.png", "logo_icone.png"):
        image = Image.open(Path("assets/images") / nom)

        assert image.mode == "RGBA"
        assert image.getchannel("A").getextrema()[0] == 0  # du transparent
        assert image.getchannel("A").getextrema()[1] == 255


def test_logo_clair_et_sombre_ont_des_proportions_distinctes(workspace):
    clair = Image.open("assets/images/logo_clair.png")
    sombre = Image.open("assets/images/logo_sombre.png")

    # logo horizontal avec texte ; proportions conservées (pas de déformation)
    assert 1.4 < clair.width / clair.height < 1.8
    assert clair.width < 1024

    # logo sombre : icône + texte, plus large que haut
    assert sombre.width > sombre.height
    assert sombre.width / sombre.height > 2


def test_icone_est_carree_et_ico_presente(workspace):
    icone = Image.open("assets/images/logo_icone.png")

    assert icone.width == icone.height
    assert icone.width >= 256

    assert Path("assets/images/logo_icone_256.png").exists()
    assert Path("assets/images/logo.ico").exists()
