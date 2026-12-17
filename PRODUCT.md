# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Belediye yol bakım operatörü. Paneli mesai boyunca açık tutar: yeni gelen yol
fotoğraflarını yükler, hasarları haritada izler ve onarım öncelik listesine göre ekip
yönlendirir. Sahadaki ekip aynı paneli telefondan kullanır (fotoğraf yükleme, haritada
konuma bakma); mobil, masaüstüyle eşit önemdedir.

## Product Purpose

Yol fotoğraflarındaki hasarları (boyuna/enine çatlak, timsah sırtı çatlak, çukur)
eğitilmiş bir YOLOv8 modeliyle otomatik tespit eder, şiddetini 0-100 arası puanlar,
konumuyla kaydeder ve onarım önceliğini sıralar. Başarı: operatör hangi noktaya önce
ekip göndereceğini tek bakışta görür ve listeyi CSV/PDF olarak paylaşabilir.

## Positioning

Fotoğraftan doğrudan onarım sırasına: tespit, puanlama, aynı noktanın tekrar
raporlarını birleştirme (25 m) ve süre önerisi (24 saat / 1 hafta / 1 ay / planlı
bakım) tek akışta.

## Operating Context

- Görüntüler telefon veya araç kamerasından gelir; çoğunda EXIF GPS bulunur, yoksa
  operatör haritadan konum seçer.
- Model RDD2022 (Çekya, Hindistan, Japonya, ABD) ile eğitildi; Türkiye yollarında
  ince ayar henüz yapılmadı. Sonuçlar karar desteğidir, kesin hüküm değildir.
- Öncelik raporu yazdırılıp (PDF, A4 yatay) veya CSV olarak (Excel, Türkçe) paylaşılır.

## Capabilities and Constraints

- Sayfalar: hasar haritası, görüntü yükleme, rapor detayı, onarım öncelik raporu.
- Sade HTML/CSS/JS (ES modülleri), derleme adımı yok; harita Leaflet + OpenStreetMap.
  Python backend (FastAPI, `web/API_SOZLESMESI.md`) panelle aynı kökten sunar.
- Arayüz dili Türkçe. Hasar kodları RDD2022: D00, D10, D20, D40. Şiddet: düşük, orta,
  yüksek, kritik. Öncelik: acil, yüksek, orta, düşük.
- Yalnızca YOLOv8 tespiti gösterilir; klasik görüntü işleme yöntemi panelde yoktur.
- Kimlik doğrulama, kullanıcı rolleri ve ekip atama henüz yok (karar verilmedi).

## Brand Commitments

- Ad: "Yol Hasar Tespit Sistemi". Logo yok; resmi kurum logosu kullanılmaz.
- Görsel referans (kullanıcı tarafından verildi): Paces Tailwind admin şablonu
  (`D:/Paces Admin Theme`). Dosyaları ticari olduğu için kopyalanmaz; yalnızca düzen ve
  görünüm referansı olarak kullanılır.

## Evidence on Hand

- Gerçek yol fotoğrafları: RDD2022 örnekleri, `D:/Yol Hasar/Deneme Görselleri`
  (bazılarına Ankara GPS'i eklenmiş).
- Model metrikleri: `yapay_zeka/degerlendirme/metrikler.json`, karşılaştırma ve ayar
  deneyi sonuçları `yapay_zeka/OKU_BENI.md`.
- Gerçek kullanıcı, belediye veya saha verisi yok; uydurulmaz.

## Product Principles

1. Öncelik önce gelir: en acil hasar her ekranda ilk görünen şeydir.
2. Model çıktısı karar desteğidir: güven skoru ve görüntü her zaman yan yana görünür,
   operatör kendisi doğrulayabilir.
3. Sahada da çalışır: telefonda tek elle yükleme ve harita okuma mümkün olmalı.
4. Paylaşılabilir çıktı: liste yazdırıldığında da okunaklı ve eksiksizdir.
