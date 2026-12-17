// Görüntüyü <canvas> üzerine çizip tespit kutularını ve Türkçe etiketleri yerleştirir.
import { SIDDETLER, TURLER } from "./ortak.js";

export function goruntuYukle(url) {
  return new Promise((coz, reddet) => {
    const img = new Image();
    img.onload = () => coz(img);
    img.onerror = () => reddet(new Error("Görüntü yüklenemedi."));
    img.src = url;
  });
}

export class KutuCizici {
  /**
   * @param {HTMLCanvasElement} tuval
   * @param {HTMLImageElement} img
   * @param {Array} tespitler  API'deki tespit nesneleri (kutu: x, y, genislik, yukseklik)
   */
  constructor(tuval, img, tespitler) {
    this.tuval = tuval;
    this.img = img;
    this.tespitler = tespitler;
    this.etiketler = true;
    this.kutular = true;
    this.vurgulu = null;
    this.renklendirme = "tur"; // "tur" | "siddet"
    tuval.width = img.naturalWidth;
    tuval.height = img.naturalHeight;
    tuval.setAttribute("role", "img");
    tuval.setAttribute(
      "aria-label",
      tespitler.length
        ? `Görüntüde ${tespitler.length} hasar işaretli`
        : "Görüntüde hasar tespit edilmedi"
    );
    this.ciz();
  }

  renk(t) {
    return this.renklendirme === "siddet"
      ? (SIDDETLER[t.siddet] || {}).renk || "#999"
      : (TURLER[t.tur] || {}).renk || "#999";
  }

  ciz() {
    const c = this.tuval.getContext("2d");
    const { width: g, height: y } = this.tuval;
    c.clearRect(0, 0, g, y);
    c.drawImage(this.img, 0, 0);
    if (!this.kutular) return;

    const olcek = Math.max(g, y) / 1000;
    const kalinlik = Math.max(2, Math.round(2.5 * olcek));
    const yaziBoyu = Math.max(12, Math.round(15 * olcek));

    if (this.vurgulu != null) {
      c.fillStyle = "rgba(0,0,0,.35)";
      c.fillRect(0, 0, g, y);
      const t = this.tespitler[this.vurgulu];
      if (t) {
        const k = t.kutu;
        c.drawImage(this.img, k.x, k.y, k.genislik, k.yukseklik, k.x, k.y, k.genislik, k.yukseklik);
      }
    }

    this.tespitler.forEach((t, i) => {
      const k = t.kutu;
      const renk = this.renk(t);
      const soluk = this.vurgulu != null && this.vurgulu !== i;
      c.globalAlpha = soluk ? 0.35 : 1;
      c.lineWidth = this.vurgulu === i ? kalinlik * 1.8 : kalinlik;
      c.strokeStyle = renk;
      c.strokeRect(k.x, k.y, k.genislik, k.yukseklik);

      if (this.etiketler) {
        const yazi = `${(TURLER[t.tur] || { ad: t.tur }).ad} ${Math.round(t.guven * 100)}%`;
        c.font = `700 ${yaziBoyu}px Nunito, "Segoe UI", system-ui, sans-serif`;
        const w = c.measureText(yazi).width + yaziBoyu * 0.7;
        const h = yaziBoyu * 1.5;
        const ust = k.y - h >= 0 ? k.y - h : k.y;
        c.fillStyle = renk;
        c.fillRect(k.x - kalinlik / 2, ust, w, h);
        c.fillStyle = "#fff";
        c.textBaseline = "middle";
        c.fillText(yazi, k.x - kalinlik / 2 + yaziBoyu * 0.35, ust + h / 2 + 1);
      }
      c.globalAlpha = 1;
    });
  }

  vurgula(indeks) {
    if (this.vurgulu === indeks) return;
    this.vurgulu = indeks;
    this.ciz();
  }

  /** Tuval üzerindeki fare konumuna denk gelen en küçük kutunun indeksi. */
  konumdakiKutu(olay) {
    const r = this.tuval.getBoundingClientRect();
    const x = ((olay.clientX - r.left) / r.width) * this.tuval.width;
    const y = ((olay.clientY - r.top) / r.height) * this.tuval.height;
    let secilen = null;
    let enKucuk = Infinity;
    this.tespitler.forEach((t, i) => {
      const k = t.kutu;
      const alan = k.genislik * k.yukseklik;
      if (x >= k.x && x <= k.x + k.genislik && y >= k.y && y <= k.y + k.yukseklik && alan < enKucuk) {
        secilen = i;
        enKucuk = alan;
      }
    });
    return secilen;
  }
}
