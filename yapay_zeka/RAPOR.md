# Yol Hasarı Tespiti — Model Eğitimi ve Görüntü İşleme Raporu

**Ders:** YMS 301 Python Programlama · **Proje:** Yol hasar tespiti web uygulaması (3 kişilik grup)
**Bu raporun kapsamı:** Veri setinin bulunması ve hazırlanması, YOLOv8 modelinin eğitilmesi, sonuçların ölçülmesi, görüntü işleme ve web tarafına verilen arayüz.
**Tarih:** Aralık 2026

---

## 1. Amaç

Yol fotoğraflarındaki hasarları (çatlak ve çukur) otomatik bulan, her hasarın yerini kutu ile gösteren ve fotoğraf için 0–100 arası bir **hasar puanı** veren bir model geliştirmek. Web uygulaması kullanıcının yüklediği fotoğrafı bu modele gönderecek ve sonucu gösterecek.

Bu iş için **nesne tespiti** (object detection) yöntemi seçildi: model hem *ne* olduğunu (hasar türü) hem de *nerede* olduğunu (kutu koordinatları) söyler. Model olarak **YOLOv8** kullanıldı.

---

## 2. Veri Seti — Görüntüler Nereden Alındı?

### 2.1 Seçilen veri seti: RDD2022

| Özellik | Değer |
|---|---|
| Adı | **RDD2022** (Road Damage Dataset 2022) |
| Hazırlayan | Tokyo Üniversitesi, Sekimoto Lab — CRDDC'2022 yarışması |
| Kaynak | https://github.com/sekilab/RoadDamageDetector (indirme: FigShare) |
| Lisans | CC BY-SA 4.0 (atıf yapılarak kullanılabilir) |
| İçerik | 6 ülkeden ~47.000 yol fotoğrafı, araç içinden / telefonla çekilmiş |
| Etiket biçimi | Pascal VOC (her görüntü için bir XML dosyası, içinde kutular) |

**Neden bu set?** Yol hasarı alanında en büyük, en çok atıf alan ve uzmanlarca etiketlenmiş açık veri seti. Farklı ülkelerden olduğu için asfalt, ışık ve kamera çeşitliliği var.

**Değerlendirilen diğer seçenekler:**
- **HAM10000:** Araştırıldı, ancak bu bir *cilt lezyonu* (dermatoskopi) veri seti; yol görüntüsü içermiyor, projede kullanılamaz.
- **Roboflow:** Roboflow'daki yol hasarı setleri çoğunlukla küçük (birkaç yüz–birkaç bin görüntü) ve sınıf adları birbirinden farklı. Ana set olarak RDD2022 kullanıldı; Roboflow'dan ek veri eklemek için `roboflow_ekle.py` hazırlandı (isteğe bağlı, API anahtarı gerekiyor).

### 2.2 Kullanılan ülkeler ve sınıflar

6 ülkeden 4'ü alındı: **Çekya, Hindistan, ABD, Japonya.** Norveç (9.9 GB, çok büyük görüntüler) ve Çin (drone görüntüleri ağırlıklı) dizüstü bilgisayarın disk ve bellek sınırı nedeniyle alınmadı.

RDD2022'deki onlarca etiketten, tüm ülkelerde ortak olan **4 ana hasar sınıfı** kullanıldı:

| Kod | Türkçe adı | Açıklama | Ciddiyet ağırlığı |
|---|---|---|---|
| D00 | Boyuna çatlak | Yol yönüne paralel çatlak | 1 |
| D10 | Enine çatlak | Yol yönüne dik çatlak | 1 |
| D20 | Timsah sırtı çatlak | Ağ şeklinde, birbirine bağlı çatlaklar (yapısal bozulma) | 2 |
| D40 | Çukur | Asfaltta oyuk | 3 |

### 2.3 İndirme yöntemi (`veri_indir.py`)

