# Contract: Detector (Tespit Motoru)

**Module**: `src/electrack/detection/detector.py` | **Feature**: 001-pcb-component-detection

Canlı kareyi alıp komponent tespitleri döndüren, UI'dan bağımsız saf çıkarım sözleşmesi. ONNX Runtime ile cihaz-üstü çalışır (R3). Yüklenen `components.onnx` modeli **ayrı bir model projesinde** üretilip teslim edilir; bu sözleşme aynı zamanda electrack ile o proje arasındaki **arayüz sözleşmesidir** (girdi kare formatı, çıktı bbox/type_id/type_confidence, sınıf kodları).

## Arayüz

```
class Detector:
    def __init__(self, model_path: str, conf_threshold: float): ...
    def detect(self, frame: ndarray) -> list[Detection]: ...
```

### `detect(frame)` sözleşmesi

**Girdi**:
- `frame`: OpenCV BGR `ndarray` (H×W×3). Boş/None → `ValueError`.

**Çıktı**: `Detection` listesi. Her `Detection`:

| Alan | Tip | Garanti |
|------|-----|---------|
| `bbox` | (x, y, w, h) int | Kare sınırları içinde; w,h > 0 |
| `type_id` | str \| null | Katalog `component_type.code` değeri veya null (bilinmeyen) |
| `type_confidence` | float | 0..1 aralığında |

**Davranış garantileri**:
- **G1**: Yalnızca `type_confidence ≥ conf_threshold` olan tespitler döner (FR-007). Eşik altı bastırılır.
- **G2**: Komponent gibi görünen ama sınıflandırılamayan nesne → `type_id = null` (FR-006). Detektör asla düşük güvenli tür uydurmaz.
- **G3**: Deterministik: aynı `frame` + aynı model + eşik → aynı çıktı (test edilebilirlik).
- **G4**: Boş sahne / komponent yok → boş liste (asla hayali kutu — FR-006, SC-004).
- **G5**: `detect` yan etkisizdir (kare değiştirmez, disk/ağ erişmez — FR-016).

## Test kabulleri (Given/When/Then)

- **T1**: Given bilinen komponentli fixture görüntü, When `detect`, Then her görünür komponent için beklenen `type_id` ve eşik-üstü güven döner.
- **T2**: Given boş yüzey fixture'ı, When `detect`, Then boş liste döner (SC-004).
- **T3**: Given None/boş dizi, When `detect`, Then `ValueError`.
- **T4**: Given belirsiz nesne fixture'ı, When `detect`, Then `type_id = null` (bilinmeyen).
