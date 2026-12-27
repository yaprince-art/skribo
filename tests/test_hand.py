"""La main et l'encre doivent avancer sur la même horloge."""

from core.hand import get_current_tip


STROKES = [
    {"id": 0, "points": [[i, 20] for i in range(100)], "length": 100, "priority": 2},
    {"id": 1, "points": [[i, 30] for i in range(4)], "length": 4, "priority": 2},
]


def test_progress_zero():
    assert get_current_tip(STROKES, 0.0) == (0, 20)


def test_milieu_du_premier_trait():
    # p = 0.25 -> 2 traits -> trait 0, moitié -> 50 points -> (49, 20)
    assert get_current_tip(STROKES, 0.25) == (49, 20)


def test_trait_court():
    assert get_current_tip(STROKES, 0.75) == (1, 30)


def test_fin():
    assert get_current_tip(STROKES, 1.0) == (3, 30)


def test_liste_vide():
    assert get_current_tip([], 0.5) == (0, 0)


def test_bornes():
    assert get_current_tip(STROKES, -1) == (0, 20)
    assert get_current_tip(STROKES, 2.0) == (3, 30)


def test_la_pointe_avance_dans_le_trait():
    debut = get_current_tip(STROKES, 0.10)
    fin = get_current_tip(STROKES, 0.20)

    assert debut[0] < fin[0]


def test_pointe_sur_un_pixel_dessine():
    """À 25 %, la main doit être sur l'encre et non deux traits plus loin."""
    from core.render import StrokePainter

    painter = StrokePainter(STROKES, 120, 50, thickness=2)
    frame = painter.frame(0.25)

    x, y = get_current_tip(STROKES, 0.25)

    assert frame[y, x].tolist() == [0, 0, 0]


def test_taille_main_par_defaut_selon_le_style():
    from core.hand import resolve_hand_size

    assert resolve_hand_size("Whiteboard") == "grande"
    assert resolve_hand_size("SpeedPaint") == "moyenne"
    assert resolve_hand_size("Colorisation") == "aucune"


def test_taille_main_globale_forcee():
    from core.hand import resolve_hand_size

    assert resolve_hand_size("Whiteboard", "moyenne") == "moyenne"
    assert resolve_hand_size("SpeedPaint", "aucune") == "aucune"


def test_surcharge_de_scene_prime_sur_le_global():
    from core.hand import resolve_hand_size

    assert resolve_hand_size("Colorisation", "auto", "grande") == "grande"
    assert resolve_hand_size("Whiteboard", "moyenne", "aucune") == "aucune"


def test_ratios_grande_et_moyenne():
    from core.hand import hand_ratio

    assert hand_ratio("grande") == 0.32
    assert hand_ratio("moyenne") == 0.22


def test_assets_mains_avec_ancre_de_pointe(workspace):
    import json
    from pathlib import Path

    meta = json.loads(Path("assets/images/hand_pencil.json").read_text(encoding="utf-8"))

    assert {"claire", "moyenne", "foncee", "pencil"} <= set(meta)

    for nom in ("claire", "moyenne", "foncee", "pencil"):
        assert (Path("assets/images") / meta[nom]["file"]).exists()
        # la pointe est tout à gauche de l'image
        assert meta[nom]["tip"][0] <= 5


def test_overlay_main_illustree_pointe_sur_la_position(workspace):
    from PIL import Image

    from core.hand import overlay_illustrated_hand

    frame = Image.new("RGBA", (700, 500), (0, 0, 0, 0))

    out = overlay_illustrated_hand(frame, (300, 300), 300, tone="moyenne")

    # la pointe (ancre) est posée sur la position demandée
    zone = [out.getpixel((x, y))[3] for x in range(297, 304) for y in range(297, 304)]
    assert max(zone) > 0


def test_overlay_crayon_seul(workspace):
    from PIL import Image

    from core.hand import overlay_pencil

    frame = Image.new("RGBA", (700, 500), (0, 0, 0, 0))

    out = overlay_pencil(frame, (300, 300), 200)

    zone = [out.getpixel((x, y))[3] for x in range(297, 304) for y in range(297, 304)]
    assert max(zone) > 0