- Ülke bazlı indirme linkleri (Amazon S3) kapanmış, "Access Denied" veriyordu.
- Tek çalışan kaynak FigShare'deki **13.2 GB'lık tek zip** dosyasıydı. Diskte yer azdı, bu yüzden tamamı indirilmedi.
- Sunucunun **HTTP Range** desteği kullanıldı: büyük zip'in yalnızca istenen ülkelere ait parçaları indirildi (toplam ~2.3 GB).
  - Python'un `zipfile` modülü, dosyaymış gibi davranan özel bir `UzakDosya(io.RawIOBase)` sınıfıyla uzak dosyayı okuyabildi.
  - İndirme linkinin süresi dolunca (HTTP 403) link otomatik yenilendi, hata alınca 5 kez yeniden denendi.
- Her ülkeden yalnızca `train/` klasörü (etiketli kısım) açıldı.

---

## 3. Veri Hazırlama (`veri_hazirla.py`)

### 3.1 Etiket dönüşümü: Pascal VOC → YOLO

YOLO her görüntü için bir `.txt` ister; her satır bir kutudur ve değerler görüntü boyutuna göre 0–1 arasına ölçeklenir:

```
sınıf_no  x_merkez  y_merkez  genişlik  yükseklik
```

XML'deki köşe koordinatlarından (xmin, ymin, xmax, ymax) dönüşüm, W×H görüntü boyutu için:

```
x_merkez = (xmin + xmax) / 2 / W        genişlik  = (xmax - xmin) / W
y_merkez = (ymin + ymax) / 2 / H        yükseklik = (ymax - ymin) / H
```

**Temizlik kuralları:**
- 4 sınıf dışındaki etiketler (ör. beyaz çizgi bozulması, rögar) atlandı.
- Görüntü dışına taşan kutular kenara kırpıldı.
- 2 pikselden küçük (hatalı) kutular silindi.

### 3.2 Hasarsız görüntüler (arka plan örnekleri)

Hiç hasar içermeyen görüntüler de sete eklendi (boş `.txt` dosyası ile). Böylece model "her yolda bir şey bulmaya" zorlanmaz ve **yanlış alarm** azalır. Sayıları, hasarlı görüntülerin %15'i ile sınırlandı.

### 3.3 Eğitim / doğrulama ayrımı

- Her ülke **kendi içinde** %85 eğitim, %15 doğrulama olarak bölündü. Böylece doğrulama setinde her ülke aynı oranda temsil edilir.
- Rastgele bölme sabit tohum (`seed = 42`) ile yapıldı, yani tekrar çalıştırıldığında aynı sonuç çıkar.
- Doğrulama görüntüleri eğitimde **hiç kullanılmadı**. Raporlanan tüm başarı değerleri bu görülmemiş görüntüler üzerindendir.

### 3.4 Hazırlanan setin istatistikleri (`veri/yolo/istatistik.json`)

**Toplam:**

| Bölüm | Görüntü | Hasarsız görüntü | D00 | D10 | D20 | D40 | Toplam kutu |
|---|---|---|---|---|---|---|---|
| Eğitim | 16.003 | 1.578 | 11.362 | 6.560 | 7.757 | 4.917 | 30.596 |
| Doğrulama | 2.825 | 250 | 1.980 | 1.181 | 1.457 | 845 | 5.463 |

**Ülke bazında (eğitim seti):**

| Ülke | Görüntü | D00 | D10 | D20 | D40 |
|---|---|---|---|---|---|
| Çekya | 1.047 | 836 | 344 | 134 | 166 |
| Hindistan | 3.150 | 1.314 | 58 | 1.724 | 2.694 |
| Japonya | 7.722 | 3.465 | 3.367 | 5.200 | 1.939 |
| ABD | 4.084 | 5.747 | 2.791 | 699 | 118 |

