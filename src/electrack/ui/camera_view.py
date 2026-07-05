"""Kamera görünümü + overlay çizimi (T024) — FR-003, FR-004, FR-006.

BGR kareyi gösterir; komponent kutularını ve tür etiketlerini üstüne çizer.
Tıklama → komponent seçimi sinyali (US2). Overlay çizim mantığı `draw_overlay`
fonksiyonunda ayrıktır; snapshot dışa aktarımı (T037) aynı fonksiyonu kullanır,
böylece dışa aktarılan görüntü ekrandakiyle birebir aynıdır.
"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from electrack.core.component import DetectedComponent
from electrack.core.session import RecognitionFrame

UNKNOWN_LABEL = "Bilinmeyen komponent"

# Durum → çerçeve rengi
_STATE_COLORS = {
    "tracked": QColor(80, 220, 100),
    "low_confidence": QColor(240, 200, 60),
    "unknown": QColor(200, 120, 240),
}
_SELECTED_COLOR = QColor(60, 160, 255)


def frame_to_qimage(frame: np.ndarray) -> QImage:
    """BGR ndarray → QImage (kopyalı, yaşam süresi güvenli)."""
    h, w = frame.shape[:2]
    return QImage(frame.data, w, h, 3 * w, QImage.Format_BGR888).copy()


def draw_overlay(
    painter: QPainter,
    components: list[DetectedComponent],
    display_names: dict[str, str],
    selected_track_id: int | None = None,
    scale: float = 1.0,
) -> None:
    """İşaret kutuları + etiketler; görüntü koordinatları `scale` ile çarpılır."""
    font = QFont()
    font.setPointSizeF(max(9.0, 11.0 * scale))
    painter.setFont(font)
    for comp in components:
        x, y, w, h = (v * scale for v in comp.bbox)
        selected = comp.track_id == selected_track_id
        color = _SELECTED_COLOR if selected else _STATE_COLORS.get(comp.state, QColor("gray"))
        pen = QPen(color, 3 if selected else 2)
        painter.setPen(pen)
        painter.drawRect(int(x), int(y), int(w), int(h))

        if comp.type_id is None:
            # FR-006: bilinmeyen işaretlenir ama kalabalık kartta onlarca uzun
            # etiket görüntüyü kapatıyor — kompakt "?" rozeti; tam ad detay panelinde
            label = "?"
        else:
            label = display_names.get(comp.type_id, comp.type_id)
            if comp.part_number:
                label = f"{label} · {comp.part_number}"
        metrics = painter.fontMetrics()
        text_w = metrics.horizontalAdvance(label) + 8
        text_h = metrics.height() + 4
        ty = int(y) - text_h if y >= text_h else int(y + h)
        painter.fillRect(int(x), ty, text_w, text_h, QColor(0, 0, 0, 170))
        painter.setPen(QPen(color))
        painter.drawText(int(x) + 4, ty + metrics.ascent() + 2, label)


class CameraView(QWidget):
    """Canlı kare + overlay; tıklamayla komponent seçimi.

    Odak modu: bir komponent seçiliyken yalnızca o çizilir; boş bir alana
    tıklanınca seçim bırakılır ve tüm komponentler yeniden gösterilir.
    """

    component_selected = Signal(int)  # track_id (US2)
    selection_cleared = Signal()  # boş alana tıklama → odak modundan çık

    _MAX_ZOOM = 5.0

    def __init__(self, display_names: dict[str, str], parent=None):
        super().__init__(parent)
        self._display_names = display_names
        self._frame: RecognitionFrame | None = None
        self._pixmap: QPixmap | None = None
        self._selected_track_id: int | None = None
        self._zoom = 1.0  # fare tekerleğiyle dijital yakınlaştırma (1x–5x)
        self._pan_x = 0.0  # zoom > 1 iken görüntü kaydırma ofseti (widget pikseli)
        self._pan_y = 0.0
        self.setMinimumSize(480, 360)

    # --- veri güncelleme ----------------------------------------------------

    def update_frame(self, rec: RecognitionFrame) -> None:
        self._frame = rec
        self._pixmap = QPixmap.fromImage(frame_to_qimage(rec.image))
        # Seçili komponent kaybolduysa seçimi bırak
        if self._selected_track_id is not None and not any(
            c.track_id == self._selected_track_id for c in rec.components
        ):
            self._selected_track_id = None
        self.update()

    def select_component(self, track_id: int | None) -> None:
        self._selected_track_id = track_id
        self.update()

    def visible_components(self) -> list[DetectedComponent]:
        """Çizilecek komponentler: odak modunda yalnızca seçili olan."""
        if self._frame is None:
            return []
        if self._selected_track_id is not None:
            return [c for c in self._frame.components if c.track_id == self._selected_track_id]
        return list(self._frame.components)

    # --- çizim ----------------------------------------------------------------

    def _image_geometry(self) -> tuple[float, float, float]:
        """(ölçek, x-ofset, y-ofset): en-boy korumalı yerleşim × kullanıcı zoom'u."""
        if self._pixmap is None or self._pixmap.width() == 0:
            return 1.0, 0.0, 0.0
        pw, ph = self._pixmap.width(), self._pixmap.height()
        scale = min(self.width() / pw, self.height() / ph) * self._zoom
        off_x = (self.width() - pw * scale) / 2 + self._pan_x
        off_y = (self.height() - ph * scale) / 2 + self._pan_y
        return scale, off_x, off_y

    def _clamp_pan(self) -> None:
        """Zoom'lu görüntü kenarlardan içeri kaçmasın; 1x'te kaydırma sıfır."""
        if self._pixmap is None or self._zoom <= 1.0:
            self._pan_x = self._pan_y = 0.0
            return
        pw, ph = self._pixmap.width(), self._pixmap.height()
        scale = min(self.width() / pw, self.height() / ph) * self._zoom
        for axis, widget_len, img_len in (("x", self.width(), pw), ("y", self.height(), ph)):
            shown = img_len * scale
            base = (widget_len - shown) / 2
            pan = self._pan_x if axis == "x" else self._pan_y
            # Görüntü kadrajdan küçükse ortala; büyükse kenar boşluk bırakmadan
            # kaydır: off = base + pan ∈ [widget_len - shown, 0]
            pan = 0.0 if shown <= widget_len else min(-base, max(widget_len - shown - base, pan))
            if axis == "x":
                self._pan_x = pan
            else:
                self._pan_y = pan

    def zoom_at(self, widget_x: float, widget_y: float, factor: float) -> None:
        """İmleç altındaki görüntü noktası sabit kalacak şekilde yakınlaştır."""
        old_scale, old_off_x, old_off_y = self._image_geometry()
        new_zoom = max(1.0, min(self._MAX_ZOOM, self._zoom * factor))
        if new_zoom == self._zoom:
            return
        # İmlecin gösterdiği görüntü noktası
        ix = (widget_x - old_off_x) / old_scale
        iy = (widget_y - old_off_y) / old_scale
        self._zoom = new_zoom
        # Yeni ölçekte aynı görüntü noktası imleç altında kalsın
        new_scale = self._image_geometry()[0]
        pw, ph = self._pixmap.width(), self._pixmap.height()
        base_x = (self.width() - pw * new_scale) / 2
        base_y = (self.height() - ph * new_scale) / 2
        self._pan_x = widget_x - ix * new_scale - base_x
        self._pan_y = widget_y - iy * new_scale - base_y
        self._clamp_pan()
        self.update()

    def wheelEvent(self, event) -> None:
        if self._pixmap is None:
            return
        delta = event.angleDelta().y()
        if delta == 0:
            return
        factor = 1.15 ** (delta / 120)
        pos = event.position()
        self.zoom_at(pos.x(), pos.y(), factor)
        event.accept()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(20, 20, 24))
        if self._pixmap is None or self._frame is None:
            painter.setPen(QColor(170, 170, 170))
            painter.drawText(self.rect(), Qt.AlignCenter, "Kamera bekleniyor…")
            painter.end()
            return
        scale, off_x, off_y = self._image_geometry()
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        target = QRectF(off_x, off_y, self._pixmap.width() * scale, self._pixmap.height() * scale)
        painter.drawPixmap(target, self._pixmap, QRectF(self._pixmap.rect()))
        painter.translate(off_x, off_y)
        draw_overlay(
            painter,
            self.visible_components(),
            self._display_names,
            self._selected_track_id,
            scale,
        )
        if self._frame.is_frozen:
            painter.resetTransform()
            painter.setPen(QColor(255, 255, 255))
            painter.fillRect(8, 8, 120, 26, QColor(200, 60, 60, 200))
            painter.drawText(16, 26, "DONDURULDU")
        painter.end()

    # --- etkileşim -------------------------------------------------------------

    def mousePressEvent(self, event) -> None:
        if self._frame is None:
            return
        scale, off_x, off_y = self._image_geometry()
        ix = (event.position().x() - off_x) / scale
        iy = (event.position().y() - off_y) / scale
        # En küçük (en spesifik) kutuyu seç — iç içe kutularda doğru hedef.
        # Odak modunda yalnızca görünen (seçili) kutu hedeflenebilir; gizli bir
        # kutuya denk gelen tıklama "boş alan" sayılır ve odaktan çıkarır.
        hit: DetectedComponent | None = None
        for comp in sorted(self.visible_components(), key=lambda c: c.bbox[2] * c.bbox[3]):
            x, y, w, h = comp.bbox
            if x <= ix <= x + w and y <= iy <= y + h:
                hit = comp
                break
        if hit is not None:
            self._selected_track_id = hit.track_id
            self.update()
            self.component_selected.emit(hit.track_id)
        elif self._selected_track_id is not None:
            # Boş alana tıklama → odaktan çık, tüm komponentleri geri göster
            self._selected_track_id = None
            self.update()
            self.selection_cleared.emit()
