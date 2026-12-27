"""Adaptation des images de scène au cadre 9:16."""

import numpy as np
from PIL import Image, ImageDraw

from core.image_fit import ADAPTATION_MODES, adapter_format


def _image_deux_couleurs(tmp_path, size=(100, 50)):
    """Image : moitié gauche rouge, moitié droite bleue."""
    image = Image.new("RGB", size, (220, 30, 30))
    draw = ImageDraw.Draw(image)
    draw.rectangle([size[0] // 2, 0, size[0] - 1, size[1] - 1], fill=(30, 60, 220))

    path = tmp_path / "source.png"
    image.save(path)
    return path


def test_taille_1080x1920_par_defaut(tmp_path):
    path = _image_deux_couleurs(tmp_path)

    for mode in ADAPTATION_MODES:
        out = adapter_format(path, mode=mode)
        assert out.size == (1080, 1920)


def test_remplir_couvre_et_recadre_au_centre(tmp_path):
    path = _image_deux_couleurs(tmp_path)

    out = adapter_format(path, 90, 160, "remplir")
    arr = np.asarray(out)

    assert out.size == (90, 160)

    # le bord gauche reste rouge, le bord droit bleu : l'image couvre tout
    assert arr[80, 0, 0] > 150
    assert arr[80, -1, 2] > 150

    # aucun pixel blanc (pas de barre)
    assert (arr >= 250).all(axis=2).sum() == 0


def test_blanc_centre_sur_fond_blanc(tmp_path):
    path = _image_deux_couleurs(tmp_path)

    arr = np.asarray(adapter_format(path, 90, 160, "blanc"))

    assert (arr[0] == 255).all()       # bande blanche en haut
    assert not (arr[80] == 255).all()  # l'image est au centre


def test_contient_par_la_hauteur(tmp_path):
    path = _image_deux_couleurs(tmp_path, size=(50, 100))

    arr = np.asarray(adapter_format(path, 90, 160, "blanc"))

    # image portrait : barres blanches sur les côtés
    assert (arr[80, 0] == 255).all()
    assert not (arr[80, 45] == 255).all()


def test_flou_fond_floute_et_assombri(tmp_path):
    path = _image_deux_couleurs(tmp_path)

    arr = np.asarray(adapter_format(path, 90, 160, "flou", 40)).astype(int)

    # le fond rouge est assombri (× 0,7)
    assert 100 < arr[0, 0, 0] < 200
    # l'image nette est collée au centre : rouge vif à gauche
    assert arr[80, 0, 0] > 190


def test_flou_intensite_change_le_rendu(tmp_path):
    path = _image_deux_couleurs(tmp_path)

    clair = np.asarray(adapter_format(path, 90, 160, "flou", 0)).astype(int)
    flou = np.asarray(adapter_format(path, 90, 160, "flou", 40)).astype(int)

    assert not np.array_equal(clair, flou)


def test_mode_inconnu_retombe_sur_remplir(tmp_path):
    path = _image_deux_couleurs(tmp_path)

    inconnu = np.asarray(adapter_format(path, 90, 160, "inconnu"))
    remplir = np.asarray(adapter_format(path, 90, 160, "remplir"))

    assert np.array_equal(inconnu, remplir)


def test_image_source_non_modifiee(tmp_path):
    path = _image_deux_couleurs(tmp_path)
    avant = path.read_bytes()

    adapter_format(path, 90, 160, "blanc")

    assert path.read_bytes() == avant
