# PyInstaller spec (T038) — research.md R10
#
# Model (.onnx), sınıf meta verisi ve katalog (catalog.db) pakete gömülür;
# üretilen çalıştırılabilir tamamen çevrimdışı çalışır (FR-016, FR-017).
#
# Kullanım (depo kökünden):
#   pip install pyinstaller
#   pyinstaller packaging/electrack.spec
#
# OCR notu: EasyOCR çekirdek bağımlılıktır; modelleri paketlemeden önce bir kez
# indirin: python -m electrack.ocr.download_models (~/.EasyOCR altına iner ve
# aşağıda bundle'a gömülür — son kullanıcı hiçbir şey indirmez, FR-016).

from pathlib import Path

ROOT = Path(SPECPATH).parent  # depo kökü
SRC = ROOT / "src"

datas = [
    (str(SRC / "electrack/detection/models/components.onnx"), "electrack/detection/models"),
    (str(SRC / "electrack/detection/models/classes.json"), "electrack/detection/models"),
    (str(SRC / "electrack/catalog/data/catalog.db"), "electrack/catalog/data"),
]

EASYOCR_MODELS = Path.home() / ".EasyOCR" / "model"
if EASYOCR_MODELS.exists():
    datas.append((str(EASYOCR_MODELS), ".EasyOCR/model"))
else:
    print("UYARI: ~/.EasyOCR/model yok — OCR modelleri pakete gömülemeyecek. "
          "Önce: python -m electrack.ocr.download_models")

a = Analysis(
    [str(SRC / "electrack" / "app.py")],
    pathex=[str(SRC)],
    binaries=[],
    datas=datas,
    hiddenimports=["PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets"],
    excludes=["tkinter", "matplotlib", "IPython"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name="electrack",
    console=False,
    upx=False,
)

app = BUNDLE(  # macOS .app paketi; diğer platformlarda yok sayılır
    exe,
    name="Electrack.app",
    bundle_identifier="com.electrack.app",
    info_plist={
        "NSCameraUsageDescription": "Elektronik kart üzerindeki komponentleri tanımak için kamera görüntüsü kullanılır. Görüntüler cihazdan dışarı gönderilmez.",
    },
)
