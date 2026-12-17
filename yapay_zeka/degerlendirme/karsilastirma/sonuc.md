# Klasik yöntem ile YOLOv8 karşılaştırması

Veri: `veri/val_ornek` · 75 görüntü · IoU ≥ 0.5 · YOLO güven eşiği 0.3, boyut oto, TTA açık

| Yöntem | Precision | Recall | F1 | Sınıftan bağımsız F1 | Görüntü doğruluğu | ms/görüntü |
|---|---|---|---|---|---|---|
| Klasik | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 6.9 |
| YOLOv8 | 0.671 | 0.610 | 0.639 | 0.639 | 0.920 | 31.4 |

| Sınıf | Klasik F1 | YOLOv8 F1 |
|---|---|---|
| D00 Boyuna çatlak | 0.000 | 0.649 |
| D10 Enine çatlak | 0.000 | 0.659 |
| D20 Timsah sırtı çatlak | 0.000 | 0.679 |
| D40 Çukur | 0.000 | 0.513 |
