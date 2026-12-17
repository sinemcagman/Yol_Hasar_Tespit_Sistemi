// Ana sayfa: hasar raporlarını haritada ve listede gösterir, filtreler.
import {
  $, $$, SIDDETLER, TURLER, VARSAYILAN_MERKEZ, altlikEkle, api, baglantiyiKontrolEt,
  gecenSure, hataGoster, html, leafletVarMi, sayi, siddetRozeti, turEtiketi,
} from "./ortak.js";

const durum = {
  raporlar: [],
  turler: new Set(Object.keys(TURLER)),
  siddetler: new Set([...Object.keys(SIDDETLER), "yok"]),
  arama: "",
  siralama: "puan",
  seciliId: null,
};

let harita = null;
const isaretler = new Map(); // rapor id -> Leaflet işaretçisi
let isaretKatmani = null;

// --- Filtre düğmeleri -------------------------------------------------------------

function filtreleriKur() {
  $("#tur-filtre").innerHTML = Object.entries(TURLER)
    .map(([kod, t]) => html`
      <label class="secenek"><input type="checkbox" value="${kod}" checked>
        <span><span class="tur-etiket" style="--renk:${t.renk}">${t.ad}</span></span></label>`)
    .join("");
  const siddetler = [...Object.entries(SIDDETLER), ["yok", { ad: "Hasarsız", renk: "#9aa0a6" }]];
  $("#siddet-filtre").innerHTML = siddetler
    .map(([kod, s]) => html`
      <label class="secenek"><input type="checkbox" value="${kod}" checked>
        <span><span class="tur-etiket" style="--renk:${s.renk}">${s.ad}</span></span></label>`)
    .join("");
  $("#lejant").innerHTML += siddetler
    .map(([, s]) => html`<span><i style="background:${s.renk}"></i>${s.ad}</span>`)
    .join("");

  $("#tur-filtre").addEventListener("change", (e) => {
    e.target.checked ? durum.turler.add(e.target.value) : durum.turler.delete(e.target.value);
    guncelle();
  });
  $("#siddet-filtre").addEventListener("change", (e) => {
    e.target.checked ? durum.siddetler.add(e.target.value) : durum.siddetler.delete(e.target.value);
    guncelle();
  });
  $("#arama").addEventListener("input", (e) => {
    durum.arama = e.target.value.trim().toLocaleLowerCase("tr");
    guncelle();
  });
  $("#siralama").addEventListener("change", (e) => {
    durum.siralama = e.target.value;
    guncelle();
  });
}

function suzulmus() {
  const sonuc = durum.raporlar.filter((r) => {
    if (!durum.siddetler.has(r.en_yuksek_siddet || "yok")) return false;
    const turleri = Object.keys(r.tur_sayilari);
    // Hasarsız raporlar tür filtresinden etkilenmez; diğerleri seçili türlerden birini içermeli.
    if (turleri.length && !turleri.some((t) => durum.turler.has(t))) return false;
    if (durum.arama && !r.dosya_adi.toLocaleLowerCase("tr").includes(durum.arama)) return false;
    return true;
  });
  const anahtar = durum.siralama === "tarih"
    ? (r) => new Date(r.olusturma_tarihi).getTime()
    : (r) => r.en_yuksek_puan ?? -1;
  return sonuc.sort((a, b) => anahtar(b) - anahtar(a));
}

// --- Liste ------------------------------------------------------------------------

function listeyiCiz(raporlar) {
  const liste = $("#rapor-listesi");
  const konumsuz = raporlar.filter((r) => !r.konum).length;
  $("#liste-sayac").textContent =
    `${raporlar.length} / ${durum.raporlar.length} rapor` + (konumsuz ? ` · ${konumsuz} konumsuz` : "");

  if (!raporlar.length) {
    liste.innerHTML = durum.raporlar.length
      ? '<li class="bos"><strong>Filtreye uyan rapor yok</strong>Filtreleri genişletmeyi deneyin.</li>'
      : '<li class="bos"><strong>Henüz rapor yok</strong><a href="yukle.html">Görüntü yükleyerek</a> başlayın.</li>';
    return;
  }
  liste.innerHTML = raporlar
    .map((r) => html`
      <li class="rapor-ogesi${r.id === durum.seciliId ? " secili" : ""}" data-id="${r.id}" tabindex="0"
          aria-label="${r.dosya_adi}, ${r.tespit_sayisi} tespit">
        <img src="${api.url(r.goruntu_url)}" alt="" loading="lazy">
        <div style="min-width:0">
          <div class="baslik">${r.dosya_adi}</div>
          <div class="alt">
            <span>${r.tespit_sayisi} tespit</span>
            <span>${gecenSure(r.olusturma_tarihi)}</span>
            ${r.konum ? "" : html`<span title="GPS bilgisi yok">📍 konum yok</span>`}
          </div>
        </div>
        <div class="puan">
          <b>${r.en_yuksek_puan != null ? sayi(r.en_yuksek_puan) : "–"}</b>
          ${siddetRozeti(r.en_yuksek_siddet)}
        </div>
      </li>`)
    .join("");
}

