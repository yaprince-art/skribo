"""Export MP4 d'un storyboard SKRIBO.

Transitions, titres incrustés, vitesse et voix off importée (segments).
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

from core.hand import (
    get_current_tip,
    hand_ratio,
    hand_size_for,
    overlay_hand,
    overlay_illustrated_hand,
    overlay_pencil,
    pencil_width_for,
    resolve_hand_size,
)
from core.image_fit import adapter_format
from core.paths import TEMP_DIR
from core.render import (
    SPEEDPAINT_STYLES,
    frame_count,
    load_image,
    painter_for,
    prepare_scene,
    style_look,
)
from core.speedpaint import painter_from_source
from core.text import draw_caption
from core.subtitles import build_cues, cue_at
from core.transitions import slide_frame, transition_frame_count, zoom_frame
from core.text import draw_caption
from core.audio_track import audio_duration


DEFAULT_FPS = 24
DEFAULT_SIZE = (1280, 720)
DEFAULT_THICKNESS = 3
DEFAULT_TRANSITION = "cut"
TRANSITIONS = ("cut", "fade", "zoom", "slide")
FADE_SECONDS = 0.3
CAPTION_INK = (25, 25, 25)
NARRATION_MARGIN = 0.25


class ExportError(Exception):
    """Erreur lisible à afficher directement à l'utilisateur."""


def total_frames(scenes, fps, durations=None):
    """Nombre total d'images, durées effectives comprises."""
    durations = durations or [scene["duration"] for scene in scenes]
    return sum(frame_count(duration, fps) for duration in durations)


def _prepare(scene, size, number=1, adaptation=None, intensite_flou=40):
    """Prépare une scène, avec des messages d'erreur compréhensibles.

    Si `adaptation` est fourni (mode global : remplir / flou / blanc), l'image
    est d'abord adaptée au cadre `size` — la scène peut forcer son propre mode
    via son champ « adaptation ». L'image d'origine n'est jamais modifiée.
    """
    path = Path(scene["image"])

    if not path.exists():
        raise ExportError(f"Image introuvable pour la scène {number} : {path}")

    try:
        if adaptation:
            mode = scene.get("adaptation") or adaptation
            image = adapter_format(path, size[0], size[1], mode, intensite_flou)
            sketch, strokes = prepare_scene(image, size)
            source = image.convert("RGB").resize(sketch.size, Image.LANCZOS)
        else:
            sketch, strokes = prepare_scene(path, size)
            source = load_image(path).resize(sketch.size, Image.LANCZOS)
    except Exception as exc:
        raise ExportError(
            f"Impossible de préparer la scène {number} : {exc}"
        ) from exc

    if not strokes:
        raise ExportError(
            f"Aucun trait détecté dans la scène {number} : "
            "essayez une image plus contrastée."
        )

    return sketch, strokes, source


def _scene_audio(scene, number=1):
    """Bande son d'une scène : fichier importé + bornes début / fin.

    Retourne (durée du segment, {path, start, end}) ou (0.0, None).
    Les bornes sont des références dans le fichier : la découpe est
    non destructive.
    """
    imported = str(scene.get("audio") or "").strip()

    if not imported:
        return 0.0, None

    path = Path(imported)

    if not path.exists():
        raise ExportError(f"Voix off introuvable pour la scène {number} : {path}")

    try:
        total = audio_duration(path)
    except Exception as exc:
        raise ExportError(
            f"Impossible de lire l'audio de la scène {number} : {exc}"
        ) from exc

    start = max(0.0, float(scene.get("audio_start") or 0.0))
    end = scene.get("audio_end")

    end = total if end is None else min(float(end), total)

    if end <= start:
        raise ExportError(
            f"Segment de voix vide pour la scène {number} "
            f"({start} s → {end} s)."
        )

    return end - start, {"path": str(path), "start": start, "end": end}


