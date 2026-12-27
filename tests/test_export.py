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
    assert infos["audio"] is False

    streams = probe_streams(infos["path"])

    assert any("h264" in line for line in streams)
    assert not any("Audio:" in line for line in streams)


def test_export_avec_voix_importee(workspace, scene_factory, tmp_path):
    audio = make_audio(tmp_path / "voix.mp3", seconds=1.0)

    from core.project_store import store_audio

    stored = store_audio(audio.read_bytes(), "voix.mp3")

    scenes = [scene_factory(1, duration=0.5, audio=stored)]

    infos = build_film(scenes, "output/voix.mp4", fps=FPS, size=SMALL)

    streams = probe_streams(infos["path"])

    assert any("Audio:" in line for line in streams)
    assert infos["audio"] is True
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

    infos = build_film(scenes, "output/mix.mp4", fps=FPS, size=SMALL)

    assert Path(infos["path"]).exists()
    assert infos["audio"] is True


def test_export_segment_decoupe(workspace, scene_factory, tmp_path):
    """audio_start / audio_end : on n'exporte que le segment choisi."""
    audio = make_audio(tmp_path / "voix3s.mp3", seconds=3.0)

    from core.project_store import store_audio

    stored = store_audio(audio.read_bytes(), "voix3s.mp3")

    scenes = [
        scene_factory(
            1, duration=0.5, audio=stored, audio_start=1.0, audio_end=2.0
        )
    ]

    infos = build_film(scenes, "output/segment.mp4", fps=FPS, size=SMALL)

    # segment de 1 s + marge de 0,25 s -> scène rallongée à 1,25 s
    assert infos["adjustments"][0]["audio"] == pytest.approx(1.0, abs=0.05)
    assert infos["duration"] == pytest.approx(1.25, abs=0.01)

    streams = probe_streams(infos["path"])

    assert any("Audio:" in line for line in streams)


def test_export_styles_peinture(workspace, scene_factory):
    scenes = [
        scene_factory(1, duration=1.0, style="SpeedPaint"),
        scene_factory(2, duration=1.0, style="Colorisation"),
    ]

    infos = build_film(scenes, "output/peinture.mp4", fps=FPS, size=SMALL)

    assert Path(infos["path"]).exists()
    assert infos["frames"] == 16


def test_export_avec_sous_titres(workspace, scene_factory):
    scenes = [
        scene_factory(1, duration=1.0, script="Une phrase. Une autre phrase.")
    ]

    infos = build_film(
        scenes, "output/sous-titres.mp4", fps=FPS, size=SMALL, subtitles=True
    )

    assert infos["subtitles"] is True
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


def test_export_avec_adaptation_9_16(workspace, scene_factory):
    scenes = [scene_factory(1, duration=0.5, style="SpeedPaint")]

    infos = build_film(
        scenes,
        "output/adapte.mp4",
        fps=FPS,
        size=(108, 192),
        adaptation="remplir",
        intensite_flou=40
    )

    assert Path(infos["path"]).exists()
    assert tuple(infos["size"]) == (108, 192)


def test_export_avec_main_illustree(workspace, scene_factory):
    scenes = [scene_factory(1, duration=0.5, style="SpeedPaint")]

    infos = build_film(
        scenes,
        "output/main_speedpaint.mp4",
        fps=FPS,
        size=(180, 320),
        hand_size="moyenne",
        hand_tone="claire"
    )

    assert Path(infos["path"]).exists()
    assert tuple(infos["size"]) == (180, 320)


@pytest.mark.parametrize("transition", ["zoom", "slide"])
def test_export_transitions_animees(workspace, scene_factory, transition):
    scenes = [
        scene_factory(1, duration=0.75),
        scene_factory(2, duration=0.75),
    ]

    infos = build_film(
        scenes, f"output/{transition}.mp4", fps=FPS, size=SMALL, transition=transition
    )

    assert Path(infos["path"]).exists()
    assert infos["transition"] == transition
    assert infos["frames"] == 12