function sec(id, { haritadaOdaklan = true } = {}) {
  durum.seciliId = id;
  $$(".rapor-ogesi").forEach((li) => li.classList.toggle("secili", Number(li.dataset.id) === id));
  const isaret = isaretler.get(id);
  if (isaret && harita) {
    if (haritadaOdaklan) harita.flyTo(isaret.getLatLng(), Math.max(harita.getZoom(), 16), { duration: 0.6 });
    isaret.openPopup();
  } else if (!isaret) {
    window.location.href = `rapor.html?id=${id}`;
  }
}

function listeOlaylari() {
  const liste = $("#rapor-listesi");
  liste.addEventListener("click", (e) => {
    const oge = e.target.closest(".rapor-ogesi");
    if (oge) sec(Number(oge.dataset.id));
  });
  liste.addEventListener("keydown", (e) => {
    const oge = e.target.closest(".rapor-ogesi");
    if (!oge) return;
    if (e.key === "Enter") window.location.href = `rapor.html?id=${oge.dataset.id}`;
    if (e.key === " ") { e.preventDefault(); sec(Number(oge.dataset.id)); }
    if (e.key === "ArrowDown") { e.preventDefault(); oge.nextElementSibling?.focus(); }
    if (e.key === "ArrowUp") { e.preventDefault(); oge.previousElementSibling?.focus(); }
  });
}

// --- Harita -----------------------------------------------------------------------

function haritayiKur() {
  if (!leafletVarMi($("#harita"))) return;
  const L = window.L;
  harita = L.map("harita", { zoomControl: true }).setView(VARSAYILAN_MERKEZ, 13);
  altlikEkle(harita);
  isaretKatmani = L.featureGroup().addTo(harita);
}

function popupIcerigi(r) {
  const turler = Object.entries(r.tur_sayilari).map(([k, n]) => turEtiketi(k, n));
  return html`
    <div class="popup">
      <img src="${api.url(r.goruntu_url)}" alt="">
      <div class="baslik">${r.dosya_adi}</div>
      <div class="alt">${gecenSure(r.olusturma_tarihi)} · ${r.tespit_sayisi} tespit</div>
      ${turler.length ? html`<div class="turler">${turler}</div>` : ""}
      <div class="satir">${siddetRozeti(r.en_yuksek_siddet)}<a href="rapor.html?id=${r.id}">Detay →</a></div>
    </div>`;
}

function haritayiCiz(raporlar, { sigdir = false } = {}) {
  if (!harita) return;
  const L = window.L;
  isaretKatmani.clearLayers();
  isaretler.clear();
  for (const r of raporlar) {
    if (!r.konum) continue;
    const renk = r.en_yuksek_siddet ? SIDDETLER[r.en_yuksek_siddet].renk : "#9aa0a6";
    const isaret = L.circleMarker([r.konum.enlem, r.konum.boylam], {
      radius: 7 + Math.round((r.en_yuksek_puan || 0) / 12),
      color: "#fff",
      weight: 2,
      fillColor: renk,
      fillOpacity: 0.92,
    })
      .bindPopup(String(popupIcerigi(r)), { minWidth: 230 })
      .bindTooltip(`${r.dosya_adi} · ${r.en_yuksek_puan != null ? sayi(r.en_yuksek_puan) : "hasarsız"}`)
      .on("click", () => sec(r.id, { haritadaOdaklan: false }));
    isaret.addTo(isaretKatmani);
    isaretler.set(r.id, isaret);
  }
  if (sigdir && isaretKatmani.getLayers().length) {
    harita.fitBounds(isaretKatmani.getBounds(), { padding: [40, 40], maxZoom: 16 });
  }
}

// --- Akış -------------------------------------------------------------------------

function istatistikleriYaz() {
  const r = durum.raporlar;
  $("#ist-rapor").textContent = r.length;
  $("#ist-tespit").textContent = r.reduce((t, x) => t + x.tespit_sayisi, 0);
  $("#ist-kritik").textContent = r.filter((x) => x.en_yuksek_siddet === "kritik").length;
}

function guncelle(secenekler) {
  const raporlar = suzulmus();
  listeyiCiz(raporlar);
  haritayiCiz(raporlar, secenekler);
}

async function baslat() {
  filtreleriKur();
  listeOlaylari();
  haritayiKur();
  baglantiyiKontrolEt().catch(() => {});
  try {
    const { raporlar } = await api.raporlar();
    durum.raporlar = raporlar;
    istatistikleriYaz();
    guncelle({ sigdir: true });
    const secili = Number(new URLSearchParams(location.search).get("sec"));
    if (secili && isaretler.has(secili)) sec(secili);
  } catch (hata) {
    $("#liste-sayac").textContent = "";
    hataGoster($("#harita-uyari"), hata);
    $("#rapor-listesi").innerHTML = "";
  }
}

baslat();