def plan_timeline(scenes):
    """Durées réelles de chaque scène, et ajustements éventuels.

    Une scène est rallongée si sa voix ne tient pas dans sa durée :
    on refuse de couper une phrase en plein milieu.
    """
    durations = []
    audios = []
    adjustments = []

    for number, scene in enumerate(scenes, start=1):
        duration = float(scene["duration"])
        audio_duration, audio_info = _scene_audio(scene, number)

        if audio_duration and audio_duration + NARRATION_MARGIN > duration:
            needed = round(audio_duration + NARRATION_MARGIN, 2)
            adjustments.append({
                "scene": number,
                "from": duration,
                "to": needed,
                "audio": round(audio_duration, 2),
            })
            duration = needed

        durations.append(duration)
        audios.append(audio_info)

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
    cues=None,
    fade_in=0,
    fade_out=0,
    source=None,
    hand_size="auto",
    hand_tone="moyenne"
):
    """Génère les images d'une scène, centrées sur le fond du style."""
    canvas_w, canvas_h = size
    look = style_look(style)
    background = tuple(look["background"])

    offset_x = (canvas_w - sketch.width) // 2
    offset_y = (canvas_h - sketch.height) // 2

    if style in SPEEDPAINT_STYLES:
        if source is None:
            raise ExportError(f"Image source manquante pour le style « {style} ».")

        painter = painter_from_source(style, source)

        def hand_tip(progress):
            return painter.hand_position(progress)

    else:
        painter = painter_for(
            strokes,
            sketch.width,
            sketch.height,
            style=style,
            thickness=thickness
        )

        def hand_tip(progress):
            return get_current_tip(strokes, progress)

    resolved_hand = resolve_hand_size(style, hand_size) if hand_size == "auto" else hand_size
    count = frame_count(duration, fps)

    backdrop = Image.new("RGB", (canvas_w, canvas_h), background)

    for index in range(count):
        progress = (index + 1) / count

        frame = painter.image(progress).convert("RGB")

        if with_hand:
            tip = hand_tip(progress)

            if tip is not None:
                if resolved_hand == "aucune":
                    # Mode « Aucune » : le crayon seul suit le tracé.
                    width = pencil_width_for(sketch.width, sketch.height)
                    frame = overlay_pencil(frame, tip, width).convert("RGB")
                elif style == "Whiteboard":
                    # Whiteboard garde la photo d'origine main + marqueur.
                    frame = overlay_hand(
                        frame,
                        tip,
                        size=hand_size_for(sketch.width, sketch.height, resolved_hand)
                    ).convert("RGB")
                else:
                    # SpeedPaint / Colorisation : main illustrée au crayon.
                    width = max(
                        1,
                        int(min(sketch.width, sketch.height) * hand_ratio(resolved_hand))
                    )
                    frame = overlay_illustrated_hand(
                        frame, tip, width, tone=hand_tone
                    ).convert("RGB")

        if cues:
            text = cue_at(cues, (index + 0.5) / count * duration)

            if text:
                frame = draw_caption(frame, text, ink=CAPTION_INK)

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
    subtitles=False,
    adaptation=None,
    intensite_flou=40,
    hand_size="auto",
    hand_tone="moyenne",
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

    # yuv420p impose des dimensions paires
    width = int(size[0]) - (int(size[0]) % 2)
    height = int(size[1]) - (int(size[1]) % 2)
    size = (width, height)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    durations, audios, adjustments = plan_timeline(scenes)

    if any(audios) and speed != 1.0:
        raise ExportError(
            "La voix off impose une vitesse de 1 : on ne peut pas accélérer "
            "une narration sans la déformer."
        )

    expected = total_frames(scenes, fps, durations)

    fade_frames = max(2, int(fps * FADE_SECONDS)) if transition == "fade" else 0
    animes = transition in ("zoom", "slide")

    base_temp = Path(temp_dir) if temp_dir else TEMP_DIR
    base_temp.mkdir(parents=True, exist_ok=True)
    working_dir = Path(tempfile.mkdtemp(prefix="skribo_export_", dir=str(base_temp)))

    frame_paths = []
    scene_frame_counts = []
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
                f"Préparation de la scène {index + 1}/{len(scenes)}"
            )

            sketch, strokes, source = _prepare(
                scene, size, index + 1,
                adaptation=adaptation,
                intensite_flou=intensite_flou
            )

            cues = None

            if subtitles:
                cues = build_cues(scene.get("script", ""), durations[index])

            fade_in = fade_frames if (transition == "fade" and not is_first) else 0
            fade_out = fade_frames if (transition == "fade" and not is_last) else 0

            scene_style = scene.get("style", "Whiteboard")
            effective_hand_size = resolve_hand_size(
                scene_style, hand_size, scene.get("hand_size") or ""
            )

            frames_avant = len(frame_paths)

            for frame in _scene_frames(
                sketch,
                strokes,
                durations[index],
                fps,
                size,
                with_hand,
                thickness,
                scene_style,
                cues=cues,
                fade_in=fade_in,
                fade_out=fade_out,
                source=source,
                hand_size=effective_hand_size,
                hand_tone=hand_tone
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

            scene_frame_counts.append(len(frame_paths) - frames_avant)

        if animes and len(scenes) > 1:
            # Zoom / Glissement : les premières images de la scène suivante
            # sont composées avec la dernière image de la scène précédente.
            duree_images = transition_frame_count(fps)
            depart = 0

            for numero in range(len(scenes) - 1):
                debut_suivante = depart + scene_frame_counts[numero]
                images_suivante = scene_frame_counts[numero + 1]
                combien = min(duree_images, images_suivante)

                if combien > 0:
                    with Image.open(frame_paths[debut_suivante - 1]) as fichier:
                        precedente = fichier.convert("RGB").copy()

                    for rang in range(combien):
                        chemin = frame_paths[debut_suivante + rang]

                        with Image.open(chemin) as fichier:
                            courante = fichier.convert("RGB").copy()

                        progression = (rang + 1) / combien

                        if transition == "zoom":
                            melange = zoom_frame(precedente, courante, progression)
                        else:
                            melange = slide_frame(precedente, courante, progression)

                        melange.save(
                            chemin, format="PNG", optimize=False, compress_level=1
                        )

                depart = debut_suivante

        report(0.97, "Encodage du fichier MP4…")

        fps_out = fps * speed

        from moviepy import AudioFileClip, CompositeAudioClip, ImageSequenceClip

        clip = ImageSequenceClip(frame_paths, fps=fps_out)

        audio_clips = []
        loaded_audio = []
        offset = 0.0

        for duration, audio_info in zip(durations, audios):
            if audio_info:
                source = AudioFileClip(audio_info["path"])
                loaded_audio.append(source)
                audio_clips.append(
                    source.subclipped(audio_info["start"], audio_info["end"])
                    .with_start(offset)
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

        for audio in loaded_audio:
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
        "audio": bool(audio_clips),
        "subtitles": bool(subtitles),
        "elapsed": round(elapsed, 2),
        "bytes": output_path.stat().st_size,
    }


def safe_film_name(name, fallback="skribo_film"):
    """Nettoie un nom de film pour en faire un nom de fichier sûr."""
    cleaned = "".join(
        c for c in (name or "").strip() if c.isalnum() or c in "-_ "
    ).strip().replace(" ", "_")

    return cleaned or fallback
