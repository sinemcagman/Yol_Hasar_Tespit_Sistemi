// Tüm sayfaların paylaştığı sabitler, API istemcisi ve küçük yardımcılar.

const API_TABAN = (window.YOLHASAR_API || "").replace(/\/$/, "");

export const TURLER = {
  D00: { ad: "Boyuna çatlak", renk: "#1e88d8" },
  D10: { ad: "Enine çatlak", renk: "#d39c00" },
  D20: { ad: "Timsah sırtı çatlak", renk: "#b23aa6" },
  D40: { ad: "Çukur", renk: "#dd2f2f" },
};

export const SIDDETLER = {
  dusuk: { ad: "Düşük", renk: "#2f9466", derece: 0 },
  orta: { ad: "Orta", renk: "#c99a00", derece: 1 },
  yuksek: { ad: "Yüksek", renk: "#e0701c", derece: 2 },
  kritik: { ad: "Kritik", renk: "#cf3328", derece: 3 },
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
    throw new ApiHatasi("Sunucuya ulaşılamadı. Backend çalışıyor mu?", 0);
  }
  if (yanit.status === 204) return null;
  const tur = yanit.headers.get("Content-Type") || "";
  const govde = tur.includes("application/json") ? await yanit.json() : await yanit.text();
  if (!yanit.ok) {
    const mesaj = (govde && govde.hata) || `İstek başarısız (HTTP ${yanit.status})`;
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
const sayiBicimi = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 1 });

export const tarih = (iso) => (iso ? tarihBicimi.format(new Date(iso)) : "—");
export const sayi = (n, basamak = 1) =>
  n == null ? "—" : new Intl.NumberFormat("tr-TR", { maximumFractionDigits: basamak }).format(n);
export const yuzde = (n) => (n == null ? "—" : `%${sayiBicimi.format(n * 100)}`);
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

// --- DOM yardımcıları ---------------------------------------------------------------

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

export function siddetRozeti(siddet) {
  if (!siddet) return ham('<span class="rozet siddet-yok">Hasar yok</span>');
  const s = SIDDETLER[siddet];
  return ham(html`<span class="rozet siddet-${siddet}"><span class="nokta"></span>${s ? s.ad : siddet}</span>`);
}

export function turEtiketi(kod, sayisi) {
  const t = TURLER[kod] || { ad: kod, renk: "#999" };
  return ham(
    html`<span class="tur-etiket" style="--renk:${t.renk}">${t.ad}${sayisi > 1 ? ` ×${sayisi}` : ""}</span>`
  );
}

export function puanCubugu(puan, renk) {
  const genislik = Math.max(0, Math.min(100, puan || 0));
  return ham(
    html`<span class="puan-cubugu" style="--renk:${renk}"><span class="cubuk"><span class="dolgu" style="width:${genislik}%"></span></span><b>${sayi(puan)}</b></span>`
  );
}

export function hataGoster(kap, hata) {
  kap.innerHTML = html`<div class="bildirim hata" role="alert">${hata.message || hata}</div>`;
}

/** Tarayıcı `confirm()` yerine sayfa içi onay penceresi. */
export function onayIste({ baslik, metin, onay = "Onayla", tehlike = false }) {
  return new Promise((coz) => {
    const pencere = document.createElement("dialog");
    pencere.className = "modal";
    pencere.innerHTML = html`
      <div class="kart-ic"><h2>${baslik}</h2><p>${metin}</p></div>
      <div class="modal-alt">
        <button class="dugme" value="iptal">Vazgeç</button>
        <button class="dugme ${tehlike ? "tehlike dolu" : "ana"}" value="onay">${onay}</button>
      </div>`;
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
  window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(harita);
}

/** Leaflet CDN'den yüklenemezse (çevrimdışı) haritayı gizleyip bilgi verir. */
export function leafletVarMi(kap) {
  if (window.L) return true;
  if (kap) {
    kap.innerHTML =
      '<div class="bos"><strong>Harita yüklenemedi</strong>İnternet bağlantısı gerekiyor (Leaflet / OpenStreetMap).</div>';
  }
  return false;
}

// --- Üst çubuk ---------------------------------------------------------------------

export async function baglantiyiKontrolEt() {
  const gosterge = $(".baglanti-durumu");
  try {
    const durum = await api.saglik();
    if (gosterge) {
      const hazir = durum.yontemler.includes("yolo");
      gosterge.dataset.durum = hazir ? "ok" : "hata";
      gosterge.querySelector("span").textContent = hazir ? "Bağlı · model hazır" : "Bağlı · model yok";
    }
    return durum;
  } catch (hata) {
    if (gosterge) {
      gosterge.dataset.durum = "hata";
      gosterge.querySelector("span").textContent = "Bağlantı yok";
    }
    throw hata;
  }
}
