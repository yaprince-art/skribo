
from PIL import Image
import numpy as np
from io import BytesIO

def generate_draw_animation(sketch_image, duration_sec=5, fps=20):
    """
    Génère un GIF où le dessin apparaît progressivement.
    Retourne un objet BytesIO prêt à être affiché.
    """

    img = sketch_image.convert("L")
    arr = np.array(img)

    h, w = arr.shape

    frames = []
    total_frames = duration_sec * fps

    for i in range(total_frames):
        progress = (i + 1) / total_frames
        reveal_x = int(progress * w)

        frame = np.ones_like(arr) * 255
        frame[:, :reveal_x] = arr[:, :reveal_x]

        frames.append(Image.fromarray(frame))

    gif_buffer = BytesIO()

    frames[0].save(
        gif_buffer,
        format="GIF",
        save_all=True,
        append_images=frames[1:],
        duration=int(1000 / fps),
        loop=0,
    )

    gif_buffer.seek(0)

    return gif_buffer