**Gözlem:** Sınıflar dengesiz. Çukur (D40) en az örneğe sahip sınıf ve büyük kısmı Hindistan'dan geliyor. ABD verisinde çukur neredeyse yok. Bu durum sonuçlarda çukurun en düşük başarıyı almasının ana nedeni (bkz. Bölüm 7).

---

## 4. Model ve Yöntem

### 4.1 YOLOv8s

- **YOLO (You Only Look Once):** Görüntüye tek seferde bakıp tüm nesneleri ve kutularını aynı anda tahmin eden, gerçek zamanlı çalışabilen bir tespit modeli.
- **v8'in "s" (small) sürümü:** 129 katman, **11.1 milyon parametre**, 28.6 GFLOPs.
  - "n" sürümü daha hızlı ama daha zayıf.
  - "m" sürümü 4 GB ekran kartı belleğine sığmıyor.
  - "s", bu donanım için doğru denge.
- Kütüphane: **Ultralytics 8.4** (PyTorch 2.14 + CUDA 12.6).

### 4.2 Transfer öğrenme

Model sıfırdan değil, **COCO** veri setinde (80 sınıf, 118 bin görüntü) önceden eğitilmiş ağırlıklarla başlatıldı (`yolov8s.pt`). Model kenar, doku ve şekil tanımayı zaten biliyor. Bizim eğitimimiz bu bilgiyi yol hasarlarına uyarladı. 355 ağırlık grubundan 349'u aktarıldı; aktarılmayan 6 grup, sınıf sayısı 80'den 4'e indiği için değişen son katman.

### 4.3 Eğitim ayarları (hiperparametreler)

| Ayar | Değer | Neden |
|---|---|---|
| Görüntü boyutu | 640×640 | YOLOv8 standardı |
| Batch | 8 | 16'da ekran kartı belleği yetmedi (bkz. 6.3) |
| Optimizer | 1. aşama MuSGD (lr 0.01), 2. aşama AdamW (lr 0.00125) | Ultralytics `optimizer=auto` ile otomatik seçti |
| Öğrenme oranı eğrisi | Kosinüs (`cos_lr`), son değer başlangıcın %1'i | Sonlara doğru küçük, ince adımlar |
| Isınma (warmup) | 3 epoch | Başta büyük adımlarla aktarılan bilgiyi bozmamak |
| AMP (yarı hassasiyet, FP16) | Açık | Bellek kullanımını ~yarıya indirir |
| Erken durdurma | 20 epoch iyileşme yoksa dur | Gereksiz eğitimi önler |
| Tohum (seed) | 42 | Tekrarlanabilirlik |

### 4.4 Veri artırma (augmentation)

Eğitim sırasında her görüntü rastgele değiştirilerek modele "yeni" örnekler gösterildi:

| Artırma | Değer | Açıklama |
|---|---|---|
| Mozaik | Açık (son 10 epoch kapalı) | 4 görüntüyü tek görüntüde birleştirir, küçük hasarları öğrenmeye yardım eder |
| Yatay çevirme | %50 | Yol sağ-sol simetrik |
| Dikey çevirme | Kapalı | Ters yol görüntüsü gerçekte olmaz |
| Renk (HSV) | ton ±0.015, doygunluk ±0.7, parlaklık ±0.4 | Farklı ışık ve hava koşulları |
| Kaydırma / ölçek | ±%10 / ±%50 | Hasarın farklı konum ve uzaklıkta görünmesi |

Son 10 epoch'ta mozaik kapatıldı (`close_mosaic=10`). Böylece model son aşamada gerçek görüntülere benzeyen örneklerle ince ayar yaptı.

---

## 5. Eğitim Ortamı

| | |
|---|---|
| Bilgisayar | Dizüstü, Windows 11 |
| Ekran kartı | NVIDIA RTX 3050 Laptop, **4 GB** bellek |
| RAM | 15.7 GB |
| Yazılım | Python 3.11 (ayrı sanal ortam `.venv`), PyTorch 2.14 + CUDA 12.6, Ultralytics 8.4.231, OpenCV, Pillow |
| Hız | Normal koşulda ~4.9 adım/sn, **~7.5 dakika / epoch** (2.001 adım) |

