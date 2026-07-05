"""Katalog sorgu katmanı (T011) — contracts/catalog.md.

Salt-okunur SQLite; ağ erişimi yok (FR-016). Eşleştirme sırası (G3):
(1) part_number/match_pattern tam eşleşme → (2) regex/prefix eşleşme → None.
"""

from __future__ import annotations

import json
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
class PinoutVariant:
    package: str
    pins: tuple[tuple[str, str, str], ...]  # (pin, ad, işlev)


@dataclass(frozen=True)
class PartMatch:
    part_number: str
    type_code: str
    description: str | None
    pinout: tuple[PinoutVariant, ...] = ()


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
        """OCR ham metnini parça numarasına eşler (G3); eşleşme yoksa None.

        OCR çıktısı genelde birden çok token içerir ("97103 GL124 QK1-6959…");
        kalıplar hem tam metnin hem her token'ın BAŞINDA denenir — parça adı
        metnin ortasında olsa da bulunur.
        """
        if not raw_text or not raw_text.strip():
            return None
        text = raw_text.strip().upper()
        tokens = [text, *text.split()]

        # (1) Tam eşleşme: herhangi bir token part_number ile birebir
        placeholders = ",".join("?" * len(tokens))
        row = self._conn.execute(
            "SELECT part_number, type_code, description, pinout FROM part_mapping"
            f" WHERE UPPER(part_number) IN ({placeholders})",
            tokens,
        ).fetchone()
        if row:
            return _row_to_match(row)

        # (2) Regex/prefix kalıpları — tam metin + token başlarında
        found = _match_candidates(self._compiled_patterns(), tokens)
        if found:
            return found

        # (3) OCR-karışma kanonik eşleştirme (research.md R6 bulanık eşleşme):
        # IC yazılarında OCR sık S↔5, O/D/Q↔0, I↔1, B↔8, Z↔2, G↔6 karıştırır
        # (ör. 'TDA7056AT' → 'T0A7056AT'). Hem sorgu hem kalıp aynı kanonik
        # biçime indirgenir. Yalnızca harf içeren token'lar denenir — saf sayı
        # blokları (tarih/lot kodları: '33368') kanonlaşan kalıplara yanlış
        # eşleşmesin.
        canon_tokens = [_canon_text(t) for t in tokens if any(ch.isalpha() for ch in t)]
        found = _match_candidates(self._compiled_canonical_patterns(), canon_tokens)
        if found:
            return found

        # (4) Token → part_number öneki: katalogda paket ekli adlar olabilir
        # (ör. okunan 'PAM8302A', katalogda 'PAM8302AAD'). En kısa (en genel)
        # aday seçilir; kısa token'larda aşırı eşleşmeyi önlemek için ≥6 karakter.
        for token in sorted(set(tokens[1:]), key=len, reverse=True):
            if len(token) < 6:
                continue
            row = self._conn.execute(
                "SELECT part_number, type_code, description, pinout FROM part_mapping"
                " WHERE UPPER(part_number) LIKE ? || '%'"
                " ORDER BY LENGTH(part_number) LIMIT 1",
                (token,),
            ).fetchone()
            if row:
                return _row_to_match(row)
        return None

    def _compiled_patterns(self) -> list[tuple[re.Pattern[str], PartMatch]]:
        if self._patterns is None:
            self._patterns = [
                (re.compile(pat, re.IGNORECASE), match) for pat, match in self._pattern_rows()
            ]
        return self._patterns

    def _compiled_canonical_patterns(self) -> list[tuple[re.Pattern[str], PartMatch]]:
        if self._canonical_patterns is None:
            self._canonical_patterns = [
                (re.compile(_canon_pattern(pat), re.IGNORECASE), match)
                for pat, match in self._pattern_rows()
            ]
        return self._canonical_patterns

    def _pattern_rows(self) -> list[tuple[str, PartMatch]]:
        rows = self._conn.execute(
            "SELECT match_pattern, part_number, type_code, description, pinout FROM part_mapping"
        ).fetchall()
        return [(row[0], _row_to_match(row[1:])) for row in rows]


def _row_to_match(row: tuple) -> PartMatch:
    """(part_number, type_code, description, pinout_json) → PartMatch."""
    part_number, type_code, description, pinout_json = row
    pinout: tuple[PinoutVariant, ...] = ()
    if pinout_json:
        pinout = tuple(
            PinoutVariant(
                package=v["package"],
                pins=tuple(tuple(p) for p in v["pins"]),
            )
            for v in json.loads(pinout_json)
        )
    return PartMatch(part_number, type_code, description, pinout)


def _match_candidates(
    patterns: list[tuple[re.Pattern[str], PartMatch]], candidates: list[str]
) -> PartMatch | None:
    """Kalıpları sırayla dene (DB sırası = öncelik); her aday token'ın başında ara."""
    for pattern, match in patterns:
        for cand in candidates:
            if pattern.search(cand):
                return match
    return None


# OCR karışma haritası: yalnızca BÜYÜK harf→rakam yönünde. Kalıplarda upper()
# uygulanmaz — '\b' gibi kaçış dizileri bozulmasın (\b → \B olurdu); kalıplar
# zaten büyük harfle yazılır ve IGNORECASE ile derlenir.
_CONFUSION_MAP = str.maketrans(
    {"S": "5", "O": "0", "Q": "0", "D": "0", "I": "1", "B": "8", "Z": "2", "G": "6"}
)


def _canon_text(text: str) -> str:
    return text.upper().translate(_CONFUSION_MAP)


def _canon_pattern(pattern: str) -> str:
    """Kalıptaki DÜZ harfleri karışma haritasıyla çevir.

    Karakter sınıfları `[...]` (aralık bozulur: [A-Z] → [A-2]) ve `\\` kaçış
    dizileri (\\S → \\5 grup referansı olurdu) olduğu gibi bırakılır.
    """
    out: list[str] = []
    in_class = False
    escaped = False
    for ch in pattern:
        if escaped:
            out.append(ch)
            escaped = False
            continue
        if ch == "\\":
            out.append(ch)
            escaped = True
            continue
        if ch == "[":
            in_class = True
        elif ch == "]":
            in_class = False
        out.append(ch if in_class else ch.translate(_CONFUSION_MAP))
    return "".join(out)
