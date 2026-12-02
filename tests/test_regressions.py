"""Non-régression : chaque test verrouille un bug déjà rencontré."""

import subprocess
import sys
from pathlib import Path

from conftest import ROOT


APP_SOURCES = [
    ROOT / "app.py",
    ROOT / "video_builder.py",
    *sorted((ROOT / "core").glob("*.py")),
    *sorted((ROOT / "pages").glob("*.py")),
]


def test_pas_d_api_depreciee():
    """`use_container_width` est déprécié depuis Streamlit 1.64."""
    offenders = [
        path.name
        for path in APP_SOURCES
        if "use_container_width" in path.read_text(encoding="utf-8")
    ]

    assert offenders == []


def test_sources_en_utf8():
    """Régression : un fichier réécrit en mauvaise encoding casse tout."""
    files = (
        list(APP_SOURCES)
        + sorted(path for path in (ROOT / "docs").rglob("*.md") if path.is_file())
        + [ROOT / "README.md"]
    )

    for path in files:
        text = path.read_text(encoding="utf-8")  # lève UnicodeDecodeError sinon
        assert "\ufffd" not in text, f"caractère invalide dans {path.name}"


def test_theme_a_la_bonne_place():
    """Régression : le thème était rangé dans .streamlit/.streamlit/."""
    assert (ROOT / ".streamlit" / "config.toml").exists()
    assert not (ROOT / ".streamlit" / ".streamlit").exists()


def test_theme_est_charge(workspace):
    result = subprocess.run(
        [sys.executable, "-m", "streamlit", "config", "show"],
        cwd=workspace,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120
    )

    assert 'primaryColor = "#7858F5"' in result.stdout
    assert "headless = true" in result.stdout


def test_apercu_utilise_le_cache(workspace):
    """Régression : l'aperçu recalculait tout à chaque lecture."""
    from core.playback import cache_info, clear_cache, get_frames

    clear_cache()
    get_frames("assets/images/Nur.jpeg", 0.5)
    premier = cache_info()

    get_frames("assets/images/Nur.jpeg", 0.5)
    second = cache_info()

    assert premier.misses == 1
    assert second.hits == premier.hits + 1
    assert second.misses == premier.misses


def test_painter_dessine_un_trait_partiel():
    """Régression : les traits apparaissaient entiers d'un coup."""
    import numpy as np

    from core.render import StrokePainter

    points = [[x, 20] for x in range(100)]
    painter = StrokePainter(
        [{"id": 0, "points": points, "length": 100, "priority": 2}],
        120,
        50
    )

    columns = np.where((painter.frame(0.2) != 255).any(axis=2))[1]

    assert columns.max() < 50


def test_marqueur_de_cache_audio():
    """Le cache gTTS et les voix importées ne doivent pas se mélanger."""
    from core.project_store import AUDIO_DIR
    from core.voice import AUDIO_DIR as CACHE_DIR

    assert AUDIO_DIR != CACHE_DIR
    assert AUDIO_DIR.parts[:2] == ("assets", "audio")
