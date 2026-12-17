// Hasar haritası: raporları haritada ve listede gösterir, tür/şiddet/arama ile süzer.
import {
  $, $$, SIDDETLER, TURLER, VARSAYILAN_MERKEZ, altlikEkle, api, baglantiyiKontrolEt,
  gecenSure, hataGoster, html, ikon, leafletVarMi, sayi, siddetRozeti, turEtiketi,
} from "./ortak.js";

const HASARSIZ = { ad: "Hasar yok", renk: "#9aa1b0" };
const durum = {
  raporlar: [],
  turler: new Set(Object.keys(TURLER)),
  siddetler: new Set([...Object.keys(SIDDETLER), "yok"]),
  arama: "",
  siralama: "puan",
  seciliId: null,
};

let harita = null;
let isaretKatmani = null;
const isaretler = new Map(); // rapor id -> Leaflet işaretçisi

// --- Filtreler --------------------------------------------------------------------

function filtreleriKur() {
  $("#tur-filtre").innerHTML = String(html`${Object.entries(TURLER).map(([kod, t]) => html`
    <label><input type="checkbox" value="${kod}" checked>${turEtiketi(kod)}</label>`)}`);
  const siddetler = [...Object.entries(SIDDETLER), ["yok", HASARSIZ]];
  $("#siddet-filtre").innerHTML = String(html`${siddetler.map(([kod, s]) => html`
    <label><input type="checkbox" value="${kod}" checked><span class="tur" style="--renk:${s.renk}"><i></i>${s.ad}</span></label>`)}`);
  $("#lejant").innerHTML = String(html`${siddetler.map(([, s]) =>
    html`<span><i style="--renk:${s.renk}"></i>${s.ad}</span>`)}`);

  const bagla = (kap, kume, sayac, toplam) => {
    $(kap).addEventListener("change", (e) => {
      e.target.checked ? kume.add(e.target.value) : kume.delete(e.target.value);
      const el = $(sayac);
      el.textContent = kume.size;
      el.classList.toggle("gizli", kume.size === toplam);
      guncelle();
    });
  };
  bagla("#tur-filtre", durum.turler, "#tur-sayac", Object.keys(TURLER).length);
  bagla("#siddet-filtre", durum.siddetler, "#siddet-sayac", siddetler.length);

  // Açılır menüler: dışarı tıklayınca ve Esc ile kapanır.
  document.addEventListener("click", (e) => {
    $$("details.acilir[open]").forEach((d) => !d.contains(e.target) && d.removeAttribute("open"));
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") $$("details.acilir[open]").forEach((d) => d.removeAttribute("open"));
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
    if (turleri.length && !turleri.some((t) => durum.turler.has(t))) return false;
    return !durum.arama || r.dosya_adi.toLocaleLowerCase("tr").includes(durum.arama);
  });
  const anahtar = durum.siralama === "tarih"
    ? (r) => new Date(r.olusturma_tarihi).getTime()
    : (r) => r.en_yuksek_puan ?? -1;
  return sonuc.sort((a, b) => anahtar(b) - anahtar(a));
}

// --- Liste ------------------------------------------------------------------------

function iskeletCiz() {
  $("#rapor-listesi").innerHTML = Array.from({ length: 6 }, () => `
    <li class="iskelet-oge" aria-hidden="true">
      <span class="iskelet" style="height:48px"></span>
      <span><span class="iskelet" style="height:14px;width:70%"></span>
      <span class="iskelet" style="height:12px;width:45%;margin-top:8px"></span></span>
    </li>`).join("");
}

function listeyiCiz(raporlar) {
  const liste = $("#rapor-listesi");
  $("#liste-sayac").textContent = raporlar.length === durum.raporlar.length
    ? `${raporlar.length} rapor`
    : `${raporlar.length} / ${durum.raporlar.length} rapor`;

  if (!durum.raporlar.length) {
    liste.innerHTML = String(html`<li class="bos"><p>Yüklenen görüntüler burada, en acil olandan başlayarak listelenir.</p></li>`);
    return;
  }
  if (!raporlar.length) {
    liste.innerHTML = String(html`<li class="bos"><strong>Filtreye uyan rapor yok</strong>
      <p>Hasar türü ve şiddet filtrelerini genişletin ya da aramayı temizleyin.</p></li>`);
    return;
  }
  liste.innerHTML = String(html`${raporlar.map((r) => html`
    <li class="rapor-ogesi${r.id === durum.seciliId ? " secili" : ""}" data-id="${r.id}" tabindex="0">
      <img src="${api.url(r.goruntu_url)}" alt="" loading="lazy">
      <div style="min-width:0">
        <div class="baslik">${r.dosya_adi}</div>
        <div class="alt">
          <span>${r.tespit_sayisi ? `${r.tespit_sayisi} hasar` : "Hasar yok"}</span>
          <span>${ikon("clock")}${gecenSure(r.olusturma_tarihi)}</span>
          ${r.konum ? "" : html`<span title="Fotoğrafta GPS bilgisi yok">${ikon("map-pin")}Konumsuz</span>`}
        </div>
      </div>
      <div class="sag">
        <b>${r.en_yuksek_puan != null ? sayi(r.en_yuksek_puan) : "–"}</b>
        ${siddetRozeti(r.en_yuksek_siddet)}
      </div>
    </li>`)}`);
}

