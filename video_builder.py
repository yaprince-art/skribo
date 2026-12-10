"""Export MP4 d'un storyboard SKRIBO.

Transitions, titres incrustés, vitesse de lecture et voix off (gTTS).
Ce module ne dépend pas de Streamlit : il doit pouvoir tourner dans un
worker FastAPI demain (voir docs/DECISIONS.md, décision 003).

Usage :
    from video_builder import build_film

    infos = build_film(scenes, "output/mon_film.mp4", transition="fade")
"""

from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path

from PIL import Image

from core.hand import get_current_tip, hand_size_for, overlay_hand
from core.paths import TEMP_DIR
from core.render import frame_count, painter_for, prepare_scene, style_look
from core.text import draw_caption
from core.voice import VoiceError, audio_duration, narration_duration


DEFAULT_FPS = 24
DEFAULT_SIZE = (1280, 720)
DEFAULT_THICKNESS = 3
DEFAULT_TRANSITION = "cut"
TRANSITIONS = ("cut", "fade")
FADE_SECONDS = 0.3
CAPTION_INK = (25, 25, 25)
NARRATION_MARGIN = 0.25


class ExportError(Exception):
    """Erreur lisible à afficher directement à l'utilisateur."""


def total_frames(scenes, fps, durations=None):
    """Nombre total d'images, durées effectives comprises."""
    durations = durations or [scene["duration"] for scene in scenes]
    return sum(frame_count(duration, fps) for duration in durations)


def _prepare(scene, size):
    """Prépare une scène, avec des messages d'erreur compréhensibles."""
    path = Path(scene["image"])

    if not path.exists():
        raise ExportError(
            f"Image introuvable pour la scène « {scene['title']} » : {path}"
        )

    try:
        sketch, strokes = prepare_scene(path, size)
    except Exception as exc:
        raise ExportError(
            f"Impossible de préparer la scène « {scene['title']} » : {exc}"
        ) from exc

    if not strokes:
        raise ExportError(
            f"Aucun trait détecté dans la scène « {scene['title']} » : "
            "essayez une image plus contrastée."
        )

    return sketch, strokes


def _scene_audio(scene, voiceover, lang):
    """Durée et chemin de la bande son d'une scène.

    Priorité au fichier audio importé ; sinon le texte de narration est
    synthétisé par gTTS.
    """
    if not voiceover:
        return 0.0, None

    imported = str(scene.get("audio") or "").strip()

    if imported:
        path = Path(imported)

        if not path.exists():
            raise ExportError(
                f"Voix off introuvable pour la scène « {scene['title']} » : {path}"
            )

        try:
            return audio_duration(path), path
        except Exception as exc:
            raise ExportError(
                f"Impossible de lire l'audio de la scène « {scene['title']} » : {exc}"
            ) from exc

    if not str(scene.get("narration") or "").strip():
        return 0.0, None

    try:
        return narration_duration(scene["narration"], lang)
    except VoiceError as exc:
        raise ExportError(f"Scène « {scene['title']} » : {exc}") from exc


def plan_timeline(scenes, voiceover=False, lang="fr"):
    """Durées réelles de chaque scène, et ajustements éventuels.

    Une scène est rallongée si sa narration ne tient pas dans sa durée :
    on refuse de couper une phrase en plein milieu.
    """
    durations = []
    audios = []
    adjustments = []

    for scene in scenes:
        duration = float(scene["duration"])
        audio_duration, audio_path = _scene_audio(scene, voiceover, lang)

        if audio_duration and audio_duration + NARRATION_MARGIN > duration:
            needed = round(audio_duration + NARRATION_MARGIN, 2)
            adjustments.append({
                "title": scene["title"],
                "from": duration,
                "to": needed,
                "audio": round(audio_duration, 2),
            })
            duration = needed

        durations.append(duration)
        audios.append((audio_duration, audio_path))

    return durations, audios, adjustments


def _scene_frames(
    sketch,
    strokes,
    duration,
    fps,
    size,
    with_hand,
    thickness,
    style,
    caption,
    fade_in=0,
    fade_out=0
):
    """Génère les images d'une scène, centrées sur le fond du style."""
    canvas_w, canvas_h = size
    look = style_look(style)
    background = tuple(look["background"])

    offset_x = (canvas_w - sketch.width) // 2
    offset_y = (canvas_h - sketch.height) // 2

    painter = painter_for(
        strokes,
        sketch.width,
        sketch.height,
        style=style,
        thickness=thickness
    )

    hand_size = hand_size_for(sketch.width, sketch.height)
    count = frame_count(duration, fps)

    backdrop = Image.new("RGB", (canvas_w, canvas_h), background)

    for index in range(count):
        progress = (index + 1) / count

        frame = painter.image(progress).convert("RGB")

        if with_hand:
            frame = overlay_hand(
                frame,
                get_current_tip(strokes, progress),
                size=hand_size
            ).convert("RGB")

        if caption:
            frame = draw_caption(frame, caption, ink=CAPTION_INK)

        if offset_x or offset_y:
            canvas = Image.new("RGB", (canvas_w, canvas_h), background)
            canvas.paste(frame, (offset_x, offset_y))
            frame = canvas

        alpha = 1.0

        if fade_in and index < fade_in:
            alpha = min(alpha, (index + 1) / fade_in)

        if fade_out and index >= count - fade_out:
            alpha = min(alpha, (count - index - 1) / fade_out)

        if alpha < 1.0:
            frame = Image.blend(backdrop, frame, alpha)

        yield frame


