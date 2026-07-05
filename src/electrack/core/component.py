"""DetectedComponent — UI ile çekirdek hat arasındaki veri sözleşmesi (T006).

Bkz. data-model.md §1 ve contracts/component-schema.md. UI yalnızca bu
alanlara güvenir; çıkarım detaylarını bilmez.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ComponentState = Literal["tracked", "unknown", "low_confidence"]


@dataclass
class DetectedComponent:
    track_id: int
    bbox: tuple[int, int, int, int]  # x, y, w, h (piksel, kare içi)
    type_id: str | None              # katalog component_type.code veya None (bilinmeyen)
    type_confidence: float           # 0..1
    part_number: str | None = None
    part_confidence: float | None = None
    raw_marking_text: str | None = None
    state: ComponentState = "tracked"

    def __post_init__(self) -> None:
        x, y, w, h = self.bbox
        if w <= 0 or h <= 0:
            raise ValueError(f"bbox genişlik/yükseklik pozitif olmalı: {self.bbox}")
        if not 0.0 <= self.type_confidence <= 1.0:
            raise ValueError(f"type_confidence 0..1 aralığında olmalı: {self.type_confidence}")
        if self.type_id is None and self.state == "tracked":
            # Tür belirlenemedi → durum 'unknown' olmalı (FR-006)
            self.state = "unknown"
