"""Pasif komponent değer çözümleyici (FR-011) — kondansatör/direnç işaretlemeleri.

Pasiflerde katalogda aranacak "parça numarası" yoktur; gövdedeki yazı DEĞERdir:
- Elektrolitik kondansatör: "330 6.3V" → 330 µF, 6.3 V (µF yazılmaz, gerilim V'li)
- Seramik/film kondansatör: 3 haneli kod "104" → 10 × 10⁴ pF = 100 nF
- SMD direnç: "472" → 47 × 10² Ω = 4.7 kΩ; "4R7" → 4.7 Ω; "0" → sıfır ohm köprü

Kural: emin olunamayan durumda None döner — yanlış değer göstermek yerine ham
metin gösterilir (FR-011 "okuyamadığında açıkça belirt").
"""

from __future__ import annotations

import re

# "6.3V", "25V", "6V3" (Avrupa gösterimi) — gerilim
_VOLTAGE = re.compile(r"\b(\d{1,3}(?:[.,]\d)?)\s*V\b", re.IGNORECASE)
_VOLTAGE_EU = re.compile(r"\b(\d{1,3})V(\d)\b", re.IGNORECASE)
# Kapasite adayı: 0.47 / 4.7 / 47 / 330 / 1000 / 10000 gibi
_NUMBER = re.compile(r"\b(\d{1,5}(?:[.,]\d{1,2})?)\b")
_CODE3 = re.compile(r"\b(\d{2})([1-6])\b")  # 3 haneli çarpan kodu (son hane 1-6)
_RES_R = re.compile(r"\b(\d{0,3})R(\d{1,3})\b", re.IGNORECASE)  # 4R7, R47
_RES_CODE = re.compile(r"\b(\d{2,3})([0-9])\b")


def parse_value(type_code: str | None, raw_text: str | None) -> str | None:
    """Tür + OCR metni → insan-okur değer metni veya None."""
    if not raw_text:
        return None
    if type_code == "capacitor":
        return _parse_capacitor(raw_text)
    if type_code == "resistor":
        return _parse_resistor(raw_text)
    return None


# --- Kondansatör -------------------------------------------------------------


def _parse_capacitor(text: str) -> str | None:
    voltage = _find_voltage(text)
    if voltage is not None:
        # Gerilim varsa (elektrolitik): gerilime ait olmayan ilk sayı µF değeridir
        remaining = _VOLTAGE_EU.sub(" ", _VOLTAGE.sub(" ", text))
        candidates = [float(m.group(1).replace(",", ".")) for m in _NUMBER.finditer(remaining)]
        # Makul elektrolitik aralığı: 0.1–100000 µF; OCR gürültüsünü ele
        candidates = [c for c in candidates if 0.1 <= c <= 100_000]
        if candidates:
            uf = candidates[0]
            return f"{_fmt(uf)} µF, {voltage} V (elektrolitik)"
        return f"{voltage} V (kapasite okunamadı)"

    # Gerilim yok: 3 haneli çarpan kodu (seramik/film) — son hane 1-6 ise güvenli
    m = _CODE3.search(text)
    if m:
        pf = int(m.group(1)) * (10 ** int(m.group(2)))
        return f"{_fmt_pf(pf)} (kod {m.group(1)}{m.group(2)})"
    return None


def _find_voltage(text: str) -> str | None:
    m = _VOLTAGE.search(text)
    if m:
        return m.group(1).replace(",", ".")
    m = _VOLTAGE_EU.search(text)
    if m:
        return f"{m.group(1)}.{m.group(2)}"
    return None


def _fmt_pf(pf: float) -> str:
    if pf >= 1_000_000:
        return f"{_fmt(pf / 1_000_000)} µF"
    if pf >= 1_000:
        return f"{_fmt(pf / 1_000)} nF"
    return f"{_fmt(pf)} pF"


# --- Direnç ---------------------------------------------------------------------


def _parse_resistor(text: str) -> str | None:
    # "4R7" → 4.7 Ω, "R47" → 0.47 Ω (R ondalık ayraç)
    m = _RES_R.search(text)
    if m:
        whole = m.group(1) or "0"
        ohms = float(f"{whole}.{m.group(2)}")
        return f"{_fmt(ohms)} Ω"

    tokens = text.split()
    # Sıfır-ohm köprü
    if any(t in ("0", "00", "000") for t in tokens):
        return "0 Ω (köprü/jumper)"

    # 3-4 haneli çarpan kodu: yalnızca TEK sayı-token varsa güvenli
    numeric = [t for t in tokens if t.isdigit() and 3 <= len(t) <= 4]
    if len(numeric) == 1:
        code = numeric[0]
        ohms = int(code[:-1]) * (10 ** int(code[-1]))
        return f"{_fmt_ohm(ohms)} (kod {code})"
    return None


def _fmt_ohm(ohms: float) -> str:
    if ohms >= 1_000_000:
        return f"{_fmt(ohms / 1_000_000)} MΩ"
    if ohms >= 1_000:
        return f"{_fmt(ohms / 1_000)} kΩ"
    return f"{_fmt(ohms)} Ω"


def _fmt(x: float) -> str:
    return f"{x:g}"