---

## 6. Eğitim Süreci — Adım Adım

### 6.1 Deneme eğitimi
Önce verinin %5'i ile 1 epoch'luk deneme yapıldı (`python egit.py --deneme`). Amaç verinin, etiketlerin ve ekran kartının sorunsuz çalıştığını görmekti.

### 6.2 Aşama 1 — İlk eğitim (15 epoch)
COCO ağırlıklarından başlayan 50 epoch'luk eğitim planlandı. 15. epoch'ta laptop uyku moduna geçtiği için durdu (bkz. 6.3).

| Epoch | Precision | Recall | mAP50 | mAP50-95 |
|---|---|---|---|---|
| 1 | 0.393 | 0.304 | 0.269 | 0.116 |
| 5 | 0.337 | 0.357 | 0.292 | 0.126 |
| 10 | 0.472 | 0.463 | 0.426 | 0.195 |
| 15 | 0.524 | 0.488 | **0.491** | 0.238 |

### 6.3 Karşılaşılan sorunlar ve çözümleri

Eğitimin büyük kısmı bu donanım sorunlarıyla uğraşarak geçti. Hepsinin çözümü koda eklendi, yani eğitim artık kendi kendini kurtarabiliyor.

| # | Belirti | Sebep | Çözüm |
|---|---|---|---|
| 1 | `CUDA error: resource already mapped` | Windows'ta veri yükleyicinin `pin_memory` özelliği bu ekran kartında çakışıyor | `egit.py` → `pin_memory_kapat()` bu özelliği kapatıyor |
| 2 | `Unable to allocate 1.17 MiB` | Windows'ta her veri yükleyici süreç PyTorch'u baştan yüklüyor (~1.3 GB), sanal bellek doldu | Yükleyici süreç sayısı 4'ten 2'ye indirildi |
| 3 | `CUDA out of memory` (2. epoch başında) | Batch 16 ekran kartının 4 GB'ını aştı | Batch 8 (~1.9 GB kullanım) |
| 4 | Eğitim dondu, sonra çöktü, `last.pt` 0 bayt | Ekran kapanınca laptop "Modern Standby" uyku moduna girdi; Windows süreci dondurdu, kayıt yarım kaldı | `uyanik_tut.py`: eğitim boyunca ekran/uyku süresi "asla", bitince eski değer (10 dk) geri yükleniyor. Her 3 epoch'ta yedek; bozuk kayıtta en yeni sağlam yedekten devam |
| 5 | `No space left on device` | Windows sayfa dosyası 13 GB'a büyüyüp diski doldurdu; her yedek 111 MB | Ham veri silindi; eski yedekleri otomatik silen geri çağrı (`eski_yedekleri_sil`) |
| 6 | `error code 1455` (26. epoch) | Sanal bellek yine doldu (açık uygulamalar + eğitim) | Diğer uygulamalar kapatılıp kalan epoch'lar kaldığı yerden tamamlandı |

`python egit.py --yeniden-dene 5` komutu eğitimi ayrı bir süreçte çalıştırır. Eğitim çökerse en son sağlam kayıttan (checkpoint) otomatik devam eder, en fazla 5 kez.

### 6.4 Aşama 2 — Devam eğitimi (35 epoch)
Birinci aşamanın en iyi ağırlığından (`best.pt`, mAP50 0.491) **35 epoch'luk yeni bir eğitim** başlatıldı. Eğitim 26. epoch'ta 1455 hatasıyla kesildi, kalan 9 epoch kaydedilen noktadan devam ettirilerek tamamlandı.

