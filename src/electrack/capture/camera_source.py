"""Kamera kaynağı (T016) — OpenCV VideoCapture sarmalayıcı, research.md R2/R7.

Kendi yakalama iş parçacığında en güncel kareyi tutar ("en son kare kazanır");
tüketen taraf `latest_frame()` ile her zaman en taze kareyi alır.
"""

from __future__ import annotations

import threading

import cv2
import numpy as np

from electrack.core.logging import get_logger

log = get_logger("capture")

_PROBE_MAX_DEVICES = 5


class CameraError(RuntimeError):
    """Kamera açılamadı / erişilemedi (FR-013)."""


def list_cameras(max_devices: int = _PROBE_MAX_DEVICES) -> list[int]:
    """Kullanılabilir kamera indekslerini sondala."""
    available = []
    for idx in range(max_devices):
        cap = cv2.VideoCapture(idx)
        if cap.isOpened():
            available.append(idx)
        cap.release()
    return available


class CameraSource:
    """Tek kamera akışı; arka plan iş parçacığı en güncel kareyi günceller."""

    def __init__(self, device_index: int = 0):
        self.device_index = device_index
        self._cap: cv2.VideoCapture | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._latest: np.ndarray | None = None
        self._running = False

    def open(self) -> None:
        cap = cv2.VideoCapture(self.device_index)
        if not cap.isOpened():
            cap.release()
            raise CameraError(
                f"Kamera {self.device_index} açılamadı. Kameranın bağlı olduğundan ve "
                "uygulamaya kamera izni verildiğinden emin olun."
            )
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self._cap = cap
        self._running = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()
        log.info("Kamera %d açıldı", self.device_index)

    def _capture_loop(self) -> None:
        while self._running and self._cap is not None:
            ok, frame = self._cap.read()
            if not ok:
                # Kamera koptu — tüketen taraf latest_frame() None görünce anlar
                with self._lock:
                    self._latest = None
                self._running = False
                log.warning("Kamera %d akışı kesildi", self.device_index)
                break
            with self._lock:
                self._latest = frame

    def latest_frame(self) -> np.ndarray | None:
        """En güncel kare (kopya) veya akış yoksa None."""
        with self._lock:
            return None if self._latest is None else self._latest.copy()

    @property
    def is_running(self) -> bool:
        return self._running

    def close(self) -> None:
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        if self._cap is not None:
            self._cap.release()
            self._cap = None
