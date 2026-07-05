"""Komponent detay paneli (T032, T034) — FR-009, FR-010, FR-011.

Seçilen komponentin türü, tipik işlevi ve (mümkünse) spesifik parça numarası.
Parça no. belirlenemediğinde bunu AÇIKÇA söyler; okunan ham metin varsa gösterir.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from electrack.catalog.catalog import Catalog
from electrack.core.component import DetectedComponent
from electrack.export.missing_parts import append_missing_part
from electrack.pipeline.worker import PartIdentification

_TITLE_STYLE = "font-size: 16px; font-weight: 700;"
_MUTED_STYLE = "color: #888;"


class DetailPanel(QWidget):
    # Kullanıcı OCR okumasını elle düzeltti → yeniden eşleştirme istenir
    manual_marking_entered = Signal(str)

    def __init__(self, catalog: Catalog, parent=None, missing_parts_path: Path | None = None):
        super().__init__(parent)
        self._catalog = catalog
        self._missing_parts_path = missing_parts_path
        self._unmatched_text: str | None = None
        self.setMinimumWidth(260)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignTop)
        self._title = QLabel("Komponent seçilmedi")
        self._title.setStyleSheet(_TITLE_STYLE)
        self._title.setWordWrap(True)
        self._confidence = QLabel("")
        self._confidence.setStyleSheet(_MUTED_STYLE)
        divider = QFrame()
        divider.setFrameShape(QFrame.HLine)
        self._function = QLabel("")
        self._function.setWordWrap(True)
        self._part = QLabel("")
        self._part.setWordWrap(True)
        self._part.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._pinout = QLabel("")
        self._pinout.setWordWrap(True)
        self._pinout.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._hint = QLabel("Detay için canlı görüntüde bir işarete tıklayın.")
        self._hint.setStyleSheet(_MUTED_STYLE)
        self._hint.setWordWrap(True)
        # Katalog genişletme geri beslemesi: eşleşmeyen okuma → eksik-parça listesi
        self._missing_button = QPushButton("Eksik parça listesine ekle")
        self._missing_button.clicked.connect(self._save_missing_part)
        self._missing_button.hide()

        # OCR hatalı okuduğunda elle düzeltme (yeniden eşleştirme tetikler)
        self._manual_edit = QLineEdit()
        self._manual_edit.setPlaceholderText("İşaretlemeyi elle girin/düzeltin…")
        self._manual_edit.returnPressed.connect(self._submit_manual)
        self._manual_button = QPushButton("Ara")
        self._manual_button.clicked.connect(self._submit_manual)
        self._manual_row = QWidget()
        manual_layout = QHBoxLayout(self._manual_row)
        manual_layout.setContentsMargins(0, 4, 0, 0)
        manual_layout.addWidget(self._manual_edit, stretch=1)
        manual_layout.addWidget(self._manual_button)
        self._manual_row.hide()

        for w in (
            self._title,
            self._confidence,
            divider,
            self._function,
            self._part,
            self._pinout,
            self._hint,
            self._manual_row,
            self._missing_button,
        ):
            layout.addWidget(w)

    # --- durumlar ------------------------------------------------------------

    def clear_selection(self) -> None:
        self._title.setText("Komponent seçilmedi")
        self._confidence.setText("")
        self._function.setText("")
        self._part.setText("")
        self._pinout.setText("")
        self._hint.setText("Detay için canlı görüntüde bir işarete tıklayın.")
        self._unmatched_text = None
        self._missing_button.hide()
        self._manual_row.hide()
        self._manual_edit.clear()

    def show_component(self, comp: DetectedComponent) -> None:
        """Seçim anında tür bilgisi — OCR sonucu gelene dek 'okunuyor…' der."""
        info = self._catalog.get_type(comp.type_id) if comp.type_id else None
        if info is None:
            self._title.setText("Bilinmeyen komponent")
            self._function.setText(
                "Bu nesne bir komponent olarak algılandı ama türü belirlenemedi (FR-006)."
            )
        else:
            self._title.setText(info.display_name)
            self._function.setText(info.typical_function)
        self._confidence.setText(f"Tanıma güveni: %{comp.type_confidence * 100:.0f}")
        self._pinout.setText("")
        self._manual_row.show()
        self._manual_edit.setText(comp.raw_marking_text or "")
        if comp.part_number:
            self._part.setText(f"<b>Parça no:</b> {comp.part_number}")
            self._hint.setText("")
            # Daha önce tanınmış parça: pinout'u katalogdan getir (OCR gereksiz)
            match = self._catalog.match_part(comp.part_number)
            if match is not None:
                self._render_pinout(match.pinout)
        else:
            self._part.setText("")
            self._hint.setText("Üzerindeki işaretleme okunuyor…")

    def show_part_info(self, result: PartIdentification) -> None:
        """OCR + katalog sonucu (FR-009/FR-011 gösterim kuralları)."""
        self._pinout.setText("")
        self._unmatched_text = None
        self._missing_button.hide()
        self._missing_button.setEnabled(True)
        # Elle düzeltme her sonuçla birlikte sunulur; okunan metin ön-doldurulur
        self._manual_row.show()
        self._manual_edit.setText(result.raw_marking_text or "")
        if result.part_number:
            text = f"<b>Parça no:</b> {result.part_number}"
            if result.description:
                text += f"<br>{result.description}"
            if result.raw_marking_text:
                text += f"<br><span style='color:#888'>Okunan: {result.raw_marking_text}</span>"
            self._part.setText(text)
            self._hint.setText("")
            self._render_pinout(result.pinout)
        elif result.value:
            # Pasif komponent: işaretleme bir DEĞER (FR-011) — parça no. aranmaz
            text = f"<b>Değer:</b> {result.value}"
            if result.raw_marking_text:
                text += f"<br><span style='color:#888'>Okunan: {result.raw_marking_text}</span>"
            self._part.setText(text)
            self._hint.setText("")
        elif result.raw_marking_text:
            # Okundu ama katalogda yok → ham metin + açık bildirim (FR-009)
            self._part.setText(f"<b>Okunan işaretleme:</b> {result.raw_marking_text}")
            self._hint.setText("Parça numarası belirlenemedi (katalogda eşleşme yok).")
            self._unmatched_text = result.raw_marking_text
            self._missing_button.setText("Eksik parça listesine ekle")
            self._missing_button.show()
        else:
            # Hiç okunamadı → açıkça belirt (FR-011)
            self._part.setText("")
            self._hint.setText("Üzerindeki işaretleme okunamadı.")

    def show_freeze_hint(self) -> None:
        """Canlı akışta OCR çalışmaz — kullanıcıyı dondurmaya yönlendir."""
        self._hint.setText(
            "Parça numarasını okumak için görüntüyü dondurun (Dondur) — "
            "okuma otomatik başlar. İsterseniz aşağıya elle de girebilirsiniz."
        )

    def _submit_manual(self) -> None:
        text = self._manual_edit.text().strip()
        if text:
            self.manual_marking_entered.emit(text)

    def _save_missing_part(self) -> None:
        """Eşleşmeyen okumayı eksik-parça listesine ekle (açık kullanıcı eylemi)."""
        if not self._unmatched_text:
            return
        added = append_missing_part(self._unmatched_text, self._missing_parts_path)
        self._missing_button.setText("Listeye eklendi ✓" if added else "Zaten listede")
        self._missing_button.setEnabled(False)  # yeni seçimde yeniden etkinleşir

    def _render_pinout(self, pinout) -> None:
        """Bacaklar ve işlevleri — paket varyantı başına bir tablo."""
        if not pinout:
            return
        parts: list[str] = ["<b>Bacaklar (pinout):</b>"]
        for variant in pinout:
            rows = "".join(
                "<tr>"
                f"<td style='padding:1px 8px 1px 0; color:#888'>{pin}</td>"
                f"<td style='padding:1px 8px 1px 0'><b>{name}</b></td>"
                f"<td style='padding:1px 0'>{func}</td>"
                "</tr>"
                for pin, name, func in variant.pins
            )
            parts.append(
                f"<div style='margin-top:4px'>Paket: <i>{variant.package}</i></div>"
                f"<table cellspacing='0'>{rows}</table>"
            )
        self._pinout.setText("".join(parts))
