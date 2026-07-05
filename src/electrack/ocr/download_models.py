"""EasyOCR model dosyalarını bir kez indirir (kurulum adımı).

Çalışma zamanı tamamen çevrimdışıdır (FR-016): PartReader modelleri
`download_enabled=False` ile yükler. Bu script yalnızca kurulumda —
quickstart'taki "kurulum bağımlılıkları hariç internet gerekmez" istisnası
kapsamında — bir kez çalıştırılır:

    python -m electrack.ocr.download_models

Modeller ~/.EasyOCR altına iner; paketlemede (packaging/electrack.spec)
bundle'a gömülür.
"""

from __future__ import annotations

from electrack.core.logging import get_logger

log = get_logger("ocr.download")


def main() -> int:
    try:
        import easyocr
    except ImportError:
        log.error("EasyOCR kurulu değil: pip install -e .")
        return 1
    log.info("EasyOCR modelleri indiriliyor (tek seferlik, ~100 MB)…")
    easyocr.Reader(["en"], gpu=False, verbose=True, download_enabled=True)
    log.info("Tamamlandı — çalışma zamanı artık tamamen çevrimdışı.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
