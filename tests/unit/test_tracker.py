"""Tracker birim testleri (T041 — research.md R4, FR-005)."""

from electrack.detection.detector import Detection
from electrack.detection.tracker import Tracker


def det(x, y, w=40, h=30, type_id="ic", conf=0.9):
    return Detection(bbox=(x, y, w, h), type_id=type_id, type_confidence=conf)


def test_stable_id_across_small_movement():
    """Kart yavaşça hareket eder → aynı track_id korunur (FR-005)."""
    tracker = Tracker()
    first = tracker.update([det(100, 100)])
    second = tracker.update([det(106, 103)])  # hafif kayma
    assert first[0].track_id == second[0].track_id


def test_new_component_gets_new_id():
    tracker = Tracker()
    first = tracker.update([det(100, 100)])
    both = tracker.update([det(100, 100), det(400, 300)])
    ids = {c.track_id for c in both}
    assert first[0].track_id in ids
    assert len(ids) == 2


def test_track_dropped_after_max_misses():
    """N ardışık karede eşleşmeyen track düşer (data-model.md geçişleri)."""
    tracker = Tracker(max_misses=2)
    first = tracker.update([det(100, 100)])
    old_id = first[0].track_id
    for _ in range(3):
        tracker.update([])  # komponent kayboldu
    revived = tracker.update([det(100, 100)])
    assert revived[0].track_id != old_id  # eski kimlik geri dönmez


def test_state_unknown_for_null_type():
    tracker = Tracker()
    result = tracker.update([det(50, 50, type_id=None, conf=0.4)])
    assert result[0].state == "unknown"


def test_state_low_confidence_near_threshold():
    """Güven eşik civarında → low_confidence (data-model.md bant)."""
    tracker = Tracker()
    result = tracker.update([det(50, 50, conf=0.52)])
    assert result[0].state == "low_confidence"
    result = tracker.update([det(50, 50, conf=0.95)])
    assert result[0].state == "tracked"


def test_part_info_survives_across_frames():
    """OCR sonucu track'e iliştirilir ve sonraki karelerde korunur (US2)."""
    tracker = Tracker()
    first = tracker.update([det(100, 100)])
    tid = first[0].track_id
    tracker.attach_part_info(tid, "LM358", 0.9, "LM358N")
    nxt = tracker.update([det(103, 101)])
    assert nxt[0].part_number == "LM358"
    assert nxt[0].raw_marking_text == "LM358N"


def test_part_info_cleared_when_type_changes():
    """Tür değişirse eski parça bilgisi geçersizleşir."""
    tracker = Tracker()
    first = tracker.update([det(100, 100, type_id="ic")])
    tid = first[0].track_id
    tracker.attach_part_info(tid, "LM358", 0.9, "LM358N")
    changed = tracker.update([det(100, 100, type_id="resistor")])
    assert changed[0].track_id == tid
    assert changed[0].part_number is None
