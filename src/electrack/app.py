"""Uygulama giriş noktası (T022) — QApplication bootstrap."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from electrack.core.logging import setup_logging


def main() -> int:
    setup_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("electrack")
    app.setApplicationDisplayName("Electrack — Komponent Tanıma")

    from electrack.ui.main_window import MainWindow

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
