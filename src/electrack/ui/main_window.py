"""Ana pencere (T023, T026, T033, T036) — kamera seçimi, worker bağlama, aksiyonlar."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QComboBox,
    QDockWidget,
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QStackedLayout,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from electrack import config
from electrack.capture.camera_source import CameraSource, list_cameras
from electrack.catalog.catalog import Catalog
from electrack.core.logging import get_logger
from electrack.core.session import RecognitionFrame
from electrack.detection.detector import Detector
from electrack.export.snapshot import export_snapshot
from electrack.ocr.part_reader import PartReader
from electrack.pipeline.worker import PartIdentification, PipelineWorker
from electrack.ui.camera_view import CameraView
from electrack.ui.detail_panel import DetailPanel
from electrack.ui.messages import AdvisoryBanner, CameraErrorView

log = get_logger("ui")


class MainWindow(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Electrack — Komponent Tanıma")
        self.resize(1100, 720)

        self._catalog = Catalog(config.CATALOG_DB_PATH)
        self._display_names = self._load_display_names()
        self._worker: PipelineWorker | None = None
        self._selected_track_id: int | None = None

        # --- merkez: kamera görünümü / hata görünümü + uyarı şeridi ---
        self._camera_view = CameraView(self._display_names)
        self._error_view = CameraErrorView()
        central = QWidget()
        self._stack = QStackedLayout()
        self._stack.addWidget(self._camera_view)
        self._stack.addWidget(self._error_view)
        wrapper = QVBoxLayout(central)
        wrapper.setContentsMargins(0, 0, 0, 0)
        self._banner = AdvisoryBanner()
        wrapper.addWidget(self._banner)
        wrapper.addLayout(self._stack)
        self.setCentralWidget(central)

        # --- sağ: detay paneli (US2) ---
        self._detail_panel = DetailPanel(self._catalog)
        dock = QDockWidget("Komponent Detayı", self)
        dock.setWidget(self._detail_panel)
        dock.setFeatures(QDockWidget.DockWidgetMovable)
        self.addDockWidget(Qt.RightDockWidgetArea, dock)

        # --- araç çubuğu ---
        toolbar = QToolBar("Denetimler")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        self._camera_combo = QComboBox()
        cameras = list_cameras()
        for idx in cameras:
            self._camera_combo.addItem(f"Kamera {idx}", idx)
        self._camera_combo.currentIndexChanged.connect(self._restart_worker)
        toolbar.addWidget(self._camera_combo)

        self._freeze_action = QAction("Dondur", self)
        self._freeze_action.setCheckable(True)
        self._freeze_action.toggled.connect(self._toggle_freeze)
        toolbar.addAction(self._freeze_action)

        self._rotate_action = QAction("Döndür ⟳", self)
        self._rotate_action.setToolTip(
            "Görüntüyü saat yönünde 90° döndür — yan/ters duran kartlarda okuma kolaylaşır"
        )
        self._rotate_action.triggered.connect(self._rotate_view)
        toolbar.addAction(self._rotate_action)

        self._export_action = QAction("Dışa aktar", self)
        self._export_action.triggered.connect(self._export_snapshot)
        toolbar.addAction(self._export_action)

        retry_action = QAction("Yeniden dene", self)
        retry_action.triggered.connect(self._restart_worker)
        toolbar.addAction(retry_action)

        self._camera_view.component_selected.connect(self._on_component_selected)
        self._camera_view.selection_cleared.connect(self._on_selection_cleared)
        self._detail_panel.manual_marking_entered.connect(self._on_manual_marking)

        if cameras:
            self._start_worker(cameras[0])
        else:
            self._show_camera_error(
                "Hiç kamera bulunamadı. Bir web/USB kamera bağlayıp 'Yeniden dene'ye basın."
            )

    # --- worker yaşam döngüsü -------------------------------------------------

    def _start_worker(self, device_index: int) -> None:
        detector = Detector()
        part_reader = PartReader()
        self._worker = PipelineWorker(
            camera=CameraSource(device_index),
            detector=detector,
            part_reader=part_reader if part_reader.is_available else None,
            catalog=self._catalog,
        )
        self._worker.frame_ready.connect(self._on_frame, Qt.QueuedConnection)
        self._worker.quality_advisory.connect(self._banner.set_advisories, Qt.QueuedConnection)
        self._worker.capacity_exceeded.connect(
            self._banner.set_capacity_exceeded, Qt.QueuedConnection
        )
        self._worker.camera_error.connect(self._show_camera_error, Qt.QueuedConnection)
        self._worker.part_info_ready.connect(self._on_part_info, Qt.QueuedConnection)
        self._stack.setCurrentWidget(self._camera_view)
        self._worker.start()

    def _stop_worker(self) -> None:
        if self._worker is not None:
            self._worker.stop()
            self._worker = None

    def _restart_worker(self) -> None:
        self._stop_worker()
        device = self._camera_combo.currentData()
        self._freeze_action.setChecked(False)
        self._start_worker(device if device is not None else 0)

    def closeEvent(self, event) -> None:
        self._stop_worker()
        super().closeEvent(event)

    # --- sinyal işleyiciler -----------------------------------------------------

    def _on_frame(self, rec: RecognitionFrame) -> None:
        self._camera_view.update_frame(rec)

    def _show_camera_error(self, message: str) -> None:
        self._error_view.set_message(message)
        self._stack.setCurrentWidget(self._error_view)

    def _on_component_selected(self, track_id: int) -> None:
        """Seçim → detay paneli + talep-üzerine OCR (T033, SC-006)."""
        self._selected_track_id = track_id
        if self._worker is None:
            return
        rec = self._worker.last_frame()
        if rec is None:
            return
        comp = next((c for c in rec.components if c.track_id == track_id), None)
        if comp is None:
            return
        self._detail_panel.show_component(comp)
        if comp.part_number is None and not self._worker.request_part_info(track_id):
            # OCR yalnızca donmuş görüntüde çalışır — kullanıcıyı yönlendir
            self._detail_panel.show_freeze_hint()

    def _on_manual_marking(self, text: str) -> None:
        """OCR hatalı okuduğunda kullanıcının düzelttiği metinle yeniden eşleştir."""
        if self._worker is not None and self._selected_track_id is not None:
            self._worker.apply_manual_marking(self._selected_track_id, text)

    def _on_selection_cleared(self) -> None:
        """Boş alana tıklama: odaktan çık, panel sıfırlanır (tüm işaretler geri)."""
        self._selected_track_id = None
        self._detail_panel.clear_selection()

    def _on_part_info(self, result: PartIdentification) -> None:
        if result.track_id == self._selected_track_id:
            self._detail_panel.show_part_info(result)

    def _rotate_view(self) -> None:
        if self._worker is None:
            return
        degrees = self._worker.rotate()
        self._rotate_action.setText("Döndür ⟳" if degrees == 0 else f"Döndür ⟳ ({degrees}°)")
        # Koordinatlar değişti — mevcut seçim geçersiz
        self._camera_view.select_component(None)
        self._on_selection_cleared()

    # --- dondur / dışa aktar (US3) ---------------------------------------------

    def _toggle_freeze(self, frozen: bool) -> None:
        if self._worker is None:
            return
        if frozen:
            self._worker.freeze()
            self._freeze_action.setText("Devam et")
        else:
            self._worker.unfreeze()
            self._freeze_action.setText("Dondur")
        rec = self._worker.last_frame()
        if rec is not None:
            self._camera_view.update_frame(rec)
        # Seçili ve henüz okunmamış komponent varsa dondurulunca OCR otomatik başlar
        if frozen and self._selected_track_id is not None and rec is not None:
            comp = next((c for c in rec.components if c.track_id == self._selected_track_id), None)
            if comp is not None and comp.part_number is None:
                self._detail_panel.show_component(comp)
                self._worker.request_part_info(comp.track_id)

    def _export_snapshot(self) -> None:
        """İşaretli kareyi tek seferlik dışa aktar (FR-012) — geçmiş tutulmaz."""
        rec = self._worker.last_frame() if self._worker else None
        if rec is None:
            QMessageBox.information(self, "Dışa aktar", "Henüz dışa aktarılacak kare yok.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Anlık görüntüyü kaydet",
            "electrack-goruntu.png",
            "PNG (*.png);;JPEG (*.jpg *.jpeg)",
        )
        if not path:
            return
        export_snapshot(rec, self._display_names, path)
        log.info("Anlık görüntü dışa aktarıldı: %s", path)

    # --- yardımcılar --------------------------------------------------------------

    def _load_display_names(self) -> dict[str, str]:
        names: dict[str, str] = {}
        for cls in config.CLASS_NAMES:
            info = self._catalog.get_type(config.MODEL_CLASS_TO_TYPE[cls])
            if info is not None:
                names[config.MODEL_CLASS_TO_TYPE[cls]] = info.display_name
        return names
