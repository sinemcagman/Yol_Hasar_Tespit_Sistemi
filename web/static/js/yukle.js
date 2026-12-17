// Görüntü yükleme: dosya seçimi, yöntem ve konum ayarı, sırayla tespit ve sonuçlar.
import {
  $, $$, VARSAYILAN_MERKEZ, altlikEkle, api, baglantiyiKontrolEt, hataGoster, html,
  koordinat, leafletVarMi, sayi, siddetRozeti,
} from "./ortak.js";
import { tespitGorunumu } from "./tespit_gorunumu.js";

const AZAMI_BOYUT = 20 * 1024 * 1024;
const IZINLI = ["image/jpeg", "image/png", "image/webp"];

const durum = {
  dosyalar: [], // { dosya, onizleme, durum: "bekliyor"|"isleniyor"|"tamam"|"hata", mesaj }
  konum: null, // { enlem, boylam } — harita veya cihaz modunda
  calisiyor: false,
};
let konumHaritasi = null;
let konumIsareti = null;

// --- Dosya seçimi -----------------------------------------------------------------

function dosyaEkle(liste) {
  for (const dosya of liste) {
    let mesaj = null;
    if (!IZINLI.includes(dosya.type)) mesaj = "Desteklenmeyen biçim";
    else if (dosya.size > AZAMI_BOYUT) mesaj = "20 MB'tan büyük";
    durum.dosyalar.push({
      dosya,
      onizleme: mesaj ? null : URL.createObjectURL(dosya),
      durum: mesaj ? "hata" : "bekliyor",
      mesaj,
    });
  }
  dosyalariCiz();
}

const DURUM_YAZISI = { bekliyor: "Bekliyor", isleniyor: "İşleniyor…", tamam: "Tamamlandı", hata: "Hata" };

