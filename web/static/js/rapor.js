// Tek raporun ayrıntısı: işaretli görüntü, tespit tablosu, konum ve silme.
import {
  $, SIDDETLER, altlikEkle, api, baglantiyiKontrolEt, hataGoster, html, koordinat,
  leafletVarMi, onayIste, sayi, siddetRozeti, tarih, turEtiketi,
} from "./ortak.js";
import { tespitGorunumu } from "./tespit_gorunumu.js";

const YONTEM_ADI = { yolo: "YOLOv8 (derin öğrenme)", klasik: "Klasik görüntü işleme" };

function ozetKarti(r) {
  const turler = Object.entries(r.tur_sayilari);
  return html`
    <div class="kart">
      <div class="kart-baslik"><h2>Özet</h2>${siddetRozeti(r.en_yuksek_siddet)}</div>
      <div class="kart-ic">
        <dl class="bilgi-listesi">
          <dt>En yüksek puan</dt><dd><b>${r.en_yuksek_puan != null ? sayi(r.en_yuksek_puan) : "—"}</b> / 100</dd>
          <dt>Tespit sayısı</dt><dd>${r.tespit_sayisi}</dd>
          <dt>Tarih</dt><dd>${tarih(r.olusturma_tarihi)}</dd>
          <dt>Yöntem</dt><dd>${YONTEM_ADI[r.yontem] || r.yontem || "—"}</dd>
          <dt>Görüntü</dt><dd class="kod">${r.genislik}×${r.yukseklik}</dd>
        </dl>
        ${turler.length
          ? html`<div style="display:flex;flex-direction:column;gap:6px;margin-top:14px;padding-top:14px;border-top:1px solid var(--cizgi)">
              ${turler.map(([kod, n]) => html`<div style="display:flex;justify-content:space-between">${turEtiketi(kod)}<b>${n}</b></div>`)}
            </div>`
          : ""}
      </div>
    </div>`;
}

function konumKarti(r) {
  return html`
    <div class="kart">
      <div class="kart-baslik"><h2>Konum</h2>
        ${r.konum ? html`<a class="dugme kucuk" href="index.html?sec=${r.id}">Haritada aç</a>` : ""}
      </div>
      <div class="kart-ic">
        ${r.konum
          ? html`<div id="mini-harita"></div><p class="ipucu" style="margin-top:8px">${koordinat(r.konum)}</p>`
          : html`<div class="bos" style="padding:18px 6px"><strong>Konum bilgisi yok</strong>Görüntüde EXIF GPS bulunamadı ve elle konum girilmedi.</div>`}
      </div>
    </div>`;
}

function miniHarita(r) {
  const kap = $("#mini-harita");
  if (!kap || !leafletVarMi(kap)) return;
  const L = window.L;
  const nokta = [r.konum.enlem, r.konum.boylam];
  const harita = L.map(kap, { zoomControl: false, attributionControl: true }).setView(nokta, 17);
  altlikEkle(harita);
  const renk = r.en_yuksek_siddet ? SIDDETLER[r.en_yuksek_siddet].renk : "#9aa0a6";
  L.circleMarker(nokta, { radius: 10, color: "#fff", weight: 2, fillColor: renk, fillOpacity: 0.95 }).addTo(harita);
}

async function sil(r) {
  const onay = await onayIste({
    baslik: "Rapor silinsin mi?",
    metin: `"${r.dosya_adi}" raporu, ${r.tespit_sayisi} tespiti ve görüntüsüyle birlikte kalıcı olarak silinecek. Bu işlem geri alınamaz.`,
    onay: "Kalıcı olarak sil",
    tehlike: true,
  });
  if (!onay) return;
  const dugme = $("#sil");
  dugme.disabled = true;
  try {
    await api.raporSil(r.id);
    window.location.href = "index.html";
  } catch (hata) {
    dugme.disabled = false;
    hataGoster($("#islem-durumu"), hata);
  }
}

async function baslat() {
  baglantiyiKontrolEt().catch(() => {});
  const kap = $("#rapor-kap");
  const id = new URLSearchParams(location.search).get("id");
  if (!id) {
    kap.innerHTML = '<div class="bos"><strong>Rapor seçilmedi</strong><a href="index.html">Haritadan</a> bir rapor seçin.</div>';
    return;
  }
  let r;
  try {
    r = await api.rapor(id);
  } catch (hata) {
    if (hata.durum === 404) {
      kap.innerHTML = '<div class="bos"><strong>Rapor bulunamadı</strong>Silinmiş olabilir. <a href="index.html">Haritaya dön</a></div>';
    } else hataGoster(kap, hata);
    return;
  }

  document.title = `${r.dosya_adi} · Yol Hasar Paneli`;
  kap.innerHTML = html`
    <div class="sayfa-baslik">
      <div><h1>${r.dosya_adi}</h1><p>Rapor #${r.id} · ${tarih(r.olusturma_tarihi)}</p></div>
      <button class="dugme tehlike" id="sil" type="button">Raporu sil</button>
    </div>
    <div id="islem-durumu"></div>
    <div class="detay-duzen">
      <div id="gorunum"></div>
      <div class="yan-sutun">${ozetKarti(r)}${konumKarti(r)}</div>
    </div>`;
  $("#sil").addEventListener("click", () => sil(r));
  miniHarita(r);
  await tespitGorunumu($("#gorunum"), r);
}

baslat();
