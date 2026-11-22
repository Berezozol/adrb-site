"""Re-encoding of a downloaded photo into a small metadata-free JPEG preview.

Only the decoded pixels survive: the output is our own JPEG, so nothing foreign is served from
``/media/``. The input must be a JPEG or a PNG (by content, not by name) of at most 50 Mpx.
"""

from __future__ import annotations

import io
import warnings
from dataclasses import dataclass

from PIL import Image

from apps.core.images import MAX_PIXELS

from .sources.images import MarsImageError

__all__ = ["PREVIEW_MAX_SIZE", "Preview", "make_preview"]

PREVIEW_MAX_SIZE = 800
_QUALITY = 82
_FORMATS = ("JPEG", "PNG")
_KEPT_MODES = ("RGB", "L")
_DRAFT_SIZE = 1600


@dataclass(frozen=True, slots=True)
class Preview:
    content: bytes
    width: int
    height: int


def make_preview(data: bytes) -> Preview:
    """Fit the image into 800x800 (never enlarge) and encode it as a progressive JPEG."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=_FORMATS) as source:
                width, height = source.size
                if width * height > MAX_PIXELS:
                    raise MarsImageError("image has too many pixels")
                if source.format == "JPEG":
                    # Decode at a reduced scale (1/2, 1/4, 1/8): far less memory for huge frames.
                    source.draft("RGB", (_DRAFT_SIZE, _DRAFT_SIZE))
                source.load()
                image = _normalize(source)
    except MarsImageError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise MarsImageError("image has too many pixels") from None
    except (OSError, SyntaxError, ValueError, EOFError):
        raise MarsImageError("the file is not a valid JPEG or PNG image") from None

    image.thumbnail((PREVIEW_MAX_SIZE, PREVIEW_MAX_SIZE), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=_QUALITY, optimize=True, progressive=True)
    return Preview(content=buffer.getvalue(), width=image.width, height=image.height)


def _normalize(image: Image.Image) -> Image.Image:
    """RGB or L pixels without metadata; transparency is flattened onto white."""
    if image.mode in _KEPT_MODES:
        pixels = image.copy()
    elif image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        pixels = background
    else:
        pixels = image.convert("RGB")
    pixels.info = {}
    return pixels
