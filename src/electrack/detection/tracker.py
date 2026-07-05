"""Tracker (T019) — kareler arası IoU/centroid eşleştirme, research.md R4.

Her tespite kararlı bir `track_id` verir (FR-005); N ardışık karede
eşleşmeyen track düşer (data-model.md durum geçişleri).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from electrack import config
from electrack.core.component import DetectedComponent
from electrack.detection.detector import Detection


@dataclass
class _Track:
    track_id: int
    bbox: tuple[int, int, int, int]
    type_id: str | None
    misses: int = 0
    part_number: str | None = None
    part_confidence: float | None = None
    raw_marking_text: str | None = None


@dataclass
class Tracker:
    iou_threshold: float = config.TRACKER_IOU_THRESHOLD
    max_misses: int = config.TRACKER_MAX_MISSES
    _tracks: list[_Track] = field(default_factory=list)
    _next_id: int = 1

    def update(self, detections: list[Detection]) -> list[DetectedComponent]:
        """Yeni kare tespitlerini mevcut track'lerle eşleştir; bileşen listesi döndür."""
        unmatched = list(range(len(detections)))
        assigned: dict[int, _Track] = {}

        # Greedy IoU eşleştirme: en yüksek IoU'lu (track, tespit) çiftinden başla
        pairs: list[tuple[float, _Track, int]] = []
        for track in self._tracks:
            for di in unmatched:
                iou = _iou(track.bbox, detections[di].bbox)
                if iou >= self.iou_threshold:
                    pairs.append((iou, track, di))
        pairs.sort(key=lambda p: -p[0])
        used_tracks: set[int] = set()
        for _, track, di in pairs:
            if track.track_id in used_tracks or di not in unmatched:
                continue
            used_tracks.add(track.track_id)
            unmatched.remove(di)
            assigned[di] = track

        # Eşleşen track'leri güncelle
        for di, track in assigned.items():
            det = detections[di]
            track.bbox = det.bbox
            track.misses = 0
            if det.type_id != track.type_id:
                # Tür değişti → önceki parça-no bilgisi geçersiz
                track.type_id = det.type_id
                track.part_number = None
                track.part_confidence = None
                track.raw_marking_text = None

        # Eşleşmeyen tespitler → yeni track
        for di in unmatched:
            det = detections[di]
            track = _Track(track_id=self._next_id, bbox=det.bbox, type_id=det.type_id)
            self._next_id += 1
            self._tracks.append(track)
            assigned[di] = track

        # Eşleşmeyen track'ler → miss sayacı; limit aşımı → düşür
        matched_ids = {t.track_id for t in assigned.values()}
        for track in self._tracks:
            if track.track_id not in matched_ids:
                track.misses += 1
        self._tracks = [t for t in self._tracks if t.misses <= self.max_misses]

        components: list[DetectedComponent] = []
        for di, det in enumerate(detections):
            track = assigned[di]
            components.append(
                DetectedComponent(
                    track_id=track.track_id,
                    bbox=det.bbox,
                    type_id=det.type_id,
                    type_confidence=det.type_confidence,
                    part_number=track.part_number,
                    part_confidence=track.part_confidence,
                    raw_marking_text=track.raw_marking_text,
                    state=_state_for(det),
                )
            )
        return components

    def attach_part_info(
        self,
        track_id: int,
        part_number: str | None,
        part_confidence: float | None,
        raw_marking_text: str | None,
    ) -> None:
        """OCR sonucu track'e iliştirilir; sonraki karelerde korunur (US2)."""
        for track in self._tracks:
            if track.track_id == track_id:
                track.part_number = part_number
                track.part_confidence = part_confidence
                track.raw_marking_text = raw_marking_text
                return

    def reset(self) -> None:
        self._tracks.clear()


def _state_for(det: Detection) -> str:
    if det.type_id is None:
        return "unknown"  # FR-006
    if det.type_confidence < config.TYPE_CONF_THRESHOLD + config.LOW_CONF_BAND:
        return "low_confidence"  # eşik civarı bant (data-model.md)
    return "tracked"


def _iou(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
    ax1, ay1, aw, ah = a
    bx1, by1, bw, bh = b
    ax2, ay2 = ax1 + aw, ay1 + ah
    bx2, by2 = bx1 + bw, by1 + bh
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    union = aw * ah + bw * bh - inter
    return inter / union if union > 0 else 0.0
