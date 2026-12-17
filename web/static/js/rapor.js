// Tek raporun ayrıntısı: işaretli görüntü, tespit tablosu, özet, konum ve silme.
import {
  $, SIDDETLER, altlikEkle, api, baglantiyiKontrolEt, hataGoster, html, ikon, koordinat,
  leafletVarMi, onayIste, sayi, siddetRozeti, tarih, turEtiketi,
} from "./ortak.js";
import { tespitGorunumu } from "./tespit_gorunumu.js";

function kirinti(son) {
  return html`<ol class="kirinti" aria-label="Konum"><li><a href="index.html">Yol Hasar</a></li><li><a href="index.html">Hasar haritası</a></li><li aria-current="page">${son}</li></ol>`;
}

function ozetKarti(r) {
  const turler = Object.entries(r.tur_sayilari);
  const renk = r.en_yuksek_siddet ? SIDDETLER[r.en_yuksek_siddet].renk : null;
  return html`
    <div class="kart">
      <div class="kart-ust"><h2>Özet</h2>${siddetRozeti(r.en_yuksek_siddet)}</div>
      <div class="kart-ic">
        <div class="buyuk-puan" ${renk ? html`style="color:${renk}"` : ""}>
          <b>${r.en_yuksek_puan != null ? sayi(r.en_yuksek_puan) : "0"}</b><span>/ 100</span>
        </div>
        <p class="ipucu">En yüksek hasar puanı; türün tehlikesi, kapladığı alan ve modelin güveninden hesaplanır.</p>
        <dl class="bilgi-listesi" style="margin-top:12px">
          ${turler.map(([kod, n]) => html`<dt>${turEtiketi(kod)}</dt><dd>${n}</dd>`)}
          <dt>Tarih</dt><dd>${tarih(r.olusturma_tarihi)}</dd>
          <dt>Görüntü</dt><dd>${r.genislik} × ${r.yukseklik} px</dd>
          ${r.model ? html`<dt>Model</dt><dd class="tek-satir" title="${r.model}">${r.model}</dd>` : ""}
        </dl>
      </div>
    </div>`;
}

function konumKarti(r) {
  return html`
    <div class="kart">
      <div class="kart-ust"><h2>Konum</h2>
        ${r.konum ? html`<a class="dugme kucuk" href="index.html?sec=${r.id}">${ikon("map")}Haritada göster</a>` : ""}
      </div>
      <div class="kart-ic">
        ${r.konum
          ? html`<div id="mini-harita" role="region" aria-label="Rapor konumu"></div>
                 <p class="ipucu" style="margin-top:10px">${ikon("map-pin")} ${koordinat(r.konum)}</p>`
          : html`<div class="bos" style="padding:16px 4px"><span class="bos-ikon">${ikon("map-pin")}</span>
                 <strong>Konum bilgisi yok</strong>
                 <p>Fotoğrafta GPS bulunmadığı için bu rapor haritada görünmez. Yeniden yüklerken “Haritadan seç” ile konum verebilirsiniz.</p></div>`}
      </div>
    </div>`;
}

function miniHarita(r) {
  const kap = $("#mini-harita");
  if (!kap || !leafletVarMi(kap)) return;
  const L = window.L;
  const nokta = [r.konum.enlem, r.konum.boylam];
  const harita = L.map(kap, { zoomControl: false, scrollWheelZoom: false }).setView(nokta, 17);
  altlikEkle(harita);
  const renk = r.en_yuksek_siddet ? SIDDETLER[r.en_yuksek_siddet].renk : "#9aa1b0";
  L.circleMarker(nokta, { radius: 10, color: "#fff", weight: 2.5, fillColor: renk, fillOpacity: 1 }).addTo(harita);
}

async function sil(r) {
  const onay = await onayIste({
    baslik: "Rapor silinsin mi?",
    metin: `“${r.dosya_adi}” raporu, ${r.tespit_sayisi} tespiti ve görüntüsüyle birlikte kalıcı olarak silinecek. Bu işlem geri alınamaz.`,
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

function bosSayfa(kap, baslik, metin) {
  kap.innerHTML = String(html`
    <div class="sayfa-ust"><div><h1>Rapor</h1>${kirinti("Rapor")}</div></div>
    <div class="kart"><div class="bos"><span class="bos-ikon">${ikon("file-text")}</span>
      <strong>${baslik}</strong><p>${metin}</p>
      <a class="dugme ana" href="index.html">${ikon("map")}Haritaya dön</a></div></div>`);
}

async function baslat() {
  baglantiyiKontrolEt().catch(() => {});
  const kap = $("#rapor-kap");
  const id = new URLSearchParams(location.search).get("id");
  if (!id) return bosSayfa(kap, "Rapor seçilmedi", "Haritadan ya da listeden bir rapor seçin.");
  let r;
  try {
    r = await api.rapor(id);
  } catch (hata) {
    if (hata.durum === 404) return bosSayfa(kap, "Rapor bulunamadı", "Bu rapor silinmiş olabilir.");
    kap.innerHTML = "";
    return hataGoster(kap, hata);
  }

  document.title = `${r.dosya_adi} · Yol Hasar Tespit Sistemi`;
  kap.innerHTML = String(html`
    <div class="sayfa-ust">
      <div><h1>${r.dosya_adi}</h1>${kirinti(`Rapor #${r.id}`)}</div>
      <div class="eylemler">
        <button class="dugme tehlike" id="sil" type="button">${ikon("trash")}Raporu sil</button>
      </div>
    </div>
    <div id="islem-durumu" style="margin-bottom:12px"></div>
    <div class="detay-duzen">
      <div id="gorunum"></div>
      <div class="yigin">${ozetKarti(r)}${konumKarti(r)}</div>
    </div>`);
  $("#sil").addEventListener("click", () => sil(r));
  miniHarita(r);
  await tespitGorunumu($("#gorunum"), r);
}

baslat();
