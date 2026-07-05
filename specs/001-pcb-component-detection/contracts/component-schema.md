# Contract: DetectedComponent & Pipeline Sinyalleri

**Feature**: 001-pcb-component-detection

UI ile çekirdek hat arasındaki veri sözleşmesi. `core/component.py` veri sınıfı ve `pipeline/worker.py` Qt sinyalleri.

## DetectedComponent (veri sözleşmesi)

`data-model.md` §1'deki alanlarla birebir. UI yalnızca bu alanlara güvenir; çıkarım detaylarını bilmez.

```
@dataclass
class DetectedComponent:
    track_id: int
    bbox: tuple[int, int, int, int]      # x, y, w, h (piksel)
    type_id: str | None
    type_confidence: float
    part_number: str | None = None
    part_confidence: float | None = None
    raw_marking_text: str | None = None
    state: Literal['tracked', 'unknown', 'low_confidence'] = 'tracked'
```

**UI için garantiler**:
- `bbox` her zaman geçerli kare içi kutu → overlay güvenle çizer (FR-003).
- `type_id is None` → UI "Bilinmeyen komponent" etiketi gösterir (FR-006).
- `part_number is None and raw_marking_text is not None` → UI ham metni gösterir, "parça no. belirlenemedi" der (FR-009/FR-011).

## Pipeline sinyal sözleşmesi (Qt)

`pipeline/worker.py` UI thread'ine sinyallerle iletir (R7):

| Sinyal | Yük | Anlam |
|--------|-----|-------|
| `frame_ready(RecognitionFrame)` | işlenmiş kare + komponentler | UI overlay'i günceller |
| `quality_advisory(list[str])` | ipucu metinleri | Işık/mesafe/hareket uyarısı (FR-014) |
| `capacity_exceeded(bool)` | bayrak | ~50 üstü zarif bozulma bildirimi (FR-015) |
| `camera_error(str)` | mesaj | Kamera yok/izin reddi (FR-013) |

**Garantiler**:
- **G1**: Sinyaller yalnızca UI thread'inde işlenir (Qt kuyruklu bağlantı) — thread güvenliği.
- **G2**: `frame_ready` "en son kare kazanır" — birikmiş eski kareler atlanır (SC-002 gecikme <0.5 sn).
- **G3**: `camera_error` yayınlandığında UI canlı görüntü yerine yönlendirici mesaj gösterir (FR-013), çökme yok.

## Test kabulleri

- **T1**: Given kamera açılamıyor, When worker başlar, Then `camera_error` yayınlanır, uygulama çökmez (FR-013).
- **T2**: Given 60 komponentli sahne, When işlenir, Then `capacity_exceeded(True)` yayınlanır (FR-015).
- **T3**: Given düşük parlaklık karesi, When işlenir, Then `quality_advisory` ışık ipucu içerir (FR-014).
