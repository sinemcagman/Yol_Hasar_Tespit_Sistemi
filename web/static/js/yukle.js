// Görüntü yükleme: dosya seçimi, konum ayarı, sırayla tespit ve sonuçlar.
import {
  $, $$, VARSAYILAN_MERKEZ, altlikEkle, api, baglantiyiKontrolEt, hataGoster, html, ikon,
  koordinat, leafletVarMi, sayi, siddetRozeti,
} from "./ortak.js";
import { tespitGorunumu } from "./tespit_gorunumu.js";

const AZAMI_BOYUT = 20 * 1024 * 1024;
const IZINLI = ["image/jpeg", "image/png", "image/webp"];

const durum = {
  dosyalar: [], // { dosya, onizleme, durum: "bekliyor"|"isleniyor"|"tamam"|"hata", mesaj }
  konum: null, // { enlem, boylam } — harita veya cihaz modunda
  calisiyor: false,
  modelHazir: true,
};
let konumHaritasi = null;
let konumIsareti = null;

// --- Dosya seçimi -----------------------------------------------------------------

function dosyaEkle(liste) {
  for (const dosya of liste) {
    let mesaj = null;
    if (!IZINLI.includes(dosya.type)) mesaj = "Yalnızca JPEG, PNG veya WebP";
    else if (dosya.size > AZAMI_BOYUT) mesaj = "20 MB sınırını aşıyor";
    durum.dosyalar.push({
      dosya,
      onizleme: mesaj ? null : URL.createObjectURL(dosya),
      durum: mesaj ? "hata" : "bekliyor",
      mesaj,
    });
  }
  dosyalariCiz();
}

const DURUM = {
  bekliyor: { yazi: "Sırada", ikon: "clock" },
  isleniyor: { yazi: "İşleniyor", ikon: null },
  tamam: { yazi: "Tamamlandı", ikon: "circle-check" },
  hata: { yazi: "İşlenemedi", ikon: "alert-circle" },
};

function boyut(bayt) {
  return bayt > 1024 * 1024 ? `${sayi(bayt / 1024 / 1024)} MB` : `${Math.round(bayt / 1024)} KB`;
}

function dosyalariCiz() {
  $("#secili").innerHTML = String(html`${durum.dosyalar.map((d, i) => {
    const dd = DURUM[d.durum];
    return html`
      <li>
        ${d.onizleme ? html`<img src="${d.onizleme}" alt="">` : html`<span class="bos-kucuk"></span>`}
        <div style="min-width:0">
          <div class="ad" title="${d.dosya.name}">${d.dosya.name}</div>
          <div class="durum ${d.durum}">
            ${d.durum === "isleniyor" ? html`<span class="yukleniyor" style="width:12px;height:12px"></span>` : ikon(dd.ikon)}
            ${d.mesaj || dd.yazi}${d.durum === "bekliyor" ? html` · ${boyut(d.dosya.size)}` : ""}
          </div>
        </div>
        ${durum.calisiyor || d.durum === "tamam" ? html`<span></span>` : html`
          <button class="dugme hayalet kucuk ikonlu" type="button" data-kaldir="${i}"
                  aria-label="${d.dosya.name} dosyasını listeden çıkar">${ikon("x")}</button>`}
      </li>`;
  })}`);

  const bekleyen = durum.dosyalar.filter((d) => d.durum === "bekliyor").length;
  const dugme = $("#gonder");
  dugme.disabled = durum.calisiyor || !durum.modelHazir || !bekleyen;
  dugme.innerHTML = String(durum.calisiyor
    ? html`<span class="yukleniyor"></span><span>Görüntüler işleniyor</span>`
    : html`${ikon("photo-up")}<span>${bekleyen > 1 ? `${bekleyen} görüntüde tespit et` : "Tespit et"}</span>`);
}

function dosyaOlaylari() {
  const alan = $("#birakma");
  const girdi = $("#dosya");
  alan.addEventListener("click", () => girdi.click());
  alan.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); girdi.click(); }
  });
  girdi.addEventListener("change", () => { dosyaEkle(girdi.files); girdi.value = ""; });
  ["dragenter", "dragover"].forEach((t) =>
    alan.addEventListener(t, (e) => { e.preventDefault(); alan.classList.add("uzerinde"); }));
  ["dragleave", "drop"].forEach((t) =>
    alan.addEventListener(t, (e) => { e.preventDefault(); alan.classList.remove("uzerinde"); }));
  alan.addEventListener("drop", (e) => dosyaEkle(e.dataTransfer.files));
  $("#secili").addEventListener("click", (e) => {
    const dugme = e.target.closest("[data-kaldir]");
    if (!dugme) return;
    const [kaldirilan] = durum.dosyalar.splice(Number(dugme.dataset.kaldir), 1);
    if (kaldirilan.onizleme) URL.revokeObjectURL(kaldirilan.onizleme);
    dosyalariCiz();
  });
}

// --- Model ve konum ---------------------------------------------------------------

function formDurumu(tur, icerik) {
  const ikonAdi = { hata: "alert-circle", basari: "circle-check", bilgi: "info-circle" }[tur];
  $("#form-durumu").innerHTML = String(html`<div class="bildirim ${tur}" role="${tur === "hata" ? "alert" : "status"}">${ikon(ikonAdi)}<div>${icerik}</div></div>`);
}

async function modeliKontrolEt() {
  try {
    const { yontemler } = await baglantiyiKontrolEt();
    durum.modelHazir = yontemler.includes("yolo");
    if (!durum.modelHazir) {
      formDurumu("hata", html`Tespit modeli sunucuda yüklü değil, görüntü işlenemez. Kurulum: <code>pip install -e .[ml]</code>`);
    }
  } catch {
    durum.modelHazir = false;
    formDurumu("hata", "Sunucuya ulaşılamadı. Sunucunun çalıştığından emin olup sayfayı yenileyin.");
  }
  dosyalariCiz();
}

