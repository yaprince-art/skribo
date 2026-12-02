"""Encodage vidéo réel (marqué « slow » : lance ffmpeg)."""

from pathlib import Path

import pytest

from video_builder import build_film

from conftest import make_audio, probe_streams


pytestmark = pytest.mark.slow


SMALL = (480, 270)
FPS = 8


def test_export_simple(workspace, scene_factory):
    scenes = [scene_factory(1, duration=0.5), scene_factory(2, duration=0.5)]

    infos = build_film(scenes, "output/simple.mp4", fps=FPS, size=SMALL)

    assert Path(infos["path"]).exists()
    assert infos["bytes"] > 0
    assert infos["frames"] == 8
    assert infos["duration"] == 1.0
    assert infos["voiceover"] is False

    streams = probe_streams(infos["path"])

    assert any("h264" in line for line in streams)
    assert not any("Audio:" in line for line in streams)


def test_export_avec_voix_importee(workspace, scene_factory, tmp_path):
    audio = make_audio(tmp_path / "voix.mp3", seconds=1.0)

    from core.project_store import store_audio

    stored = store_audio(audio.read_bytes(), "voix.mp3")

    scenes = [scene_factory(1, duration=0.5, audio=stored)]

    infos = build_film(
        scenes,
        "output/voix.mp4",
        fps=FPS,
        size=SMALL,
        voiceover=True
    )

    streams = probe_streams(infos["path"])

    assert any("Audio:" in line for line in streams)
    assert infos["voiceover"] is True
    assert infos["adjustments"], "la scène doit être rallongée pour la voix"
    assert infos["duration"] > scenes[0]["duration"]


def test_export_deux_scenes_avec_audio(workspace, scene_factory, tmp_path):
    audio = make_audio(tmp_path / "voix.mp3", seconds=0.6)

    from core.project_store import store_audio

    stored = store_audio(audio.read_bytes(), "voix.mp3")

    scenes = [
        scene_factory(1, duration=1.0, audio=stored),
        scene_factory(2, duration=1.0),
    ]

    infos = build_film(
        scenes,
        "output/mix.mp4",
        fps=FPS,
        size=SMALL,
        voiceover=True
    )

    assert infos["frames"] == sum(
        max(1, round(duration * FPS)) for duration in (infos["duration"],)
    ) or infos["frames"] > 8

    assert Path(infos["path"]).exists()


def test_export_rapide(workspace, scene_factory):
    scenes = [scene_factory(1, duration=1.0)]

    infos = build_film(
        scenes,
        "output/rapide.mp4",
        fps=FPS,
        size=SMALL,
        speed=2.0
    )

    assert infos["fps"] == FPS * 2
    assert infos["duration"] == 0.5
    assert Path(infos["path"]).exists()
