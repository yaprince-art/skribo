"""Fixtures communes à la suite de tests SKRIBO.

Chaque test travaille dans un dossier temporaire isolé : les projets,
images importées et vidéos générées ne touchent jamais les vraies
données du dépôt.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def make_test_image(path, size=(640, 960)):
    """Image de test simple, avec des contours nets pour Canny."""
    width, height = size
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)

    draw.ellipse(
        [width * 0.18, height * 0.08, width * 0.82, height * 0.44],
        outline="black",
        width=8
    )
    draw.rectangle(
        [width * 0.24, height * 0.54, width * 0.76, height * 0.78],
        outline="black",
        width=8
    )
    draw.line(
        [(width * 0.28, height * 0.90), (width * 0.72, height * 0.90)],
        fill="black",
        width=8
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
    return path


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """Dossier de travail isolé, avec les assets nécessaires copiés."""
    images = tmp_path / "assets" / "images"
    images.mkdir(parents=True)

    for logo_name in (
        "logo.png", "logo_clair.png", "logo_sombre.png",
        "logo_icone.png", "logo_icone_256.png", "logo.ico",
    ):
        logo_src = ROOT / "assets/images" / logo_name

        if logo_src.exists():
            shutil.copy2(logo_src, images / logo_name)

    shutil.copy2(ROOT / "assets/images/hand.png", images / "hand.png")

    # Nouveaux assets illustrés (mains au crayon, 3 teintes + crayon seul).
    for asset in (ROOT / "assets/images").glob("hand_pencil*"):
        shutil.copy2(asset, images / asset.name)

    if (ROOT / "assets/images/pencil_seul.png").exists():
        shutil.copy2(ROOT / "assets/images/pencil_seul.png", images / "pencil_seul.png")

    make_test_image(images / "Nur.jpeg")

    for folder in ("assets/uploads", "assets/generated", "assets/audio/imports", "output", "temp"):
        (tmp_path / folder).mkdir(parents=True, exist_ok=True)

    # Le thème doit être lisible depuis le dossier courant.
    theme_dir = tmp_path / ".streamlit"
    theme_dir.mkdir()
    shutil.copy2(ROOT / ".streamlit/config.toml", theme_dir / "config.toml")

    monkeypatch.chdir(tmp_path)

    yield tmp_path


@pytest.fixture
def scene_factory(workspace):
    """Construit une scène valide dans le dossier de travail."""
    def build(index=1, **overrides):
        scene = {
            "id": index,
            "duration": 1.0,
            "style": "Whiteboard",
            "image": "assets/images/Nur.jpeg",
            "script": "",
            "audio": "",
            "audio_start": 0.0,
            "audio_end": None,
        }
        scene.update(overrides)
        return scene

    return build


@pytest.fixture
def sample_scene(scene_factory):
    return scene_factory()


def ffmpeg_binary():
    from imageio_ffmpeg import get_ffmpeg_exe

    return get_ffmpeg_exe()


def probe_streams(path):
    """Lignes « Stream # » d'un fichier média (inspection ffmpeg)."""
    result = subprocess.run(
        [ffmpeg_binary(), "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
        errors="replace"
    )

    return [
        line.strip()
        for line in result.stderr.splitlines()
        if "Stream #" in line
    ]


def make_audio(path, seconds=1.0):
    """Petit MP3 de test, comme une voix off produite ailleurs."""
    subprocess.run(
        [
            ffmpeg_binary(), "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
            "-q:a", "9", str(path), "-y"
        ],
        check=True
    )
    return path


def make_audio_with_silence(path):
    """Un son, un silence d'une seconde, un son : pour tester les coupes."""
    subprocess.run(
        [
            ffmpeg_binary(), "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
            "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:d=1",
            "-f", "lavfi", "-i", "sine=frequency=660:duration=1",
            "-filter_complex", "[0][1][2]concat=n=3:v=0:a=1",
            str(path)
        ],
        check=True
    )
    return path


def run_app(path="app.py", timeout=120):
    """Lance un écran Streamlit dans le dossier courant."""
    from streamlit.testing.v1 import AppTest

    return AppTest.from_file(str(ROOT / path), default_timeout=timeout).run()
