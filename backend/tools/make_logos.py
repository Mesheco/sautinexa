"""Makes the logo versions in branding/, the dashboard and the installer from the official logo.

    cd backend
    python tools/make_logos.py

It needs Pillow and NumPy. The official picture, branding/sautinexa-logo.png, is never
changed: every version is cut or recoloured from it, with the same shapes and proportions.
All of them are pixel pictures. None is an editable vector drawing.
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
BRANDING = ROOT / "branding"
PUBLIC = ROOT / "frontend" / "public" / "brand"

NAVY = (16, 27, 51)
IVORY = (248, 246, 240)
SYMBOL_ENDS = 802
NAME_BEGINS = 738  # the letter S stands above the right tip of the book
WORD_ENDS = 392  # above "Where the Word Meets Intelligence."
SIDE = 1024


def trim(image: Image.Image) -> Image.Image:
    return image.crop(image.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox())


def without_paper(pixels: np.ndarray) -> np.ndarray:
    """Takes the white glow around the cross out, so that it does not look grey on navy."""
    white = pixels[..., :3].min(axis=2) / 255
    white = np.where(white > 0.12, white, 0)
    colour = (pixels[..., :3] - 255 * white[..., None]) / (1.001 - white[..., None])
    return np.dstack([colour.clip(0, 255), pixels[..., 3] * (1 - white)])


def how_navy(pixels: np.ndarray) -> np.ndarray:
    red, green, blue = pixels[..., 0], pixels[..., 1], pixels[..., 2]
    light = 0.3 * red + 0.59 * green + 0.11 * blue
    return np.maximum((blue - red) / 70, (105 - light) / 40).clip(0, 1)[..., None]


def picture(colour: np.ndarray, alpha: np.ndarray) -> Image.Image:
    return Image.fromarray(np.dstack([colour, alpha]).clip(0, 255).astype(np.uint8))


def name_only(image: Image.Image) -> Image.Image:
    """The symbol and the name, without the small print that cannot be read in a header."""
    pixels = np.asarray(image).copy()
    pixels[WORD_ENDS:, SYMBOL_ENDS:] = 0
    return trim(Image.fromarray(pixels))


def symbol(image: Image.Image) -> Image.Image:
    pixels = np.asarray(image)[:, :SYMBOL_ENDS].copy()
    pixels[:WORD_ENDS, NAME_BEGINS:] = 0
    return trim(Image.fromarray(pixels))


def tile(mark: Image.Image) -> Image.Image:
    """The whole symbol on a rounded ivory square."""
    square = Image.new("RGBA", (SIDE, SIDE))
    ImageDraw.Draw(square).rounded_rectangle((0, 0, SIDE - 1, SIDE - 1), 200, fill=(*IVORY, 255))
    width = 920
    fitted = mark.resize((width, round(mark.height * width / mark.width)), Image.LANCZOS)
    square.alpha_composite(fitted, ((SIDE - width) // 2, (SIDE - fitted.height) // 2))
    return square


def save_small(image: Image.Image, name: str, width: int) -> None:
    small = image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)
    small.save(PUBLIC / f"{name}.webp", quality=88, method=6)


def main() -> None:
    PUBLIC.mkdir(parents=True, exist_ok=True)
    official = Image.open(BRANDING / "sautinexa-logo.png").convert("RGBA")
    pixels = np.asarray(official).astype(np.float32)

    clear = without_paper(pixels)
    navy = how_navy(clear)
    on_dark = picture(clear[..., :3] * (1 - navy) + np.array(IVORY) * navy, clear[..., 3])
    # One colour: gold becomes a lighter tint, or the open book would be one solid shape.
    alpha = clear[..., 3] * (0.6 + 0.4 * navy[..., 0])
    for name, colour in {"navy": NAVY, "white": (255, 255, 255)}.items():
        version = picture(np.full_like(pixels[..., :3], colour), alpha)
        trim(version).save(BRANDING / f"sautinexa-logo-one-colour-{name}.png")

    trim(on_dark).save(BRANDING / "sautinexa-logo-on-dark.png")
    symbol(official).save(BRANDING / "sautinexa-symbol.png")
    symbol(on_dark).save(BRANDING / "sautinexa-symbol-on-dark.png")
    save_small(trim(official), "logo", 1080)
    save_small(trim(on_dark), "logo-on-dark", 1080)
    save_small(name_only(on_dark), "name-on-dark", 480)

    icon = tile(symbol(official))
    icon.resize((512, 512), Image.LANCZOS).save(BRANDING / "sautinexa-icon.png")
    icon.resize((192, 192), Image.LANCZOS).save(PUBLIC / "icon.png")
    sizes = [(side, side) for side in (16, 20, 24, 32, 48, 64, 128, 256)]
    icon.save(ROOT / "installer" / "sautinexa.ico", sizes=sizes)


if __name__ == "__main__":
    main()
