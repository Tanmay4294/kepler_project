from dataclasses import dataclass
from math import sqrt

import cv2
import numpy as np
from PIL import Image

from ..config import MAX_OCR_EDGE, MAX_OCR_PIXELS


Box = tuple[float, float, float, float]
Size = tuple[int, int]


def bounded_scale(width: float, height: float, target: float, *, round_up: bool = False) -> float:
    # PDF raster dimensions round up to pixel edges.
    edge = MAX_OCR_EDGE - int(round_up)
    pixels = MAX_OCR_PIXELS - (2 * MAX_OCR_EDGE + 1 if round_up else 0)
    return min(
        target, edge / max(width, height),
        sqrt(pixels / (width * height)),
    )


@dataclass
class PreparedImage:
    image: Image.Image
    original_size: Size
    rotation: int = 0

    def original_box(self, bbox: Box) -> Box:
        """Undo OSD rotation and resizing, using pixel edges as coordinates."""
        x0, y0, x1, y1 = bbox
        width, height = self.image.size
        match self.rotation:
            case 90:
                x0, y0, x1, y1 = y0, width - x1, y1, width - x0
                width, height = height, width
            case 180:
                x0, y0, x1, y1 = width - x1, height - y1, width - x0, height - y0
            case 270:
                x0, y0, x1, y1 = height - y1, x0, height - y0, x1
                width, height = height, width
        sx, sy = self.original_size[0] / width, self.original_size[1] / height
        return x0 * sx, y0 * sy, x1 * sx, y1 * sy

    def orient(self, clockwise: int) -> None:
        transpose = {
            90: Image.Transpose.ROTATE_270,
            180: Image.Transpose.ROTATE_180,
            270: Image.Transpose.ROTATE_90,
        }
        if clockwise in transpose:
            self.image = self.image.transpose(transpose[clockwise])
            self.rotation = clockwise


def prepare_image(image: Image.Image) -> PreparedImage:
    original_size = image.size
    scale = bounded_scale(*original_size, 1.0)
    if scale < 1.0:
        size = tuple(max(1, int(dimension * scale)) for dimension in original_size)
        image = image.resize(size, resample=Image.Resampling.LANCZOS)

    gray = np.asarray(image.convert("L"))
    if min(gray.shape) >= 32:
        # Sample contrast without copying or sorting the full raster.
        low, high = np.percentile(gray[::4, ::4], [2, 98])
        if 0 < high - low < 100:
            gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
            gray = cv2.medianBlur(gray, 3)
        # Uneven background can hide text from a global threshold.
        background = cv2.resize(gray, (8, 8), interpolation=cv2.INTER_AREA)
        if np.percentile(background, 90) - np.percentile(background, 10) > 45:
            gray = cv2.adaptiveThreshold(
                gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11
            )
    return PreparedImage(Image.fromarray(gray), original_size)