| Epoch | Precision | Recall | mAP50 | mAP50-95 |
|---|---|---|---|---|
| 1 | 0.517 | 0.478 | 0.473 | 0.223 |
| 5 | 0.535 | 0.462 | 0.469 | 0.223 |
| 10 | 0.565 | 0.497 | 0.510 | 0.244 |
| 16 | 0.569 | 0.526 | 0.543 | 0.267 |
| 20 | 0.609 | 0.531 | 0.563 | 0.281 |
| 26 | 0.588 | 0.550 | 0.577 | 0.288 |
| 30 | 0.610 | 0.553 | 0.584 | 0.291 |
| **33 (en iyi)** | **0.609** | **0.556** | **0.587** | **0.292** |
| 35 | 0.609 | 0.554 | 0.586 | 0.291 |

- **Başlangıçtaki küçük düşüş:** ilk 3 epoch'ta mAP50 0.473'ten 0.450'ye indi. Yeni eğitimde ısınma aşamasının öğrenme oranını yeniden yükseltmesinden kaynaklanıyor, beklenen bir durum.
- **Toplam:** 15 + 35 = **50 epoch.**

![Eğitim grafikleri](calismalar/yolov8s_rdd2/results.png)

*Şekil 1 — Aşama 2 eğitim eğrileri. Üst satır: eğitim kayıpları ve precision/recall. Alt satır: doğrulama kayıpları ve mAP.*

**Grafiğin yorumu:**
- Eğitim kayıpları (box, cls, dfl) sürekli düştü. Model öğrenmeye devam etti.
- 25. epoch civarında `cls_loss`'ta görülen keskin düşüş, mozaiğin kapatıldığı noktaya denk geliyor.
- mAP50 ve mAP50-95 son 5 epoch'ta düzleşti (0.584–0.587). Model bu ayarlarla alabileceğinin büyük kısmını almış; daha fazla epoch büyük kazanç getirmez.
- Doğrulama `box_loss` ve `dfl_loss` 22. epoch'tan sonra hafif yükseldi, ama mAP düşmedi. Bu, hafif bir **aşırı öğrenme (overfitting)** başlangıcı işareti. Daha uzun eğitimin faydalı olmayacağını destekliyor.

---

## 7. Sonuçlar

Son model: **`modeller/yolov8s_rdd2_best.pt`** (22 MB). Ölçüm: 2.825 doğrulama görüntüsü, 5.463 gerçek hasar kutusu (`python degerlendir.py` → `degerlendirme/metrikler.json`).

### 7.1 Metriklerin anlamı

| Metrik | Anlamı |
|---|---|
| **Precision** (kesinlik) | Modelin "hasar" dediği kutuların ne kadarı gerçekten hasar? (Yanlış alarm az mı?) |
| **Recall** (duyarlılık) | Gerçek hasarların ne kadarını buldu? (Kaçırma az mı?) |
| **mAP50** | Tahmin kutusu gerçek kutuyla en az %50 örtüşürse "doğru" sayılır. Tüm güven eşiklerinde precision–recall dengesinin ortalaması; tespit modellerinde ana başarı ölçüsü. |
| **mAP50-95** | Aynı ölçü, örtüşme eşiği %50'den %95'e kadar giderek zorlaştırılarak. Kutunun ne kadar *tam* oturduğunu ölçer. |

### 7.2 Genel ve sınıf bazında sonuçlar

| Sınıf | Precision | Recall | mAP50 | mAP50-95 |
|---|---|---|---|---|
| D00 Boyuna çatlak | 0.600 | 0.618 | 0.625 | 0.352 |
| D10 Enine çatlak | 0.587 | 0.535 | 0.560 | 0.260 |
| D20 Timsah sırtı çatlak | 0.650 | 0.618 | **0.660** | 0.348 |
| D40 Çukur | 0.598 | 0.446 | 0.498 | 0.205 |
| **Genel** | **0.609** | **0.554** | **0.586** | **0.291** |

**Gelişim (mAP50):** 0.269 (ilk epoch) → 0.491 (15. epoch) → 0.577 (41. epoch) → **0.586** (50. epoch).

