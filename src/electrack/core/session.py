"""RecognitionFrame ve FrameQuality — geçici kare/oturum durumu (T007).

Bkz. data-model.md §2–§3. Kalıcı değildir; yalnızca kullanıcı dışa aktardığında
raster görüntüye dönüşür (FR-012).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import numpy as np

from electrack.core.component import DetectedComponent

DistanceHint = Literal["too_far", "too_close", "ok"]


@dataclass
class FrameQuality:
    brightness: float = 0.0
    contrast: float = 0.0
    motion_blur: float = 0.0
    distance_hint: DistanceHint = "ok"
    advisories: list[str] = field(default_factory=list)


@dataclass
class RecognitionFrame:
    image: np.ndarray  # BGR kare
    components: list[DetectedComponent] = field(default_factory=list)
    frame_quality: FrameQuality = field(default_factory=FrameQuality)
    is_frozen: bool = False
    capacity_exceeded: bool = False  # ~50 üstü zarif bozulma bayrağı (FR-015)