function dosyalariCiz() {
  $("#secili").innerHTML = durum.dosyalar
    .map((d, i) => html`
      <li>
        ${d.onizleme ? html`<img src="${d.onizleme}" alt="">` : html`<span></span>`}
        <div style="min-width:0">
          <div class="ad" title="${d.dosya.name}">${d.dosya.name}</div>
          <div class="durum ${d.durum}">${d.durum === "isleniyor" ? html`<span class="yukleniyor" style="width:11px;height:11px"></span> ` : ""}${d.mesaj || DURUM_YAZISI[d.durum]}</div>
        </div>
        ${durum.calisiyor ? "" : html`<button class="dugme kucuk" type="button" data-kaldir="${i}" aria-label="${d.dosya.name} dosyasını kaldır">✕</button>`}
      </li>`)
    .join("");
  $("#gonder").disabled = durum.calisiyor || !durum.dosyalar.some((d) => d.durum === "bekliyor");
  const bekleyen = durum.dosyalar.filter((d) => d.durum === "bekliyor").length;
  $("#gonder").textContent = durum.calisiyor
    ? "İşleniyor…"
    : bekleyen > 1 ? `${bekleyen} görüntüde tespit et` : "Tespit et";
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

// --- Yöntem ve konum ---------------------------------------------------------------

async function yontemleriAyarla() {
  try {
    const { yontemler } = await baglantiyiKontrolEt();
    for (const girdi of $$('input[name="yontem"]')) {
      girdi.disabled = !yontemler.includes(girdi.value);
    }
    const secili = $('input[name="yontem"]:checked');
    if (secili.disabled) {
      $(`input[name="yontem"][value="${yontemler[0]}"]`).checked = true;
    }
    if (!yontemler.includes("yolo")) {
      $("#yontem-ipucu").textContent =
        "YOLO modeli bu sunucuda yüklü değil; şimdilik klasik görüntü işleme kullanılacak.";
    }
  } catch {
    $("#form-durumu").innerHTML =
      '<div class="bildirim hata">Sunucuya ulaşılamadı. Backend çalışıyor mu?</div>';
  }
}

function konumYaz() {
  $("#konum-bilgi").textContent = durum.konum
    ? `Seçilen konum: ${koordinat(durum.konum)} — değiştirmek için başka bir noktaya tıklayın.`
    : "Hasarın olduğu noktaya tıklayın.";
}

function isaretKoy(enlem, boylam, yakinlas = false) {
  durum.konum = { enlem, boylam };
  if (konumHaritasi) {
    const L = window.L;
    if (konumIsareti) konumIsareti.setLatLng([enlem, boylam]);
    else konumIsareti = L.marker([enlem, boylam]).addTo(konumHaritasi);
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
    ipucu.textContent = "Telefonla çekilen fotoğraflarda GPS bilgisi genellikle bulunur. Yoksa rapor konumsuz kaydedilir.";
    return;
  }
  konumHaritasiniKur();
  setTimeout(() => konumHaritasi && konumHaritasi.invalidateSize(), 0);
  ipucu.textContent = "Seçilen konum, bu gönderimdeki tüm görüntülere uygulanır ve EXIF GPS'in yerine geçer.";
  konumYaz();
  if (mod === "cihaz") {
    if (!navigator.geolocation) {
      $("#konum-bilgi").textContent = "Tarayıcınız konum paylaşımını desteklemiyor; haritadan seçin.";
      return;
    }
    $("#konum-bilgi").textContent = "Konumunuz alınıyor…";
    navigator.geolocation.getCurrentPosition(
      (p) => isaretKoy(p.coords.latitude, p.coords.longitude, true),
      () => { $("#konum-bilgi").textContent = "Konum alınamadı (izin verilmedi). Haritadan seçebilirsiniz."; },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  }
}

// --- Gönderim -------------------------------------------------------------------

async function sonucuGoster(rapor) {
  $("#bos-sonuc")?.remove();
  const bolum = document.createElement("article");
  bolum.innerHTML = html`
    <div class="sayfa-baslik" style="margin-bottom:10px">
      <div><h2>${rapor.dosya_adi}</h2>
        <div class="sonuc-ozet" style="margin-top:6px">
          ${siddetRozeti(rapor.en_yuksek_siddet)}
          <span>${rapor.tespit_sayisi} tespit</span>
          ${rapor.en_yuksek_puan != null ? html`<span>En yüksek puan <b>${sayi(rapor.en_yuksek_puan)}</b></span>` : ""}
          <span class="kod">${rapor.konum ? koordinat(rapor.konum) : "konum yok"}</span>
        </div>
      </div>
      <a class="dugme" href="rapor.html?id=${rapor.id}">Rapor sayfası →</a>
    </div>
    <div class="gorunum"></div>`;
  $("#sonuclar").prepend(bolum);
  await tespitGorunumu($(".gorunum", bolum), rapor);
}

async function gonder(e) {
  e.preventDefault();
  const mod = $('input[name="konum"]:checked').value;
  if (mod !== "exif" && !durum.konum) {
    $("#form-durumu").innerHTML = '<div class="bildirim hata">Önce haritadan bir konum seçin ya da “Fotoğraftan (EXIF)” seçeneğine dönün.</div>';
    return;
  }
  $("#form-durumu").innerHTML = "";
  durum.calisiyor = true;
  const yontem = $('input[name="yontem"]:checked').value;
  let basarili = 0;
  for (const oge of durum.dosyalar.filter((d) => d.durum === "bekliyor")) {
    oge.durum = "isleniyor";
    dosyalariCiz();
    const form = new FormData();
    form.append("dosya", oge.dosya, oge.dosya.name);
    form.append("yontem", yontem);
    if (mod !== "exif" && durum.konum) {
      form.append("enlem", durum.konum.enlem.toFixed(6));
      form.append("boylam", durum.konum.boylam.toFixed(6));
    }
    try {
      const rapor = await api.tespit(form);
      oge.durum = "tamam";
      oge.mesaj = `${rapor.tespit_sayisi} tespit`;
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
    $("#form-durumu").innerHTML = html`<div class="bildirim basari">${basarili} görüntü işlendi ve kaydedildi. <a href="index.html">Haritada gör →</a></div>`;
  } else if (durum.dosyalar.some((d) => d.durum === "hata")) {
    hataGoster($("#form-durumu"), new Error("Görüntüler işlenemedi; ayrıntı dosya listesinde."));
  }
}

function baslat() {
  dosyaOlaylari();
  dosyalariCiz();
  yontemleriAyarla();
  $$('input[name="konum"]').forEach((g) => g.addEventListener("change", () => konumModu(g.value)));
  $("#form").addEventListener("submit", gonder);
}

baslat();
