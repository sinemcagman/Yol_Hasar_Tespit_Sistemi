# Design

Web paneli (`web/`) için kalıcı görsel kararlar. Ürün bilgisi `PRODUCT.md`'de.

## Dünya

Yönetim paneli dili: koyu lacivert yan menü, beyaz üst çubuk, açık gri çalışma alanı,
ince kenarlı beyaz kartlar. Kullanıcının verdiği referans Paces (Coderthemes) admin
şablonudur; şablonun dosyaları kullanılmaz, görünüm bu repoda yeniden yazılmıştır.
Mod: **Operate**. Tanıdık kalıplar bilinçli tercihtir; marka kimliği renk ve ayrıntıda yaşar.

## Belirteçler (`web/static/css/stil.css` → `:root`)

| Rol | Değer |
|---|---|
| Zemin / yüzey / yüzey-2 | `#f3f4f7` / `#ffffff` / `#f8f9fb` |
| Çizgi / güçlü çizgi | `#e6e8ee` / `#d5d9e2` |
| Yan menü / seçili öğe | `#1c2130` / `#252b3c` |
| Yazı / ikincil / soluk | `#2f3545` / `#5f6779` / `#6c7385` (beyazda ≥4.5:1) |
| Ana renk (eylem, seçim) | `#3166e0`, üzerinde `#2552bd`, açık ton `#e9effc` |

Ana renk yalnızca birincil eylem, seçili durum ve bağlantılarda kullanılır; süs için değil.

**Anlamsal ölçek** (şiddet ve öncelik aynı rampayı paylaşır; rozet metni açık zeminde ≥4.5:1):

| Şiddet / öncelik | Dolgu (işaretçi, çubuk) | Rozet metni / zemini |
|---|---|---|
| Düşük | `#18a98b` | `#0f735f` / `#e3f5f0` |
| Orta | `#f2a93b` | `#865900` / `#fdf3e1` |
| Yüksek | `#f0743e` | `#ad420e` / `#fdeee6` |
| Kritik / Acil | `#e4405f` | `#c92c48` / `#fce9ec` |

**Hasar türleri** (kategorik, rampadan ayrı tonlar; görüntüdeki kutular ve tür etiketleri):
D00 `#3166e0` · D10 `#0e9fae` · D20 `#8957e5` · D40 `#d6336c`.

## Tipografi

Tek aile: **Nunito** (Google Fonts, OFL), 400/600/700/800. Gövde 14 px (mobilde 15 px).
Sayfa başlığı 20 px/800, kart başlığı 16 px/800. Tablo başlıkları 11.5 px, büyük harf,
`.05em` aralık. Rakamlar her yerde `tabular-nums`.

## Bileşen dili

- **Kart:** 1 px çizgi, 8 px köşe, hafif iki katmanlı gölge. Kart başlığı 56 px, alt çizgili.
- **KPI:** daire içinde tonlu ikon + değer + etiket. Yalnızca karar veren sayılar (acil bölge,
  tespit, görüntü, konumsuz).
- **Düğme:** 38 px (mobilde 42), 6 px köşe; ana (dolu mavi), varsayılan (çerçeveli),
  tehlike (kırmızı çerçeve), hayalet (ikon düğmeleri).
- **Rozet:** 22 px, 4 px köşe, açık tonlu zemin + koyu metin.
- **İkonlar:** Tabler Icons (MIT), `web/static/img/ikonlar.svg` sprite'ı, 2 px çizgi,
  `ikon(ad)` yardımcısıyla. Unicode/emoji ikon kullanılmaz.
- **Boş durumlar** ne yapılacağını öğretir ve tek bir eyleme yönlendirir; yüklemede iskelet.
- **Harita:** OpenStreetMap altlığı doygunluğu düşürülmüş (`saturate(.45)`); renk yalnızca
  şiddete göre boyanan işaretçilerde. İşaretçi boyutu puanla büyür; kritikler üstte çizilir.

## Logo

`web/static/img/logo.svg`: mavi kare içinde tespit çerçevesi (köşe ayraçları) ve dallanan
bir çatlak. Favicon aynı dosya. 16 px'te okunur.

## Duyarlılık ve yazdırma

- ≤1024 px: yan menü kayan çekmeceye döner (perde + Esc ile kapanır).
- ≤760 px: harita üstte, liste altta; KPI'lar 2 sütun; eylem düğmeleri tam genişlik.
- Yazdırma: A4 yatay, kabuk gizlenir, öncelik tablosu tek sayfaya sığacak şekilde sıkışır.
