"""Anlık görüntü dışa aktarımı (T037) — FR-012, research.md R9.

Kare + overlay QPainter ile tek raster görüntüye gömülür ve kullanıcının seçtiği
konuma yazılır. Uygulama içi geçmiş tutulmaz; bu fonksiyon başka hiçbir yere
kopya bırakmaz.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QImage, QPainter

from electrack.core.session import RecognitionFrame
from electrack.ui.camera_view import draw_overlay, frame_to_qimage


def export_snapshot(rec: RecognitionFrame, display_names: dict[str, str], path: str | Path) -> Path:
    """Overlay gömülü tek görüntü dosyası üretir; yazılan yolu döndürür."""
    path = Path(path)
    image: QImage = frame_to_qimage(rec.image)
    painter = QPainter(image)
    # Ekrandakiyle aynı çizim — ölçek 1 (görüntü koordinatları)
    draw_overlay(painter, rec.components, display_names, selected_track_id=None, scale=1.0)
    painter.end()
    fmt = "JPEG" if path.suffix.lower() in {".jpg", ".jpeg"} else "PNG"
    if not image.save(str(path), fmt):
        raise OSError(f"Görüntü yazılamadı: {path}")
    return path
