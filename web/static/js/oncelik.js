// Onarım öncelik raporu: özet, bölge tablosu, CSV indirme ve yazdırarak PDF.
import {
  $, ONCELIKLER, TURLER, api, baglantiyiKontrolEt, hataGoster, html, ikon, koordinat,
  oncelikRozeti, puanCubugu, siddetRozeti, tarih, turEtiketi,
} from "./ortak.js";

const OZET_IKONU = { acil: ["alert-triangle", "tehlike"], yuksek: ["clock", "turuncu"],
                     orta: ["calendar", "uyari"], dusuk: ["tools", "basari"] };
let veri = null;

function ozetCiz(satirlar) {
  $("#ozet").innerHTML = String(html`${Object.entries(ONCELIKLER).map(([kod, o]) => {
    const [ad, ton] = OZET_IKONU[kod];
    const n = satirlar.filter((s) => s.oncelik === kod).length;
    return html`
      <div class="kart kpi">
        <span class="kpi-ikon ${ton}">${ikon(ad)}</span>
        <div><div class="deger">${n}</div><div class="etiket">${o.ad} · ${o.sure}</div></div>
      </div>`;
  })}`);
}

function iskeletCiz() {
  $("#tablo").innerHTML = `<div class="kart-ic yigin" aria-hidden="true" style="gap:14px">${
    Array.from({ length: 5 }, () => '<span class="iskelet" style="height:18px"></span>').join("")}</div>`;
}

function tabloCiz() {
  const enAz = ONCELIKLER[$("#seviye").value].derece;
  const satirlar = veri.satirlar.filter((s) => ONCELIKLER[s.oncelik].derece >= enAz);
  ozetCiz(veri.satirlar);
  $("#bolge-sayisi").textContent = `(${satirlar.length})`;
  $("#yazdir-bilgi").textContent =
    `${tarih(veri.olusturma_tarihi)} · birleştirme ${veri.birlestirme_m} m · ${satirlar.length} bölge`;

  if (!satirlar.length) {
    $("#tablo").innerHTML = String(veri.satirlar.length
      ? html`<div class="bos"><span class="bos-ikon">${ikon("filter")}</span><strong>Bu seviyede bölge yok</strong>
          <p>“Göster” filtresini genişleterek daha düşük öncelikli bölgeleri de listeleyin.</p></div>`
      : html`<div class="bos"><span class="bos-ikon">${ikon("circle-check")}</span><strong>Onarım bekleyen bölge yok</strong>
          <p>Hasar içeren bir rapor olduğunda bölgeler burada, en acilden başlayarak sıralanır.</p>
          <a class="dugme ana" href="yukle.html">${ikon("photo-up")}Görüntü yükle</a></div>`);
    return;
  }

  $("#tablo").innerHTML = String(html`
    <table class="tablo">
      <thead><tr>
        <th class="sayi">#</th><th>Öncelik</th><th>Puan</th><th>Süre</th>
        <th>Baskın hasar</th><th>Şiddet</th><th class="sayi">Hasar</th>
        <th>Konum</th><th>Raporlar</th><th>Son rapor</th>
      </tr></thead>
      <tbody>${satirlar.map((s) => {
        const o = ONCELIKLER[s.oncelik];
        const dagilim = Object.entries(s.tur_sayilari)
          .map(([k, n]) => `${(TURLER[k] || { ad: k }).ad} ×${n}`).join(", ");
        return html`<tr>
          <td class="sayi sira">${s.sira}</td>
          <td>${oncelikRozeti(s.oncelik)}</td>
          <td>${puanCubugu(s.oncelik_puani, o.renk)}</td>
          <td class="birincil tek-satir">${s.onerilen_sure}</td>
          <td title="${dagilim}">${s.baskin_tur ? turEtiketi(s.baskin_tur) : "—"}</td>
          <td>${siddetRozeti(s.en_yuksek_siddet)}</td>
          <td class="sayi">${s.tespit_sayisi}</td>
          <td class="tek-satir">${s.konum
            ? html`<a href="index.html?sec=${s.rapor_idleri[0]}" title="Haritada göster">${koordinat(s.konum)}</a>`
            : html`<span class="soluk">Konumsuz</span>`}</td>
          <td>${s.rapor_idleri.map((id, i) =>
            html`${i ? ", " : ""}<a href="rapor.html?id=${id}" title="${(s.dosyalar || [])[i] || ""}">#${id}</a>`)}</td>
          <td class="ikincil tek-satir">${tarih(s.son_tarih)}</td>
        </tr>`;
      })}</tbody>
    </table>`);
}

async function yukle() {
  const mesafe = $("#mesafe").value;
  $("#csv").href = api.oncelikCsvUrl(mesafe);
  $("#durum").innerHTML = "";
  iskeletCiz();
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
