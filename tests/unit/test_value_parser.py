"""Pasif komponent değer çözümleyici testleri (FR-011)."""

from electrack.ocr.value_parser import parse_value


class TestCapacitor:
    def test_electrolytic_value_and_voltage(self):
        """Gerçek vaka: elektrolitik üstünde '0Fm 330 6.3V' → 330 µF, 6.3 V."""
        assert parse_value("capacitor", "0Fm 330 6.3V") == "330 µF, 6.3 V (elektrolitik)"

    def test_electrolytic_integer_voltage(self):
        assert parse_value("capacitor", "0h 47 25V") == "47 µF, 25 V (elektrolitik)"
        assert parse_value("capacitor", "100 16V") == "100 µF, 16 V (elektrolitik)"

    def test_european_voltage_notation(self):
        """'6V3' gösterimi → 6.3 V."""
        assert parse_value("capacitor", "330 6V3") == "330 µF, 6.3 V (elektrolitik)"

    def test_three_digit_code(self):
        """Seramik kod: '104' → 100 nF."""
        assert parse_value("capacitor", "104") == "100 nF (kod 104)"
        assert parse_value("capacitor", "473") == "47 nF (kod 473)"

    def test_voltage_only(self):
        assert "25 V" in parse_value("capacitor", "qq 25V")

    def test_unparseable_returns_none(self):
        assert parse_value("capacitor", "ABCDEF") is None
        assert parse_value("capacitor", "") is None
        assert parse_value("capacitor", None) is None


class TestResistor:
    def test_smd_three_digit_code(self):
        assert parse_value("resistor", "472") == "4.7 kΩ (kod 472)"
        assert parse_value("resistor", "103") == "10 kΩ (kod 103)"
        assert parse_value("resistor", "100") == "10 Ω (kod 100)"

    def test_smd_four_digit_code(self):
        assert parse_value("resistor", "4702") == "47 kΩ (kod 4702)"

    def test_r_notation(self):
        assert parse_value("resistor", "4R7") == "4.7 Ω"
        assert parse_value("resistor", "R47") == "0.47 Ω"

    def test_zero_ohm_jumper(self):
        assert "köprü" in parse_value("resistor", "0")

    def test_multiple_numbers_ambiguous_returns_none(self):
        """Birden çok sayı-token → hangisi kod belli değil → None (uydurma yok)."""
        assert parse_value("resistor", "220 470") is None


class TestNonPassive:
    def test_ic_returns_none(self):
        """Değer çözümleme yalnızca pasiflerde — IC metni değere çevrilmez."""
        assert parse_value("ic", "330 6.3V") is None
        assert parse_value(None, "330 6.3V") is None