**Hız:** Doğrulama sırasında görüntü başına ~11 ms (0.8 ms ön işleme + 10.0 ms model + 0.6 ms son işleme) → saniyede ~90 görüntü. Web uygulaması için fazlasıyla yeterli.

### 7.3 Yorum

- **En iyi sınıf, timsah sırtı çatlak (0.660):** Geniş alana yayılan, belirgin dokusu olan bir hasar; model kolay ayırt ediyor.
- **En zayıf sınıf, çukur (0.498):** Precision iyi (0.598) ama recall düşük (0.446). Yani model bir şeye "çukur" dediğinde çoğunlukla haklı, ama çukurların yarısından fazlasını kaçırıyor.
  - **Neden 1:** çukur en az örneğe sahip sınıf (4.917 kutu).
  - **Neden 2:** örneklerin %55'i tek ülkeden (Hindistan) geliyor.
  - **Neden 3:** çukurlar gölge, su birikintisi ve yama ile karışabiliyor.
- **Enine çatlak (0.560):** Hindistan verisinde neredeyse hiç yok (58 kutu). Ayrıca ince ve kısa olduğu için uzaktan zor görünüyor.
- **Karşılaştırma:** RDD2022 üzerinde YOLOv8s ile elde edilen sonuçlar genelde 0.55–0.65 mAP50 aralığında. Bu modelin sonucu (0.586) o aralıkta.

### 7.4 Karışıklık matrisi

![Normalize karışıklık matrisi](degerlendirme/val/confusion_matrix_normalized.png)

*Şekil 2 — Normalize karışıklık matrisi. Sütunlar gerçek sınıf, satırlar tahmin.*

- **Sınıf karışıklığı az:** model bir hasarı eşlediğinde türünü büyük oranda doğru söylüyor (köşegen 0.89–0.92). Sınıflar arası karışma %1–5 düzeyinde. En çok karışan çift boyuna çatlak ile timsah sırtı çatlak (0.04–0.05). Bu beklenen bir durum, çünkü timsah sırtı çatlak da çatlaklardan oluşuyor.
- **Asıl hata kaynağı arka plan:** "background" sütunu, modelin hasar olmayan yerde gördüğü yanlış alarmların sınıflara dağılımını gösteriyor. Yanlış alarmların en çok "boyuna çatlak" olarak verildiği görülüyor (0.33). Yol çizgileri, derzler ve gölgeler ince çatlağa benziyor.

### 7.5 Örnek tahminler

![Gerçek etiket ve model tahmini](degerlendirme/karsilastirma.jpg)

*Şekil 3 — Solda uzmanın verdiği gerçek etiketler, sağda modelin tahminleri (güven değeriyle).*

| Satır | Ülke | Sonuç |
|---|---|---|
| 1 | Çekya | Boyuna çatlak doğru bulundu (%65 güven) |
| 2 | Çekya | İki silik boyuna çatlak **kaçırıldı** (düşük kontrast) |
| 3 | Çekya | Boyuna çatlak bulundu (%33). Yol çizgisi kenarında bir **yanlış alarm** (enine çatlak %40) |
| 4 | Hindistan | Çukur (%82) ve timsah sırtı çatlak (%58) doğru bulundu. Timsah sırtı bölgesindeki iki boyuna çatlak ayrıca işaretlenmedi |

Diğer örnekler `degerlendirme/ornekler/` klasöründe. PR, F1, P ve R eğrileri `degerlendirme/val/` klasöründe.

---

## 8. Görüntü İşleme (`goruntu_isleme.py`)

Model öncesi ve sonrası görüntü işleme adımları OpenCV ile yazıldı:

