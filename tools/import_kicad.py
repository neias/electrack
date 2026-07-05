"""KiCad sembol kütüphanesinden katalog seed'i üretir (derleme zamanı aracı).

Kullanım:
    python tools/import_kicad.py <kicad_sym_dosyalari...> [-o parts_kicad.json]

`.kicad_sym` dosyalarını (S-expression) parse eder; her sembolden parça adı,
açıklama (ki_description) ve pin listesini (numara, ad, elektriksel tip) çıkarıp
`src/electrack/catalog/seeds/parts_kicad.json` biçiminde yazar. Ardından
`python -m electrack.catalog.build_catalog` ile veritabanı yeniden üretilir.

Bu araç YALNIZCA derleme zamanında ağ/dosya kullanır; uygulama çalışma zamanı
çevrimdışı kalır (FR-016). Kaynak: KiCad kütüphaneleri (CC-BY-SA 4.0 +
kullanım istisnası) — https://gitlab.com/kicad/libraries/kicad-symbols
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

# Kütüphane dosya adı → katalog type_code
LIBRARY_TYPE_MAP = {
    "Transistor_BJT": "transistor",
    "Transistor_FET": "transistor",
    "Diode": "diode",
    "Diode_Bridge": "diode",
}
DEFAULT_TYPE = "ic"

# KiCad pin elektriksel tipi → Türkçe işlev etiketi
PIN_TYPE_TR = {
    "input": "Giriş",
    "output": "Çıkış",
    "bidirectional": "Çift yönlü",
    "power_in": "Besleme girişi",
    "power_out": "Besleme çıkışı",
    "passive": "Pasif",
    "open_collector": "Açık kolektör çıkış",
    "open_emitter": "Açık emiter çıkış",
    "tri_state": "Üç durumlu çıkış",
    "no_connect": "Bağlı değil",
    "free": "Serbest",
    "unspecified": "",
}

MAX_PINOUT_PINS = 48  # üzerinde pinout atlanır (panelde okunmaz olur; parça yine eklenir)


# --- Minimal S-expression parser -------------------------------------------


def parse_sexp(text: str):
    """S-expression → iç içe listeler; string'ler Python str."""
    tokens = _tokenize(text)
    pos = 0

    def parse():
        nonlocal pos
        token = tokens[pos]
        pos += 1
        if token == "(":
            items = []
            while tokens[pos] != ")":
                items.append(parse())
            pos += 1
            return items
        return token

    return parse()


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in "()":
            tokens.append(c)
            i += 1
        elif c == '"':
            j = i + 1
            buf = []
            while j < n and text[j] != '"':
                if text[j] == "\\" and j + 1 < n:
                    buf.append(text[j + 1])
                    j += 2
                else:
                    buf.append(text[j])
                    j += 1
            tokens.append("".join(buf))
            i = j + 1
        elif c.isspace():
            i += 1
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in '()"':
                j += 1
            tokens.append(text[i:j])
            i = j
    return tokens


# --- Sembol çıkarımı ----------------------------------------------------------


def extract_symbols(sexp) -> dict[str, dict]:
    """kicad_symbol_lib → {sembol adı: {description, extends, pins}}."""
    symbols: dict[str, dict] = {}
    for node in sexp[1:]:
        if not (isinstance(node, list) and node and node[0] == "symbol"):
            continue
        name = node[1]
        info = {"description": None, "extends": None, "pins": []}
        for child in node[2:]:
            if not isinstance(child, list) or not child:
                continue
            if child[0] == "extends":
                info["extends"] = child[1]
            elif child[0] == "property" and len(child) >= 3 and child[1] == "ki_description":
                info["description"] = child[2]
            elif child[0] == "symbol":  # alt birim (unit) — pinler burada
                info["pins"].extend(_extract_pins(child))
        symbols[name] = info
    return symbols


def _extract_pins(unit_node) -> list[tuple[str, str, str]]:
    pins = []
    for child in unit_node[2:]:
        if not (isinstance(child, list) and child and child[0] == "pin"):
            continue
        etype = child[1] if len(child) > 1 and isinstance(child[1], str) else "unspecified"
        name = number = None
        for sub in child:
            if isinstance(sub, list) and sub:
                if sub[0] == "name":
                    name = sub[1]
                elif sub[0] == "number":
                    number = sub[1]
        if number is not None:
            pins.append((number, name or "-", etype))
    return pins


