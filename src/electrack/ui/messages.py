"""Uyarı/mesaj bileşenleri (T025) — FR-013, FR-014, FR-015.

Engellemeyen bilgi şeridi (advisory banner) ve kamera hata görünümü.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class AdvisoryBanner(QLabel):
    """Işık/mesafe/hareket ipuçları ve kapasite bildirimi — engellemeyen şerit."""

    _STYLE = (
        "background: rgba(240, 200, 60, 220); color: #222; padding: 6px 10px;"
        " border-radius: 4px; font-weight: 600;"
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(self._STYLE)
        self.setWordWrap(True)
        self.hide()
        self._advisories: list[str] = []
        self._capacity_note: str | None = None

    def set_advisories(self, advisories: list[str]) -> None:
        self._advisories = advisories
        self._refresh()

    def set_capacity_exceeded(self, exceeded: bool) -> None:
        # FR-015: sessizce atlamak yok — kullanıcıya açıkça söylenir
        self._capacity_note = (
            "Karede çok fazla komponent var — akıcılık için yalnızca en güvenilir "
            "tespitler gösteriliyor"
            if exceeded
            else None
        )
        self._refresh()

    def _refresh(self) -> None:
        lines = list(self._advisories)
        if self._capacity_note:
            lines.append(self._capacity_note)
        if lines:
            self.setText("  •  ".join(lines))
            self.show()
        else:
            self.hide()


class CameraErrorView(QWidget):
    """Kamera yok/izin reddi — net açıklama + çözüm yönergesi (FR-013)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        self._title = QLabel("Kameraya erişilemiyor")
        self._title.setStyleSheet("font-size: 18px; font-weight: 700;")
        self._title.setAlignment(Qt.AlignCenter)
        self._detail = QLabel()
        self._detail.setWordWrap(True)
        self._detail.setAlignment(Qt.AlignCenter)
        self._steps = QLabel(
            "Çözüm için:\n"
            "1. Kameranın bilgisayara bağlı olduğunu kontrol edin.\n"
            "2. Sistem ayarlarından bu uygulamaya kamera izni verin\n"
            "   (macOS: Sistem Ayarları → Gizlilik ve Güvenlik → Kamera).\n"
            "3. Kamerayı kullanan diğer uygulamaları kapatın.\n"
            "4. Araç çubuğundan farklı bir kamera seçin veya yeniden deneyin."
        )
        self._steps.setAlignment(Qt.AlignLeft)
        layout.addWidget(self._title)
        layout.addWidget(self._detail)
        layout.addSpacing(12)
        layout.addWidget(self._steps, alignment=Qt.AlignCenter)

    def set_message(self, message: str) -> None:
        self._detail.setText(message)
