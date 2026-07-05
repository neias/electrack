# Contract: PartReader (Parça-No OCR)

**Module**: `src/electrack/ocr/part_reader.py` | **Feature**: 001-pcb-component-detection

Bir komponentin kırpılmış görüntü bölgesinden üstündeki işaretleme metnini okuyan, tamamen çevrimdışı, **talep-üzerine** çalışan sözleşme (R5, FR-009/FR-011).

## Arayüz

```
class PartReader:
    def __init__(self, ...): ...
    def read_marking(self, component_crop: ndarray) -> MarkingResult: ...
```

### `read_marking(component_crop)` sözleşmesi

**Girdi**: Tek komponentin BGR kırpılmış `ndarray`'i (genelde dondurulmuş/net kareden).

**Çıktı**: `MarkingResult`:

| Alan | Tip | Garanti |
|------|-----|---------|
| `raw_text` | str \| null | Okunan ham metin; okunamazsa null |
| `confidence` | float | 0..1 |

**Davranış garantileri**:
- **G1**: Yalnızca cihaz-üstü çalışır; ağ erişimi yok (FR-016). Modeller yerel paketlenir.
- **G2**: Metin okunamazsa `raw_text = null` döner; asla uydurma metin üretmez (FR-011 — "okuyamadığında açıkça belirt").
- **G3**: Yan etkisiz; girdi kırpımını değiştirmez.
- **G4**: Gerçek zamanlı canlı döngüde **çağrılmaz**; yalnızca seçim/dondurma tetikler (SC-002 korunur).

**Not**: Katalog eşleştirmesi burada değil, `catalog.py`'de yapılır. Bu sözleşme yalnızca ham metni üretir.

## Test kabulleri

- **T1**: Given net "LM358" işaretli IC kırpımı, When `read_marking`, Then `raw_text` bu metni içerir.
- **T2**: Given okunamaz/boş kırpım, When `read_marking`, Then `raw_text = null` (FR-011).
- **T3**: Ağ arayüzü mock'lanıp engellendiğinde bile `read_marking` başarılı çalışır (G1 — offline).