def resolve_pins(name: str, symbols: dict[str, dict]) -> list[tuple[str, str, str]]:
    """Türetilmiş semboller (extends) için pinleri ebeveynden çöz."""
    seen = set()
    current = name
    while current is not None and current not in seen:
        seen.add(current)
        info = symbols.get(current)
        if info is None:
            return []
        if info["pins"]:
            return info["pins"]
        current = info["extends"]
    return []


# --- Katalog kaydına dönüştürme ------------------------------------------------


# KiCad adlarında küçük 'x' joker karakterdir (ör. 'MCP601-xOT' = sıcaklık
# sınıfı, '1.5KExxA' = gerilim kodu). Eşleştirme, jokerden ÖNCEKİ köke yapılır.
_WILDCARD = re.compile(r"(?<=[0-9A-Z\-])x{1,3}(?=[0-9A-Z\-./]|$)")


def clean_part_name(symbol_name: str) -> tuple[str, str | None]:
    """'LM317_TO-220' → ('LM317', 'TO-220'); 'MCP601-xOT' → ('MCP601', None)."""
    base, _, suffix = symbol_name.partition("_")
    m = _WILDCARD.search(base)
    if m:
        base = base[: m.start()].rstrip("-./")
    return base, (suffix or None)


def symbols_to_parts(symbols: dict[str, dict], type_code: str) -> list[dict]:
    parts: list[dict] = []
    for name, info in symbols.items():
        base, package = clean_part_name(name)
        if not re.match(r"^[A-Za-z0-9][A-Za-z0-9.+-]*$", base):
            continue  # grafik/güç sembolleri veya tuhaf adlar
        if len(base) < 3:
            continue  # joker sonrası kök çok kısa — aşırı eşleşme riski
        raw_pins = resolve_pins(name, symbols)
        pins = _dedupe_pins(raw_pins)
        pinout = []
        if pins and len(pins) <= MAX_PINOUT_PINS:
            pinout = [
                {
                    "package": package or "standart dizilim",
                    "pins": [
                        [num, pname, PIN_TYPE_TR.get(ptype, "")] for num, pname, ptype in pins
                    ],
                }
            ]
        parts.append(
            {
                "part_number": base,
                "match_pattern": "^" + re.escape(base),
                "type_code": type_code,
                "description": info["description"],
                "pinout": pinout,
                "source": "kicad",
            }
        )
    return parts


def _dedupe_pins(pins: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    seen: dict[str, tuple[str, str, str]] = {}
    for num, name, etype in pins:
        seen.setdefault(num, (num, name, etype))

    def sort_key(p):
        return (0, int(p[0])) if p[0].isdigit() else (1, p[0])

    return sorted(seen.values(), key=sort_key)


def dedupe_parts(parts: list[dict]) -> list[dict]:
    """Aynı part_number'dan pinout'u/atıklaması en zengin olanı tut."""
    best: dict[str, dict] = {}
    for p in parts:
        key = p["part_number"].upper()
        existing = best.get(key)
        if existing is None or _richness(p) > _richness(existing):
            best[key] = p
    return sorted(best.values(), key=lambda p: p["part_number"].upper())


def _richness(p: dict) -> tuple[int, int]:
    return (1 if p.get("pinout") else 0, 1 if p.get("description") else 0)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("files", nargs="+", type=Path, help=".kicad_sym dosyaları")
    ap.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("src/electrack/catalog/seeds/parts_kicad.json"),
    )
    args = ap.parse_args()

    all_parts: list[dict] = []
    for path in args.files:
        type_code = LIBRARY_TYPE_MAP.get(path.stem, DEFAULT_TYPE)
        sexp = parse_sexp(path.read_text(encoding="utf-8"))
        symbols = extract_symbols(sexp)
        parts = symbols_to_parts(symbols, type_code)
        print(f"{path.name}: {len(symbols)} sembol → {len(parts)} parça ({type_code})")
        all_parts.extend(parts)

    merged = dedupe_parts(all_parts)
    args.output.write_text(
        json.dumps(merged, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(f"\nToplam {len(merged)} benzersiz parça → {args.output}")
    print("Şimdi çalıştırın: python -m electrack.catalog.build_catalog")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