function konumYaz() {
  $("#konum-bilgi").textContent = durum.konum
    ? `Seçilen nokta: ${koordinat(durum.konum)}. Değiştirmek için haritada başka bir yere tıklayın.`
    : "Hasarın olduğu noktaya tıklayın.";
}

function isaretKoy(enlem, boylam, yakinlas = false) {
  durum.konum = { enlem, boylam };
  if (konumHaritasi) {
    const L = window.L;
    if (konumIsareti) konumIsareti.setLatLng([enlem, boylam]);
    else {
      konumIsareti = L.circleMarker([enlem, boylam], {
        radius: 9, color: "#fff", weight: 3, fillColor: "#3166e0", fillOpacity: 1,
      }).addTo(konumHaritasi);
    }
    if (yakinlas) konumHaritasi.setView([enlem, boylam], 17);
  }
  konumYaz();
}

function konumHaritasiniKur() {
  if (konumHaritasi || !leafletVarMi($("#konum-haritasi"))) return;
  const L = window.L;
  konumHaritasi = L.map("konum-haritasi").setView(VARSAYILAN_MERKEZ, 13);
  altlikEkle(konumHaritasi);
  konumHaritasi.on("click", (e) => isaretKoy(e.latlng.lat, e.latlng.lng));
}

function konumModu(mod) {
  const secici = $("#konum-secici");
  const ipucu = $("#konum-ipucu");
  durum.konum = null;
  if (konumIsareti) { konumIsareti.remove(); konumIsareti = null; }
  secici.classList.toggle("gizli", mod === "exif");
  if (mod === "exif") {
    ipucu.textContent = "Telefon fotoğraflarında GPS bilgisi genellikle bulunur; yoksa rapor konumsuz kaydedilir.";
    return;
  }
  konumHaritasiniKur();
  setTimeout(() => konumHaritasi && konumHaritasi.invalidateSize(), 0);
  ipucu.textContent = "Seçilen nokta bu gönderimdeki tüm görüntülere uygulanır ve fotoğraftaki GPS'in yerine geçer.";
  konumYaz();
  if (mod === "cihaz") {
    if (!navigator.geolocation) {
      $("#konum-bilgi").textContent = "Tarayıcınız konum paylaşımını desteklemiyor; haritadan seçin.";
      return;
    }
    $("#konum-bilgi").textContent = "Konumunuz alınıyor…";
    navigator.geolocation.getCurrentPosition(
      (p) => isaretKoy(p.coords.latitude, p.coords.longitude, true),
      () => { $("#konum-bilgi").textContent = "Konum izni verilmedi. Haritada noktaya tıklayarak seçebilirsiniz."; },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  }
}

// --- Gönderim -------------------------------------------------------------------

async function sonucuGoster(rapor) {
  $("#bos-sonuc")?.remove();
  const bolum = document.createElement("article");
  $("#sonuclar").prepend(bolum);
  await tespitGorunumu(bolum, rapor, {
    baslik: html`
      <div class="sonuc-baslik">
        <div>
          <h2><a href="rapor.html?id=${rapor.id}" style="color:inherit">${rapor.dosya_adi}</a></h2>
          <div class="ozet">
            ${siddetRozeti(rapor.en_yuksek_siddet)}
            ${rapor.en_yuksek_puan != null ? html`<span>En yüksek puan <b>${sayi(rapor.en_yuksek_puan)}</b></span>` : ""}
            <span>${ikon("map-pin")} ${rapor.konum ? koordinat(rapor.konum) : "Konumsuz"}</span>
          </div>
        </div>
      </div>`,
  });
}

async function gonder(e) {
  e.preventDefault();
  const mod = $('input[name="konum"]:checked').value;
  if (mod !== "exif" && !durum.konum) {
    formDurumu("hata", "Önce haritada hasarın olduğu noktaya tıklayın ya da “Fotoğraftan” seçeneğine dönün.");
    return;
  }
  $("#form-durumu").innerHTML = "";
  durum.calisiyor = true;
  let basarili = 0;
  for (const oge of durum.dosyalar.filter((d) => d.durum === "bekliyor")) {
    oge.durum = "isleniyor";
    dosyalariCiz();
    const form = new FormData();
    form.append("dosya", oge.dosya, oge.dosya.name);
    if (mod !== "exif" && durum.konum) {
      form.append("enlem", durum.konum.enlem.toFixed(6));
      form.append("boylam", durum.konum.boylam.toFixed(6));
    }
    try {
      const rapor = await api.tespit(form);
      oge.durum = "tamam";
      oge.mesaj = rapor.tespit_sayisi ? `${rapor.tespit_sayisi} hasar bulundu` : "Hasar bulunmadı";
      basarili++;
      dosyalariCiz();
      await sonucuGoster(rapor);
    } catch (hata) {
      oge.durum = "hata";
      oge.mesaj = hata.message;
    }
  }
  durum.calisiyor = false;
  dosyalariCiz();
  if (basarili) {
    formDurumu("basari", html`${basarili} görüntü işlendi ve kaydedildi. <a href="index.html">Haritada gör</a>`);
  } else if (durum.dosyalar.some((d) => d.durum === "hata")) {
    hataGoster($("#form-durumu"), new Error("Görüntüler işlenemedi; sebebi dosya listesinde yazıyor."));
  }
}

function baslat() {
  dosyaOlaylari();
  modeliKontrolEt();
  $$('input[name="konum"]').forEach((g) => g.addEventListener("change", () => konumModu(g.value)));
  $("#form").addEventListener("submit", gonder);
}

baslat();