| İşlem | Fonksiyon | Açıklama |
|---|---|---|
| Kontrast iyileştirme | `kontrast_iyilestir` | **CLAHE** (Contrast Limited Adaptive Histogram Equalization). Görüntü LAB renk uzayına çevrilir, yalnızca parlaklık (L) kanalına uygulanır, renkler bozulmaz. Gölgede kalan çatlakları belirginleştirir. |
| Gürültü azaltma | `gurultu_azalt` | **Bilateral filtre**: gürültüyü yumuşatırken kenarları (çatlak sınırlarını) korur. |
| Otomatik ön işleme | `on_isle(mod="otomatik")` | Ortalama parlaklık 90'ın altındaysa (karanlık/gölgeli fotoğraf) CLAHE uygulanır, değilse görüntüye dokunulmaz. |
| Kutu çizimi | `kutulari_ciz` | Her sınıf ayrı renkte. Etiketler **Türkçe karakterlerle** yazılır (OpenCV Türkçe desteklemediği için Pillow kullanıldı). |
| Türkçe dosya yolu | `goruntu_oku` / `goruntu_yaz` | `cv2.imread` Türkçe karakterli yollarda çalışmıyor; `np.fromfile` + `cv2.imdecode` ile çözüldü. |
| Video | `video_kareleri` | Videodan her N. kareyi alan bir üreteç (generator). |

### 8.1 Hasar puanı

Her fotoğraf için 0–100 arası tek bir sayı üretilir:

```
puan = Σ  ağırlık(sınıf) × güven × √(kutu alanı / görüntü alanı) × 100      (en fazla 100)
```

- **Ağırlık:** hasarın ciddiyeti (çatlak 1, timsah sırtı 2, çukur 3).
- **Güven:** modelin emin olduğu kadar katkı.
- **√(alan oranı):** büyük hasar daha çok puan. Karekök alındığı için küçük hasarlar da görünür bir katkı yapar.

| Puan | Seviye |
|---|---|
| 0 | Hasarsız |
| 0 – 20 | Hafif |
| 20 – 50 | Orta |
| 50 ve üzeri | Ağır |

**Örnek:** 600×600 bir fotoğrafta %81 güvenle bulunan 61×32 piksellik bir çukur → 3 × 0.81 × √(1952/360000) × 100 ≈ **17.9 → hafif.**

---

## 9. Web Uygulamasına Entegrasyon (`tespit.py`)

Web ekibi yalnızca `HasarTespitci` sınıfını kullanır:

```python
from tespit import HasarTespitci

tespitci = HasarTespitci()                 # modeller/ içindeki en yeni model, güven eşiği 0.25
sonuc = tespitci.tespit_et("yol.jpg")      # dosya yolu veya numpy (OpenCV) görüntüsü
cizili = tespitci.ciz(img, sonuc)          # kutular çizilmiş görüntü
```

Dönen sonuç doğrudan JSON'a çevrilebilir:

```json
{
  "kaynak": "yol.jpg", "genislik": 600, "yukseklik": 600, "model": "yolov8s_rdd2_best.pt",
  "tespitler": [
    {"sinif": "D40", "ad": "Çukur", "guven": 0.81, "kutu": [213.0, 409.0, 274.0, 441.0]}
  ],
  "hasar": {"puan": 17.9, "seviye": "hafif",
            "sinif_sayilari": {"D00": 0, "D10": 0, "D20": 0, "D40": 1}}
}
```

Komut satırından da kullanılabilir: `python tespit.py --kaynak foto.jpg` (klasör veya video da verilebilir). Çizilmiş görüntüler ve `sonuclar.json` dosyası `sonuclar/` klasörüne yazılır.

---

## 10. Sınırlılıklar ve İyileştirme Önerileri

**Sınırlılıklar:**
- **Recall 0.55:** model hasarların yaklaşık yarısını kaçırıyor, özellikle silik ve uzaktaki çatlakları ve çukurları.
- **Ülke çeşitliliği:** Türkiye yollarından görüntü yok. Asfalt dokusu ve yol çizgileri farklı olduğu için Türkiye fotoğraflarında başarı daha düşük olabilir.
- **Donanım:** 4 GB ekran kartı nedeniyle daha büyük model (YOLOv8m) ve daha büyük batch denenemedi.

