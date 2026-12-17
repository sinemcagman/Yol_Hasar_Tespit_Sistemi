// Onarım öncelik raporu: tablo, özet, CSV indirme ve yazdırarak PDF.
import {
  $, TURLER, api, baglantiyiKontrolEt, hataGoster, html, koordinat,
  puanCubugu, siddetRozeti, tarih, turEtiketi,
} from "./ortak.js";

const ONCELIKLER = {
  acil: { ad: "Acil", renk: "#cf3328", derece: 3 },
  yuksek: { ad: "Yüksek", renk: "#e0701c", derece: 2 },
  orta: { ad: "Orta", renk: "#c99a00", derece: 1 },
  dusuk: { ad: "Düşük", renk: "#2f9466", derece: 0 },
};

let veri = null;

function ozetCiz(satirlar) {
  $("#ozet").innerHTML = Object.entries(ONCELIKLER)
    .map(([kod, o]) => {
      const n = satirlar.filter((s) => s.oncelik === kod).length;
      const sure = { acil: "24 saat içinde", yuksek: "1 hafta içinde", orta: "1 ay içinde", dusuk: "Planlı bakımda" }[kod];
      return html`
        <div class="kart istatistik" style="--renk:${o.renk}">
          <div class="deger">${n}</div>
          <div class="etiket"><b>${o.ad}</b> · ${sure}</div>
        </div>`;
    })
    .join("");
}

function konumHucresi(s) {
  if (!s.konum) return html`<span class="kod">Konum yok</span>`;
  return html`<a class="kod" href="index.html?sec=${s.rapor_idleri[0]}" title="Haritada göster">${koordinat(s.konum)}</a>`;
}

function raporlarHucresi(s) {
  return s.rapor_idleri.map((id, i) =>
    html`${i ? ", " : ""}<a href="rapor.html?id=${id}" title="${(s.dosyalar || [])[i] || ""}">#${id}</a>`);
}

function tabloCiz() {
  const enAz = ONCELIKLER[$("#seviye").value].derece;
  const satirlar = veri.satirlar.filter((s) => ONCELIKLER[s.oncelik].derece >= enAz);
  ozetCiz(veri.satirlar);
  $("#yazdir-baslik").textContent =
    `Yol Hasar Tespit Sistemi · Onarım öncelik raporu · ${tarih(veri.olusturma_tarihi)} · ` +
    `birleştirme ${veri.birlestirme_m} m · ${satirlar.length} bölge`;

  if (!satirlar.length) {
    $("#tablo").innerHTML = veri.satirlar.length
      ? '<div class="bos"><strong>Bu seviyede bölge yok</strong>Öncelik filtresini genişletin.</div>'
      : '<div class="bos"><strong>Onarım gerektiren bölge yok</strong>Hasar içeren rapor bulunmuyor.</div>';
    return;
  }
  $("#tablo").innerHTML = html`
    <table class="tablo">
      <thead><tr>
        <th class="sayi">#</th><th>Öncelik</th><th>Öncelik puanı</th><th>Önerilen süre</th>
        <th>Baskın hasar</th><th>En yüksek şiddet</th><th class="sayi">Tespit</th>
        <th>Konum</th><th>Raporlar</th><th>Son rapor</th>
      </tr></thead>
      <tbody>${satirlar.map((s) => {
        const o = ONCELIKLER[s.oncelik];
        const turler = Object.entries(s.tur_sayilari)
          .map(([k, n]) => `${(TURLER[k] || { ad: k }).ad} ×${n}`).join(", ");
        return html`<tr>
          <td class="sayi sira">${s.sira}</td>
          <td><span class="oncelik" style="--renk:${o.renk}">${o.ad}</span></td>
          <td>${puanCubugu(s.oncelik_puani, o.renk)}</td>
          <td>${s.onerilen_sure}</td>
          <td title="${turler}">${s.baskin_tur ? turEtiketi(s.baskin_tur) : "—"}</td>
          <td>${siddetRozeti(s.en_yuksek_siddet)}</td>
          <td class="sayi">${s.tespit_sayisi}</td>
          <td>${konumHucresi(s)}</td>
          <td>${raporlarHucresi(s)}</td>
          <td>${tarih(s.son_tarih)}</td>
        </tr>`;
      })}</tbody>
    </table>`;
}

async function yukle() {
  const mesafe = $("#mesafe").value;
  $("#csv").href = api.oncelikCsvUrl(mesafe);
  $("#durum").innerHTML = "";
  try {
    veri = await api.oncelik(mesafe);
    tabloCiz();
  } catch (hata) {
    $("#tablo").innerHTML = "";
    hataGoster($("#durum"), hata);
  }
}

baglantiyiKontrolEt().catch(() => {});
$("#mesafe").addEventListener("change", yukle);
$("#seviye").addEventListener("change", () => veri && tabloCiz());
$("#yazdir").addEventListener("click", () => window.print());
yukle();
