"""Katalog sorgu katmanı (T011) — contracts/catalog.md.

Salt-okunur SQLite; ağ erişimi yok (FR-016). Eşleştirme sırası (G3):
(1) part_number/match_pattern tam eşleşme → (2) regex/prefix eşleşme → None.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ComponentTypeInfo:
    code: str
    display_name: str
    typical_function: str
    visual_hints: str | None


@dataclass(frozen=True)
class PartMatch:
    part_number: str
    type_code: str
    description: str | None


class Catalog:
    """Gömülü katalog üzerinde salt-okunur sorgular (G1, G4)."""

    def __init__(self, db_path: str | Path):
        db_path = Path(db_path)
        if not db_path.exists():
            raise FileNotFoundError(f"Katalog veritabanı bulunamadı: {db_path}")
        # Salt-okunur URI ile aç — çalışma zamanında değişmezlik (G1)
        self._conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, check_same_thread=False)
        self._patterns: list[tuple[re.Pattern[str], PartMatch]] | None = None
        self._canonical_patterns: list[tuple[re.Pattern[str], PartMatch]] | None = None

    def close(self) -> None:
        self._conn.close()

    def get_type(self, type_code: str) -> ComponentTypeInfo | None:
        """Tür bilgisi; bilinmeyen kod → None (G2, G5)."""
        row = self._conn.execute(
            "SELECT code, display_name, typical_function, visual_hints"
            " FROM component_type WHERE code = ?",
            (type_code,),
        ).fetchone()
        return ComponentTypeInfo(*row) if row else None

    def match_part(self, raw_text: str) -> PartMatch | None:
        """OCR ham metnini parça numarasına eşler (G3); eşleşme yoksa None."""
        if not raw_text or not raw_text.strip():
            return None
        text = raw_text.strip().upper()

        # (1) Tam eşleşme: part_number birebir
        row = self._conn.execute(
            "SELECT part_number, type_code, description FROM part_mapping"
            " WHERE UPPER(part_number) = ?",
            (text,),
        ).fetchone()
        if row:
            return PartMatch(*row)

        # (2) Regex/prefix kalıpları — metnin herhangi bir satırında/parçasında ara
        for pattern, match in self._compiled_patterns():
            if pattern.search(text):
                return match

        # (3) OCR-karışma kanonik eşleştirme (research.md R6 bulanık eşleşme):
        # IC yazılarında OCR sık S↔5, O↔0, I↔1, B↔8, Z↔2, G↔6 karıştırır
        # (ör. 'LM358N' → 'LM3S8N'). Hem sorgu hem kalıp aynı kanonik biçime
        # indirgenir; tutarlı olduğu için eşleşme korunur.
        canon_text = _canonicalize(text)
        for pattern, match in self._compiled_canonical_patterns():
            if pattern.search(canon_text):
                return match
        return None

    def _compiled_patterns(self) -> list[tuple[re.Pattern[str], PartMatch]]:
        if self._patterns is None:
            self._patterns = [
                (re.compile(pat, re.IGNORECASE | re.MULTILINE), match)
                for pat, match in self._pattern_rows()
            ]
        return self._patterns

    def _compiled_canonical_patterns(self) -> list[tuple[re.Pattern[str], PartMatch]]:
        if self._canonical_patterns is None:
            self._canonical_patterns = [
                (re.compile(_canonicalize(pat), re.IGNORECASE | re.MULTILINE), match)
                for pat, match in self._pattern_rows()
            ]
        return self._canonical_patterns

    def _pattern_rows(self) -> list[tuple[str, PartMatch]]:
        rows = self._conn.execute(
            "SELECT match_pattern, part_number, type_code, description FROM part_mapping"
        ).fetchall()
        return [(pat, PartMatch(pn, tc, desc)) for pat, pn, tc, desc in rows]


# OCR karışma haritası: yalnızca harf→rakam yönünde, regex sözdizimine dokunmaz
_CONFUSION_MAP = str.maketrans(
    {"S": "5", "O": "0", "Q": "0", "I": "1", "B": "8", "Z": "2", "G": "6"}
)


def _canonicalize(text: str) -> str:
    return text.upper().translate(_CONFUSION_MAP)