def build_film(
    scenes,
    output_path,
    fps=DEFAULT_FPS,
    size=DEFAULT_SIZE,
    with_hand=True,
    thickness=DEFAULT_THICKNESS,
    transition=DEFAULT_TRANSITION,
    speed=1.0,
    voiceover=False,
    lang="fr",
    progress=None,
    temp_dir=None,
):
    """Rend une liste de scènes en un fichier MP4.

    Retourne un dictionnaire d'informations sur le fichier produit.
    """
    scenes = list(scenes)

    if not scenes:
        raise ExportError("Le storyboard est vide : ajoutez au moins une scène.")

    if fps < 1:
        raise ExportError("Le nombre d'images par seconde doit être au moins 1.")

    if transition not in TRANSITIONS:
        raise ExportError(f"Transition inconnue : {transition}")

    speed = float(speed)

    if speed <= 0:
        raise ExportError("La vitesse doit être supérieure à zéro.")

    if voiceover and speed != 1.0:
        raise ExportError(
            "La voix off impose une vitesse de 1 : on ne peut pas accélérer "
            "une narration sans la déformer."
        )

    # yuv420p impose des dimensions paires
    width = int(size[0]) - (int(size[0]) % 2)
    height = int(size[1]) - (int(size[1]) % 2)
    size = (width, height)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    durations, audios, adjustments = plan_timeline(scenes, voiceover, lang)
    expected = total_frames(scenes, fps, durations)

    fade_frames = max(2, int(fps * FADE_SECONDS)) if transition == "fade" else 0

    base_temp = Path(temp_dir) if temp_dir else TEMP_DIR
    base_temp.mkdir(parents=True, exist_ok=True)
    working_dir = Path(tempfile.mkdtemp(prefix="skribo_export_", dir=str(base_temp)))

    frame_paths = []
    started = time.perf_counter()

    def report(fraction, message):
        if progress is not None:
            progress(min(max(fraction, 0.0), 1.0), message)

    try:
        rendered = 0

        for index, scene in enumerate(scenes):
            is_first = index == 0
            is_last = index == len(scenes) - 1

            report(
                rendered / expected,
                f"Préparation de la scène {index + 1}/{len(scenes)} : {scene['title']}"
            )

            sketch, strokes = _prepare(scene, size)

            fade_in = fade_frames if (transition == "fade" and not is_first) else 0
            fade_out = fade_frames if (transition == "fade" and not is_last) else 0

            for frame in _scene_frames(
                sketch,
                strokes,
                durations[index],
                fps,
                size,
                with_hand,
                thickness,
                scene.get("style", "Whiteboard"),
                scene.get("caption", ""),
                fade_in=fade_in,
                fade_out=fade_out
            ):
                frame_file = working_dir / f"frame_{rendered:06d}.png"
                # compress_level=1 : ecriture ~40 % plus rapide que le
                # niveau par defaut, sans impact visible (images temporaires).
                frame.save(frame_file, format="PNG", optimize=False, compress_level=1)
                frame_paths.append(str(frame_file))

                rendered += 1
                report(
                    rendered / expected,
                    f"Scène {index + 1}/{len(scenes)} — image {rendered}/{expected}"
                )

        report(0.97, "Encodage du fichier MP4…")

        fps_out = fps * speed

        from moviepy import AudioFileClip, CompositeAudioClip, ImageSequenceClip

        clip = ImageSequenceClip(frame_paths, fps=fps_out)

        audio_clips = []
        offset = 0.0

        for duration, (audio_duration, audio_file) in zip(durations, audios):
            if audio_file and audio_duration:
                audio_clips.append(
                    AudioFileClip(str(audio_file)).with_start(offset)
                )

            offset += duration

        if audio_clips:
            clip = clip.with_audio(CompositeAudioClip(audio_clips))

        clip.write_videofile(
            str(output_path),
            codec="libx264",
            audio=bool(audio_clips),
            audio_codec="aac",
            preset="medium",
            ffmpeg_params=["-pix_fmt", "yuv420p"],
            temp_audiofile=str(working_dir / "mix.m4a"),
            remove_temp=True,
            logger=None,
        )
        clip.close()

        for audio in audio_clips:
            audio.close()

        report(1.0, "Export terminé.")

    finally:
        shutil.rmtree(working_dir, ignore_errors=True)

    elapsed = time.perf_counter() - started

    if not output_path.exists():
        raise ExportError("Le fichier MP4 n'a pas été créé (échec de l'encodage).")

    return {
        "path": str(output_path),
        "name": output_path.name,
        "frames": len(frame_paths),
        "fps": round(fps_out, 2),
        "size": size,
        "scenes": len(scenes),
        "duration": round(sum(durations) / speed, 2),
        "storyboard_duration": round(sum(float(s["duration"]) for s in scenes), 2),
        "adjustments": adjustments,
        "transition": transition,
        "voiceover": bool(audio_clips),
        "elapsed": round(elapsed, 2),
        "bytes": output_path.stat().st_size,
    }


def safe_film_name(name, fallback="skribo_film"):
    """Nettoie un nom de film pour en faire un nom de fichier sûr."""
    cleaned = "".join(
        c for c in (name or "").strip() if c.isalnum() or c in "-_ "
    ).strip().replace(" ", "_")

    return cleaned or fallback
