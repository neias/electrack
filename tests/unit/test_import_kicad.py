"""KiCad importer birim testleri (tools/import_kicad.py)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from import_kicad import (  # noqa: E402
    clean_part_name,
    dedupe_parts,
    extract_symbols,
    parse_sexp,
    resolve_pins,
    symbols_to_parts,
)

SAMPLE = """
(kicad_symbol_lib (version 20211014)
  (symbol "NE555P" (in_bom yes)
    (property "ki_description" "Single precision timer, DIP-8" (at 0 0 0))
    (symbol "NE555P_0_1"
      (pin power_in line (at -10 0 0) (length 2) (name "GND") (number "1"))
      (pin input line (at -10 -2 0) (length 2) (name "TR") (number "2"))
      (pin output line (at 10 0 0) (length 2) (name "Q") (number "3"))
    )
  )
  (symbol "SE555P" (extends "NE555P")
    (property "ki_description" "Single precision timer, mil-spec" (at 0 0 0))
  )
  (symbol "MCP601-xOT" (in_bom yes)
    (property "ki_description" "Single op-amp, SOT-23" (at 0 0 0))
    (symbol "MCP601-xOT_1_1"
      (pin output line (at 0 0 0) (length 2) (name "~") (number "1"))
    )
  )
)
"""


def test_parse_and_extract_symbols():
    symbols = extract_symbols(parse_sexp(SAMPLE))
    assert set(symbols) == {"NE555P", "SE555P", "MCP601-xOT"}
    assert symbols["NE555P"]["description"] == "Single precision timer, DIP-8"
    assert len(symbols["NE555P"]["pins"]) == 3


def test_derived_symbol_inherits_parent_pins():
    """extends zinciri: SE555P pinleri NE555P'den gelir."""
    symbols = extract_symbols(parse_sexp(SAMPLE))
    pins = resolve_pins("SE555P", symbols)
    assert len(pins) == 3
    assert pins[0] == ("1", "GND", "power_in")


def test_wildcard_suffix_stripped():
    """KiCad joker 'x' içeren ad kökten eşleşir: MCP601-xOT → MCP601."""
    assert clean_part_name("MCP601-xOT") == ("MCP601", None)
    assert clean_part_name("1.5KExxA") == ("1.5KE", None)
    assert clean_part_name("LM317_TO-220") == ("LM317", "TO-220")
    assert clean_part_name("74LS00") == ("74LS00", None)


def test_symbols_to_parts_pin_types_turkish():
    symbols = extract_symbols(parse_sexp(SAMPLE))
    parts = symbols_to_parts(symbols, "ic")
    ne555 = next(p for p in parts if p["part_number"] == "NE555P")
    pins = ne555["pinout"][0]["pins"]
    assert ["1", "GND", "Besleme girişi"] in pins
    assert ["3", "Q", "Çıkış"] in pins


def test_dedupe_prefers_richer_entry():
    parts = [
        {"part_number": "ABC123", "pinout": [], "description": None},
        {"part_number": "abc123", "pinout": [{"package": "x", "pins": []}], "description": "d"},
    ]
    merged = dedupe_parts(parts)
    assert len(merged) == 1
    assert merged[0]["description"] == "d"