function sec(id, { odaklan = true } = {}) {
  durum.seciliId = id;
  $$(".rapor-ogesi").forEach((li) => li.classList.toggle("secili", Number(li.dataset.id) === id));
  const isaret = isaretler.get(id);
  if (!isaret || !harita) {
    window.location.href = `rapor.html?id=${id}`;
    return;
  }
  if (odaklan) harita.flyTo(isaret.getLatLng(), Math.max(harita.getZoom(), 16), { duration: 0.5 });
  isaret.openPopup();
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
    else if (e.key === " ") { e.preventDefault(); sec(Number(oge.dataset.id)); }
    else if (e.key === "ArrowDown") { e.preventDefault(); oge.nextElementSibling?.focus(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); oge.previousElementSibling?.focus(); }
  });
}

// --- Harita -----------------------------------------------------------------------

function haritayiKur() {
  if (!leafletVarMi($("#harita"))) return;
  const L = window.L;
  harita = L.map("harita", { zoomControl: false }).setView(VARSAYILAN_MERKEZ, 13);
  L.control.zoom({ position: "topright", zoomInTitle: "Yakınlaştır", zoomOutTitle: "Uzaklaştır" }).addTo(harita);
  altlikEkle(harita);
  isaretKatmani = L.featureGroup().addTo(harita);
}

function popupIcerigi(r) {
  const turler = Object.entries(r.tur_sayilari).map(([k, n]) => turEtiketi(k, n));
  return String(html`
    <div class="popup">
      <img src="${api.url(r.goruntu_url)}" alt="">
      <div class="popup-ic">
        <div><div class="baslik">${r.dosya_adi}</div><div class="soluk">${gecenSure(r.olusturma_tarihi)}</div></div>
        ${turler.length ? html`<div class="turler">${turler}</div>` : ""}
        <div class="satir">
          <span>${siddetRozeti(r.en_yuksek_siddet)} ${r.en_yuksek_puan != null ? html`<b>${sayi(r.en_yuksek_puan)}</b> puan` : ""}</span>
          <a class="dugme ana kucuk" href="rapor.html?id=${r.id}">Ayrıntı</a>
        </div>
      </div>
    </div>`);
}

function haritayiCiz(raporlar, { sigdir = false } = {}) {
  if (!harita) return;
  const L = window.L;
  isaretKatmani.clearLayers();
  isaretler.clear();
  // Az şiddetliler önce çizilir; kritikler üstte kalır.
  const sirali = [...raporlar].sort((a, b) => (a.en_yuksek_puan ?? -1) - (b.en_yuksek_puan ?? -1));
  for (const r of sirali) {
    if (!r.konum) continue;
    const renk = r.en_yuksek_siddet ? SIDDETLER[r.en_yuksek_siddet].renk : HASARSIZ.renk;
    const isaret = L.circleMarker([r.konum.enlem, r.konum.boylam], {
      radius: 7 + Math.round((r.en_yuksek_puan || 0) / 14),
      color: "#fff", weight: 2.5, fillColor: renk, fillOpacity: 1,
    })
      .bindPopup(popupIcerigi(r), { minWidth: 260, maxWidth: 260 })
      .bindTooltip(r.dosya_adi, { direction: "top", offset: [0, -8] })
      .on("click", () => sec(r.id, { odaklan: false }));
    isaret.addTo(isaretKatmani);
    isaretler.set(r.id, isaret);
  }
  if (sigdir && isaretKatmani.getLayers().length) {
    harita.fitBounds(isaretKatmani.getBounds(), { padding: [48, 48], maxZoom: 16 });
  }
}

function bosDurumuGoster(goster) {
  const kap = $("#harita-bos");
  kap.classList.toggle("gizli", !goster);
  if (!goster) return;
  kap.innerHTML = String(html`
    <div class="kart">
      <div class="bos">
        <span class="bos-ikon">${ikon("map-pin")}</span>
        <strong>Haritada henüz hasar yok</strong>
        <p>Yol fotoğraflarını yükleyin; tespit edilen hasarlar GPS konumlarıyla buraya, şiddetine göre renklenerek eklenir.</p>
        <a class="dugme ana" href="yukle.html">${ikon("photo-up")}İlk görüntüyü yükle</a>
      </div>
    </div>`);
}

// --- Akış -------------------------------------------------------------------------

function istatistikleriYaz(acilBolge) {
  const r = durum.raporlar;
  $("#ist-rapor").textContent = r.length;
  $("#ist-tespit").textContent = r.reduce((t, x) => t + x.tespit_sayisi, 0);
  $("#ist-konumsuz").textContent = r.filter((x) => !x.konum).length;
  $("#ist-acil").textContent = acilBolge ?? "–";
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
  iskeletCiz();
  baglantiyiKontrolEt().catch(() => {});
  try {
    const [{ raporlar }, oncelik] = await Promise.all([
      api.raporlar(),
      api.oncelik(25).catch(() => null),
    ]);
    durum.raporlar = raporlar;
    istatistikleriYaz(oncelik ? oncelik.satirlar.filter((s) => s.oncelik === "acil").length : null);
    bosDurumuGoster(!raporlar.length);
    guncelle({ sigdir: true });
    const secili = Number(new URLSearchParams(location.search).get("sec"));
    if (secili && isaretler.has(secili)) sec(secili);
  } catch (hata) {
    $("#liste-sayac").textContent = "";
    $("#rapor-listesi").innerHTML = "";
    hataGoster($("#rapor-listesi"), hata);
  }
}

baslat();
