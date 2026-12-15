"""Validate product photos and keep their public paths independent of the host."""
from io import BytesIO
import os
from pathlib import Path
from uuid import uuid4
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError

IMAGE_DIR = Path(os.getenv("PRODUCT_IMAGE_DIR", str(Path(__file__).resolve().parents[1] / "assets" / "product_images")))
IMAGE_PREFIX = "/product_images/"
MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 20_000_000


def save_product_image(data: bytes) -> str:
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Choose an image smaller than 5 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as original:
                if original.format not in {"JPEG", "PNG", "WEBP"}:
                    raise ValueError("Choose a JPG, PNG, or WebP image.")
                if original.width * original.height > MAX_PIXELS:
                    raise ValueError("Choose an image with fewer than 20 million pixels.")
                original.load()
                image = ImageOps.exif_transpose(original).convert("RGBA")
                image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
                IMAGE_DIR.mkdir(parents=True, exist_ok=True)
                filename = uuid4().hex + ".webp"
                # Re-encoding removes metadata and ignores the supplied filename.
                output = BytesIO()
                image.save(output, "WEBP", quality=88)
                (IMAGE_DIR / filename).write_bytes(output.getvalue())
                return IMAGE_PREFIX + filename
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError("This file could not be read as an image. Try a different photo.") from exc


def discard_pending_image(url: str) -> None:
    """Delete only a generated, unsaved image owned by the current editor."""
    import re
    if re.fullmatch(r"/product_images/[a-f0-9]{32}\.webp", url):
        (IMAGE_DIR / url.rsplit("/", 1)[1]).unlink(missing_ok=True)
