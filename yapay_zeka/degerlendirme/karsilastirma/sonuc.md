# Klasik yöntem ile YOLOv8 karşılaştırması

Veri: `veri/val_ornek` · 20 görüntü · IoU ≥ 0.5 · YOLO güven eşiği 0.25

| Yöntem | Precision | Recall | F1 | Sınıftan bağımsız F1 | Görüntü doğruluğu | ms/görüntü |
|---|---|---|---|---|---|---|
| Klasik | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 7.9 |
| YOLOv8 | 0.818 | 0.391 | 0.529 | 0.529 | 0.800 | 16.6 |

| Sınıf | Klasik F1 | YOLOv8 F1 |
|---|---|---|
| D00 Boyuna çatlak | 0.000 | 0.778 |
| D10 Enine çatlak | 0.000 | 0.545 |
| D20 Timsah sırtı çatlak | 0.000 | 0.444 |
| D40 Çukur | 0.000 | 0.381 |
