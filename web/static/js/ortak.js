// Tüm sayfaların paylaştığı sabitler, API istemcisi, kabuk (menü, model durumu) ve yardımcılar.

const API_TABAN = (window.YOLHASAR_API || "").replace(/\/$/, "");
const IKONLAR = "static/img/ikonlar.svg";

export const TURLER = {
  D00: { ad: "Boyuna çatlak", renk: "#3166e0" },
  D10: { ad: "Enine çatlak", renk: "#0e9fae" },
  D20: { ad: "Timsah sırtı çatlak", renk: "#8957e5" },
  D40: { ad: "Çukur", renk: "#d6336c" },
};

export const SIDDETLER = {
  dusuk: { ad: "Düşük", renk: "#18a98b", derece: 0 },
  orta: { ad: "Orta", renk: "#f2a93b", derece: 1 },
  yuksek: { ad: "Yüksek", renk: "#f0743e", derece: 2 },
  kritik: { ad: "Kritik", renk: "#e4405f", derece: 3 },
};

export const ONCELIKLER = {
  acil: { ad: "Acil", renk: "#e4405f", derece: 3, sure: "24 saat içinde" },
  yuksek: { ad: "Yüksek", renk: "#f0743e", derece: 2, sure: "1 hafta içinde" },
  orta: { ad: "Orta", renk: "#f2a93b", derece: 1, sure: "1 ay içinde" },
  dusuk: { ad: "Düşük", renk: "#18a98b", derece: 0, sure: "Planlı bakımda" },
};

export class ApiHatasi extends Error {
  constructor(mesaj, durum) {
    super(mesaj);
    this.durum = durum;
  }
}

async function istek(yol, secenekler = {}) {
  let yanit;
  try {
    yanit = await fetch(API_TABAN + yol, secenekler);
  } catch {
    throw new ApiHatasi("Sunucuya ulaşılamadı. Sunucunun çalıştığından emin olup sayfayı yenileyin.", 0);
  }
  if (yanit.status === 204) return null;
  const tur = yanit.headers.get("Content-Type") || "";
  const govde = tur.includes("application/json") ? await yanit.json() : await yanit.text();
  if (!yanit.ok) {
    const mesaj = (govde && govde.hata) || `İstek başarısız oldu (HTTP ${yanit.status}).`;
    throw new ApiHatasi(mesaj, yanit.status);
  }
  return govde;
}

export const api = {
  saglik: () => istek("/api/saglik"),
  raporlar: () => istek("/api/raporlar"),
  rapor: (id) => istek(`/api/raporlar/${encodeURIComponent(id)}`),
  raporSil: (id) => istek(`/api/raporlar/${encodeURIComponent(id)}`, { method: "DELETE" }),
  tespit: (form) => istek("/api/tespit", { method: "POST", body: form }),
  oncelik: (birlestirmeM) => istek(`/api/oncelik?birlestirme_m=${birlestirmeM}`),
  oncelikCsvUrl: (birlestirmeM) => `${API_TABAN}/api/oncelik.csv?birlestirme_m=${birlestirmeM}`,
  url: (yol) => (yol && yol.startsWith("/") ? API_TABAN + yol : yol),
};

// --- Biçimlendirme ------------------------------------------------------------------

const tarihBicimi = new Intl.DateTimeFormat("tr-TR", { dateStyle: "medium", timeStyle: "short" });
const gunBicimi = new Intl.DateTimeFormat("tr-TR", { weekday: "long", day: "numeric", month: "long" });

export const tarih = (iso) => (iso ? tarihBicimi.format(new Date(iso)) : "—");
export const sayi = (n, basamak = 1) =>
  n == null ? "—" : new Intl.NumberFormat("tr-TR", { maximumFractionDigits: basamak }).format(n);
export const yuzde = (n) =>
  n == null ? "—" : `%${new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 0 }).format(n * 100)}`;
export const koordinat = (k) =>
  k ? `${k.enlem.toFixed(5)}, ${k.boylam.toFixed(5)}` : "Konum yok";

export function gecenSure(iso) {
  if (!iso) return "—";
  const dk = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (dk < 1) return "az önce";
  if (dk < 60) return `${dk} dk önce`;
  const sa = Math.round(dk / 60);
  if (sa < 24) return `${sa} sa önce`;
  const gun = Math.round(sa / 24);
  return gun < 30 ? `${gun} gün önce` : tarih(iso);
}

// --- Güvenli HTML şablonu -----------------------------------------------------------

/** Kaçışlanmış (güvenli) HTML parçası; `innerHTML`'e doğrudan atanabilir. */
class GuvenliHtml {
  constructor(metin) { this.metin = metin; }
  toString() { return this.metin; }
}

/**
 * Etiketli şablon: değişkenleri HTML'e kaçışlayarak yerleştirir.
 * İç içe `html` şablonları ve `ham()` ile sarılanlar tekrar kaçışlanmaz.
 */
