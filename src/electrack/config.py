"""Uygulama yapılandırması — eşikler, yollar, sınıf eşlemesi (T005, T017a).

Model↔uygulama arayüz sözleşmesi (contracts/detector.md):
Tespit modeli https://github.com/neias/electrack-model projesinde eğitilir ve
`components.onnx` olarak teslim edilir. Sınıf id sırası modelin
`datasets/yolo/data.yaml` dosyasındaki `names` eşlemesiyle BİREBİR aynıdır ve
asla yeniden sıralanmaz (yeni sınıf yalnızca sona eklenir).
"""

from __future__ import annotations

from pathlib import Path

_PKG_DIR = Path(__file__).parent

# --- Model dosyaları (T017b: electrack-model'den teslim edilen artefaktlar) ---
MODEL_PATH = _PKG_DIR / "detection" / "models" / "components.onnx"
MODEL_CLASSES_PATH = _PKG_DIR / "detection" / "models" / "classes.json"
# Kare letterbox boyutu — Detector gerçek değeri ONNX modelinden okur; bu
# yalnızca dinamik-şekilli modeller için yedek değerdir. Mevcut teslimat 1280
# (640'ta uzak/masaüstü kamerada komponentler çok küçülüyordu — tespit zayıftı).
MODEL_INPUT_SIZE = 1280

# --- Sınıf listesi: electrack-model data.yaml `names` sırasıyla birebir ---
CLASS_NAMES: list[str] = [
    "ic",  # 0
    "capacitor",  # 1
    "connector",  # 2
    "led",  # 3
    "resistor",  # 4
    "transistor",  # 5
]

# Model sınıf adı → katalog component_type.code eşlemesi (T017a).
# Model genel türler üretir (alt-tür kameradan ayırt edilemez — model projesi
# kararı); katalog kodları bu genel türlerle hizalandı. İleride model alt-tür
# sınıfları eklerse yalnızca bu tablo genişler.
MODEL_CLASS_TO_TYPE: dict[str, str] = {name: name for name in CLASS_NAMES}

# --- Eşikler (model projesi çalışma noktasıyla hizalı: det 0.25 / class 0.50) ---
# Kutu var/yok eşiği: altındaki adaylar hiç gösterilmez (FR-007, hayali kutu yok).
DET_CONF_THRESHOLD = 0.25
# Tür kesinlik eşiği: det eşiğini geçen ama bunu geçemeyen tespit "bilinmeyen"
# (type_id=None) olarak işaretlenir (FR-006, iki-eşik mantığı).
TYPE_CONF_THRESHOLD = 0.50
# Eşik civarı bant: tracked ↔ low_confidence durum geçişi (data-model.md §1).
LOW_CONF_BAND = 0.10
# Sınıf-içi NMS IoU eşiği (aynı nesneye tek kutu).
NMS_IOU_THRESHOLD = 0.45

# --- Gerçek zamanlılık (SC-002) ---
TARGET_FPS = 15
FRAME_CAPACITY = 50  # ~50 komponent üstü zarif bozulma (FR-015)
# GPU hızlandırma (CUDA/DirectML/CoreML): 1280 girişle CPU ~11 FPS'te kalıyor;
# CoreML (M-serisi) ~28 FPS ölçüldü. Sağlayıcı yoksa CPU'ya düşer (zarif bozulma).
ONNX_PREFER_ACCELERATION = True

# --- Katalog ---
CATALOG_DB_PATH = _PKG_DIR / "catalog" / "data" / "catalog.db"
# Katalogda eşleşmeyen okumaların (kullanıcı isterse) biriktiği liste —
# katalog genişletmenin öncelik sırası. Yalnızca açık kullanıcı eylemiyle yazılır.
MISSING_PARTS_EXPORT_PATH = Path.home() / "electrack-eksik-parcalar.txt"

# --- Hayali kutu bastırma (FR-006, SC-004) ---
# Kare alanının bu oranından büyük VE güveni düşük kutular arka plan/masa
# yanılsamasıdır (hiçbir MVP komponenti makul kullanımda kareyi bu kadar
# kaplamaz); bastırılır. Yüksek güvenli büyük kutu (çok yakın tutulan IC) kalır.
MAX_BOX_FRAME_FRACTION = 0.15
LARGE_BOX_MIN_CONF = 0.60

# --- Otomatik kart yakınlaştırma (dijital ROI) ---
# Telefon/uzak kamera kurulumunda kart karenin küçük bir kısmını kaplar; optik
# zoom bulanıklaştırdığında dijital kırpma keskin kalır. Tespit kümesi karenin
# bu oranından azını kaplıyorsa, kart bölgesi kenar payıyla kırpılıp tespit o
# bölgede tekrarlanır (küçük komponentlerde güven belirgin artar).
ENABLE_AUTO_ZOOM = True
ZOOM_MIN_BOARD_FRACTION = 0.35
ZOOM_MARGIN = 0.10

# --- Takip (research.md R4) ---
TRACKER_IOU_THRESHOLD = 0.3  # kareler arası eşleştirme
TRACKER_MAX_MISSES = 5  # N ardışık karede eşleşmeyen track düşer

# --- Kare kalitesi sezgileri (research.md R8, FR-014) ---
QUALITY_BRIGHTNESS_LOW = 50.0  # 0-255 ortalama parlaklık
QUALITY_BRIGHTNESS_HIGH = 215.0
QUALITY_CONTRAST_LOW = 18.0  # gri seviye std sapması
QUALITY_MOTION_HIGH = 25.0  # kareler arası ortalama mutlak fark
