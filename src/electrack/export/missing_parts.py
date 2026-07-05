"""Eksik parça listesi dışa aktarımı — katalog genişletme geri beslemesi.

Katalogda eşleşmeyen OCR okumaları, kullanıcı AÇIKÇA istediğinde tek bir metin
dosyasına eklenir. Uygulama içi geçmiş tutulmaz (FR-012 ruhu): dosya kullanıcının
kendi ev dizinindedir, her satır tek kayıttır ve yalnızca düğmeye basılınca yazılır.
Bu liste, `parts_curated.json`'a hangi parçaların ekleneceğinin öncelik sırasıdır.
"""

from __future__ import annotations

from pathlib import Path

from electrack import config
from electrack.core.logging import get_logger

log = get_logger("export.missing")


def append_missing_part(raw_text: str, path: Path | None = None) -> bool:
    """Okumayı listeye ekle; zaten varsa ekleme. Eklendiyse True döner."""
    if not raw_text or not raw_text.strip():
        return False
    path = Path(path) if path is not None else config.MISSING_PARTS_EXPORT_PATH
    line = raw_text.strip()
    if path.exists():
        existing = {ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()}
        if line in existing:
            return False
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    log.info("Eksik parça kaydedildi: %r → %s", line, path)
    return True