**İyileştirme önerileri:**
1. **Çukur verisi eklemek:** Roboflow'daki çukur setleri `roboflow_ekle.py` ile sınıf adları eşlenerek eklenebilir.
2. **Türkiye'den görüntü:** Birkaç yüz yerel fotoğraf Roboflow'da etiketlenip eklenebilir.
3. **Daha güçlü donanım:** Google Colab'da (ücretsiz GPU) YOLOv8m ve 1024 piksel görüntü boyutu ile ince çatlaklarda başarı artabilir.
4. **Güven eşiği ayarı:** Web tarafında eşik 0.25'ten düşürülürse daha az hasar kaçar, ama daha çok yanlış alarm verilir. Uygulamanın amacına göre seçilmeli.

---

## 11. Dosyalar ve Tekrar Üretme

| Dosya | Görevi |
|---|---|
| `ayarlar.py` | Tüm sabitler: klasörler, sınıflar, renkler, ağırlıklar, eğitim varsayılanları |
| `veri_indir.py` | 13 GB'lık zip'ten HTTP Range ile sadece seçilen ülkeleri indirir |
| `veri_hazirla.py` | VOC XML → YOLO txt, ülke bazında %85/%15 ayrım, `istatistik.json` |
| `egit.py` | YOLOv8 eğitimi; çökerse kaldığı yerden devam (`--yeniden-dene`) |
| `uyanik_tut.py` | Eğitim süresince laptopun uyumasını engeller, sonra ayarları geri yükler |
| `goruntu_isleme.py` | CLAHE, bilateral filtre, Türkçe kutu çizimi, hasar puanı, video |
| `tespit.py` | `HasarTespitci` sınıfı (web arayüzü) + komut satırı |
| `degerlendir.py` | Metrikler, örnek tahminler, karşılaştırma görüntüsü |
| `roboflow_ekle.py` | (İsteğe bağlı) Roboflow'dan ek veri ekleme |
| `modeller/yolov8s_rdd2_best.pt` | **Eğitilmiş son model** |

```powershell
python veri_indir.py              # ~2.3 GB indirir
python veri_hazirla.py            # YOLO formatı + data.yaml
python egit.py --yeniden-dene 5   # eğitim (~7.5 dk/epoch)
python degerlendir.py             # metrikler + örnek görüntüler
python tespit.py --kaynak foto.jpg
```

**Kodlama düzeni (derste işlenen konular):**
- `ayarlar.py`'de toplanan sabitler,
- sınıflar ve `@property` (ör. güven eşiğinin 0–1 arasında olduğunu denetleyen setter),
- özel istisna sınıfları (`VeriSetiYokHatasi`, `EtiketHatasi`, `IndirmeHatasi`),
- `argparse` ile komut satırı, `logging` ile kayıt, `pathlib` ile dosya yolları,
- üreteçler (`video_kareleri`), context manager (`with Uyanik():`),
- Windows'ta çok süreçli çalışma için `if __name__ == "__main__":` koruması.

---

## 12. Kaynaklar

1. Arya, D., Maeda, H., Ghosh, S. K., Toshniwal, D., & Sekimoto, Y. (2024). *RDD2022: A multi-national image dataset for automatic road damage detection.* Geoscience Data Journal.
2. RoadDamageDetector deposu — https://github.com/sekilab/RoadDamageDetector
3. Jocher, G., Chaurasia, A., & Qiu, J. *Ultralytics YOLOv8.* https://github.com/ultralytics/ultralytics
4. Zuiderveld, K. (1994). *Contrast Limited Adaptive Histogram Equalization.* Graphics Gems IV.
5. Tomasi, C., & Manduchi, R. (1998). *Bilateral filtering for gray and color images.* ICCV.
