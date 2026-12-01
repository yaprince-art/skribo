"""Rendu vidéo SKRIBO — transforme un storyboard en fichier MP4.

Ce module ne dépend pas de Streamlit : il doit pouvoir tourner dans un
worker FastAPI demain (voir docs/DECISIONS.md, décision 003 « architecture
core »).

Usage :
    from video_builder import build_film

    infos = build_film(scenes, "output/mon_film.mp4")
    print(infos["path"], infos["duration"])
"""

from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path

from PIL import Image

from core.hand import get_current_tip, overlay_hand
from core.live_draw import draw_progress
from core.sketch import convert_to_sketch
from core.stroke_composer import extract_strokes


DEFAULT_FPS = 24
DEFAULT_SIZE = (1280, 720)
BACKGROUND = (255, 255, 255)
DEFAULT_THICKNESS = 3


class ExportError(Exception):
    """Erreur lisible à afficher directement à l'utilisateur."""


def fit_size(src_w, src_h, dst_w, dst_h):
    """Calcule la taille dans laquelle l'image rentre sans déformation."""
    scale = min(dst_w / src_w, dst_h / src_h)
    return max(1, int(src_w * scale)), max(1, int(src_h * scale))


def frame_count(scene, fps):
    """Nombre d'images à produire pour une scène."""
    return max(1, int(round(float(scene["duration"]) * fps)))


def total_frames(scenes, fps):
    return sum(frame_count(scene, fps) for scene in scenes)


def _prepare_scene(scene, size):
    """Charge une scène et prépare son croquis et ses traits."""
    path = Path(scene["image"])

    if not path.exists():
        raise ExportError(
            f"Image introuvable pour la scène « {scene['title']} » : {path}"
        )

    try:
        with Image.open(path) as source:
            source = source.convert("RGB")
    except Exception as exc:
        raise ExportError(
            f"Impossible d'ouvrir l'image de la scène « {scene['title']} » : {exc}"
        ) from exc

    sketch = convert_to_sketch(source)

    width, height = fit_size(sketch.width, sketch.height, *size)
    sketch = sketch.resize((width, height), Image.LANCZOS)

    strokes = extract_strokes(sketch)

    if not strokes:
        raise ExportError(
            f"Aucun trait détecté dans la scène « {scene['title']} » : "
            "essayez une image plus contrastée."
        )

    return sketch, strokes


def _scene_frames(sketch, strokes, duration, fps, size, with_hand, thickness):
    """Génère les images d'une scène, centrées sur un fond blanc."""
    canvas_w, canvas_h = size
    offset_x = (canvas_w - sketch.width) // 2
    offset_y = (canvas_h - sketch.height) // 2

    count = max(1, int(round(float(duration) * fps)))

    for index in range(count):
        progress = (index + 1) / count

        frame = draw_progress(
            strokes,
            sketch.width,
            sketch.height,
            progress,
            thickness=thickness
        ).convert("RGB")

        if with_hand:
            frame = overlay_hand(
                frame,
                get_current_tip(strokes, progress)
            ).convert("RGB")

        if offset_x or offset_y:
            canvas = Image.new("RGB", (canvas_w, canvas_h), BACKGROUND)
            canvas.paste(frame, (offset_x, offset_y))
            frame = canvas

        yield frame


def build_film(
    scenes,
    output_path,
    fps=DEFAULT_FPS,
    size=DEFAULT_SIZE,
    with_hand=True,
    thickness=DEFAULT_THICKNESS,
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

    # yuv420p impose des dimensions paires
    width = int(size[0]) - (int(size[0]) % 2)
    height = int(size[1]) - (int(size[1]) % 2)
    size = (width, height)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    expected = total_frames(scenes, fps)

    base_temp = Path(temp_dir) if temp_dir else Path("temp")
    base_temp.mkdir(parents=True, exist_ok=True)
    working_dir = Path(tempfile.mkdtemp(prefix="skribo_export_", dir=str(base_temp)))

    frame_paths = []
    started = time.perf_counter()

    def report(fraction, message):
        if progress is not None:
            progress(min(max(fraction, 0.0), 1.0), message)

    try:
        rendered = 0

        for scene_index, scene in enumerate(scenes, start=1):
            report(
                rendered / expected,
                f"Préparation de la scène {scene_index}/{len(scenes)} : {scene['title']}"
            )

            sketch, strokes = _prepare_scene(scene, size)

            for frame in _scene_frames(
                sketch,
                strokes,
                scene["duration"],
                fps,
                size,
                with_hand,
                thickness
            ):
                frame_file = working_dir / f"frame_{rendered:06d}.png"
                frame.save(frame_file, format="PNG", optimize=False)
                frame_paths.append(str(frame_file))

                rendered += 1
                report(
                    rendered / expected,
                    f"Scène {scene_index}/{len(scenes)} — image {rendered}/{expected}"
                )

        report(0.97, "Encodage du fichier MP4…")

        from moviepy import ImageSequenceClip

        clip = ImageSequenceClip(frame_paths, fps=fps)
        clip.write_videofile(
            str(output_path),
            codec="libx264",
            audio=False,
            preset="medium",
            ffmpeg_params=["-pix_fmt", "yuv420p"],
            logger=None,
        )
        clip.close()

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
        "fps": fps,
        "size": size,
        "scenes": len(scenes),
        "duration": round(sum(float(s["duration"]) for s in scenes), 2),
        "elapsed": round(elapsed, 2),
        "bytes": output_path.stat().st_size,
    }


def safe_film_name(name, fallback="skribo_film"):
    """Nettoie un nom de film pour en faire un nom de fichier sûr."""
    cleaned = "".join(
        c for c in (name or "").strip() if c.isalnum() or c in "-_ "
    ).strip().replace(" ", "_")

    return cleaned or fallback
