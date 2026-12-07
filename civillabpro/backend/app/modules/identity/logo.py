"""The organisation's logo for its letterhead (PLAT-017): checked and normalised when it is uploaded.

Whatever comes in, a PNG is stored. It is decoded and redrawn, so nothing but pixels survives, metadata included. A
photograph's orientation is applied, and anything larger than reports need is scaled down. The reports then deal with one
format whose transparency they all keep.
"""

from __future__ import annotations

import hashlib
import io

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.errors import Invalid

MAX_BYTES = 2 * 1024 * 1024
MAX_SIDE = 1200  # pixels kept: 300 dpi over 100 mm, more than any title block prints
MIN_SIDE = 16
MAX_PIXELS = 40_000_000  # refused before decoding, so a small file cannot unpack into gigabytes
FORMATS = {"PNG", "JPEG"}


def normalise_logo(raw: bytes) -> tuple[bytes, str]:
    """The logo as stored, a PNG, and its SHA-256. Raises Invalid for anything but a sound PNG or JPEG of a sensible size."""
    if len(raw) > MAX_BYTES:
        raise Invalid(f"The logo is {len(raw) / 1048576:.1f} MB; the limit is 2 MB. Save it smaller and upload it again.")
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in FORMATS:
                raise Invalid(f"The logo must be a PNG or JPEG image, not {im.format or 'this kind of file'}.")
            w, h = im.size
            if w * h > MAX_PIXELS:
                raise Invalid(f"The logo is {w} by {h} pixels; it must be under {MAX_PIXELS // 1_000_000} million pixels.")
            if min(w, h) < MIN_SIDE:
                raise Invalid(f"The logo is {w} by {h} pixels; each side must be at least {MIN_SIDE} pixels.")
            im.load()
            pic = ImageOps.exif_transpose(im)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError) as e:
        raise Invalid("The file is not a PNG or JPEG image, or it is damaged.") from e
    clear = pic.mode in ("RGBA", "LA", "PA") or (pic.mode == "P" and "transparency" in pic.info)
    pic = pic.convert("RGBA" if clear else "RGB")
    pic.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    pic.save(out, "PNG", optimize=True)
    data = out.getvalue()
    return data, hashlib.sha256(data).hexdigest()


def logo_size(png: bytes) -> tuple[int, int]:
    """Width and height in pixels of a stored logo."""
    with Image.open(io.BytesIO(png)) as im:
        return im.size