export function html(parcalar, ...degerler) {
  return new GuvenliHtml(
    parcalar.reduce((sonuc, parca, i) => sonuc + yerlestir(degerler[i - 1]) + parca)
  );
}
export const ham = (metin) => new GuvenliHtml(String(metin));
function yerlestir(deger) {
  if (deger == null || deger === false) return "";
  if (deger instanceof GuvenliHtml) return deger.metin;
  if (Array.isArray(deger)) return deger.map(yerlestir).join("");
  return String(deger)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

export const $ = (secici, kok = document) => kok.querySelector(secici);
export const $$ = (secici, kok = document) => [...kok.querySelectorAll(secici)];

// --- Bileşenler ---------------------------------------------------------------------

/** Tabler ikonu (static/img/ikonlar.svg içindeki sembol). */
export const ikon = (ad, sinif = "") =>
  ham(`<svg class="ikon ${sinif}" aria-hidden="true"><use href="${IKONLAR}#${ad}"/></svg>`);

export function siddetRozeti(siddet) {
  if (!siddet) return ham('<span class="rozet">Hasar yok</span>');
  const s = SIDDETLER[siddet];
  return html`<span class="rozet siddet-${siddet}">${s ? s.ad : siddet}</span>`;
}

export function oncelikRozeti(kod) {
  const o = ONCELIKLER[kod] || { ad: kod };
  return html`<span class="rozet oncelik-${kod}">${o.ad}</span>`;
}

export function turEtiketi(kod, sayisi) {
  const t = TURLER[kod] || { ad: kod, renk: "#8a91a2" };
  return html`<span class="tur" style="--renk:${t.renk}"><i></i>${t.ad}${sayisi > 1 ? html` <span class="soluk">×${sayisi}</span>` : ""}</span>`;
}

export function puanCubugu(puan, renk) {
  const genislik = Math.max(0, Math.min(100, puan || 0));
  return html`<span class="puan" style="--renk:${renk}"><b>${sayi(puan)}</b><span class="cubuk"><span class="dolgu" style="width:${genislik}%"></span></span></span>`;
}

export function hataGoster(kap, hata) {
  kap.innerHTML = String(html`<div class="bildirim hata" role="alert">${ikon("alert-circle")}<div>${hata.message || hata}</div></div>`);
}

/** Tarayıcı `confirm()` yerine sayfa içi onay penceresi. */
export function onayIste({ baslik, metin, onay = "Onayla", tehlike = false }) {
  return new Promise((coz) => {
    const pencere = document.createElement("dialog");
    pencere.className = "modal";
    pencere.innerHTML = String(html`
      <div class="modal-govde">
        <span class="kpi-ikon ${tehlike ? "tehlike" : ""}">${ikon(tehlike ? "trash" : "info-circle")}</span>
        <div><h2>${baslik}</h2><p>${metin}</p></div>
      </div>
      <div class="modal-alt">
        <button class="dugme" value="iptal">Vazgeç</button>
        <button class="dugme ${tehlike ? "tehlike dolu" : "ana"}" value="onay">${onay}</button>
      </div>`);
    document.body.append(pencere);
    pencere.addEventListener("click", (e) => {
      const dugme = e.target.closest("button");
      if (dugme) pencere.close(dugme.value);
      else if (e.target === pencere) pencere.close("iptal");
    });
    pencere.addEventListener("close", () => {
      coz(pencere.returnValue === "onay");
      pencere.remove();
    });
    pencere.showModal();
    pencere.querySelector('[value="iptal"]').focus();
  });
}

// --- Harita ------------------------------------------------------------------------

export const VARSAYILAN_MERKEZ = [39.925, 32.855]; // Ankara

export function altlikEkle(harita) {
  window.L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
}).addTo(harita);
}

/** Leaflet CDN'den yüklenemezse (çevrimdışı) haritanın yerine bilgi gösterir. */
export function leafletVarMi(kap) {
  if (window.L) return true;
  if (kap) {
    kap.innerHTML = String(html`<div class="bos"><span class="bos-ikon">${ikon("map")}</span><strong>Harita yüklenemedi</strong><p>Harita için internet bağlantısı gerekiyor.</p></div>`);
  }
  return false;
}

// --- Kabuk --------------------------------------------------------------------------

function menuyuKur() {
  const ac = $("[data-menu-ac]");
  const kapat = () => {
    document.body.classList.remove("menu-acik");
    ac?.setAttribute("aria-expanded", "false");
  };
  ac?.addEventListener("click", () => {
    const acik = document.body.classList.toggle("menu-acik");
    ac.setAttribute("aria-expanded", String(acik));
  });
  $("[data-menu-kapat]")?.addEventListener("click", kapat);
  document.addEventListener("keydown", (e) => e.key === "Escape" && kapat());
  const bugun = $("#bugun");
  if (bugun) bugun.textContent = gunBicimi.format(new Date());
}

/** Yan menüdeki model durumunu günceller; sağlık yanıtını döner. */
export async function baglantiyiKontrolEt() {
  const kutu = $("#model-durumu");
  const yaz = (durum, baslik, alt) => {
    if (!kutu) return;
    kutu.dataset.durum = durum;
    kutu.querySelector("b").textContent = baslik;
    kutu.querySelector("span:not(.nokta)").textContent = alt;
  };
  try {
    const durum = await api.saglik();
    const hazir = durum.yontemler.includes("yolo");
    yaz(hazir ? "ok" : "hata", hazir ? "Model hazır" : "Model yüklü değil",
        hazir ? "YOLOv8s · RDD2022" : "Görüntü işlenemez");
    return durum;
  } catch (hata) {
    yaz("hata", "Sunucuya ulaşılamıyor", "Bağlantıyı kontrol edin");
    throw hata;
  }
}

menuyuKur();
