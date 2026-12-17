// İşaretli görüntü + tespit tablosu. Rapor detayı ve yükleme sonuçlarında ortak kullanılır.
import { $, $$, SIDDETLER, api, html, ikon, puanCubugu, sayi, siddetRozeti, turEtiketi, yuzde } from "./ortak.js";
import { KutuCizici, goruntuYukle } from "./kutular.js";

let sayac = 0;

/**
 * @param {HTMLElement} kap  İçine çizilecek eleman
 * @param {object} rapor     RaporDetay
 * @param {object} [secenek] { baslik: kart başlığına eklenecek HTML }
 * @returns {Promise<KutuCizici|null>}
 */
export async function tespitGorunumu(kap, rapor, secenek = {}) {
  const no = ++sayac;
  const satirlar = rapor.tespitler.map((t, i) => {
    const k = t.kutu;
    return html`
      <tr data-indeks="${i}" tabindex="0">
        <td>${turEtiketi(t.tur)} <span class="soluk">${t.tur}</span></td>
        <td>${siddetRozeti(t.siddet)}</td>
        <td>${puanCubugu(t.puan, (SIDDETLER[t.siddet] || {}).renk)}</td>
        <td class="sayi">${yuzde(t.guven)}</td>
        <td class="sayi ikincil gizle-mobil">${sayi(k.genislik, 0)} × ${sayi(k.yukseklik, 0)}</td>
      </tr>`;
  });

  kap.innerHTML = String(html`
    <div class="yigin">
      <div class="kart">
        <div class="kart-ust">
          ${secenek.baslik || html`<h2>Görüntü</h2>`}
          <div class="arac-grubu">
            <label class="onay-kutusu"><input type="checkbox" data-ayar="kutular" checked>Kutular</label>
            <label class="onay-kutusu"><input type="checkbox" data-ayar="etiketler" checked>Etiketler</label>
            <label class="ekran-okuyucu" for="renk-${no}">Kutu rengi</label>
            <select id="renk-${no}" class="girdi" data-ayar="renk" style="height:32px;width:auto;font-size:13px">
              <option value="tur">Türe göre renk</option>
              <option value="siddet">Şiddete göre renk</option>
            </select>
          </div>
        </div>
        <div class="kart-ic"><div class="goruntu-kap"><canvas></canvas></div></div>
      </div>
      <div class="kart">
        <div class="kart-ust"><h2>Tespit edilen hasarlar</h2><span class="yan">${rapor.tespitler.length} adet</span></div>
        ${rapor.tespitler.length
          ? html`<div class="tablo-kap"><table class="tablo">
              <thead><tr><th>Tür</th><th>Şiddet</th><th>Puan</th><th class="sayi">Güven</th><th class="sayi gizle-mobil">Boyut (px)</th></tr></thead>
              <tbody>${satirlar}</tbody>
            </table></div>`
          : html`<div class="bos"><span class="bos-ikon">${ikon("circle-check")}</span><strong>Hasar tespit edilmedi</strong>
              <p>Model bu görüntüde güven eşiğinin üzerinde bir hasar bulmadı. Şüpheli bir yer varsa görüntüyü daha yakından çekip yeniden yükleyin.</p></div>`}
      </div>
    </div>`);

  const tuval = $("canvas", kap);
  let cizici;
  try {
    const img = await goruntuYukle(api.url(rapor.goruntu_url));
    cizici = new KutuCizici(tuval, img, rapor.tespitler);
  } catch (hata) {
    $(".goruntu-kap", kap).outerHTML = String(html`<div class="bildirim hata">${ikon("alert-circle")}<div>${hata.message}</div></div>`);
    return null;
  }

  $$("[data-ayar]", kap).forEach((el) =>
    el.addEventListener("change", () => {
      if (el.dataset.ayar === "renk") cizici.renklendirme = el.value;
      else cizici[el.dataset.ayar] = el.checked;
      cizici.ciz();
    })
  );

  const satirEl = $$("tbody tr", kap);
  const isaretle = (i) => {
    cizici.vurgula(i);
    satirEl.forEach((tr) => tr.classList.toggle("etkin", Number(tr.dataset.indeks) === i));
  };
  satirEl.forEach((tr) => {
    const i = Number(tr.dataset.indeks);
    tr.addEventListener("mouseenter", () => isaretle(i));
    tr.addEventListener("focus", () => isaretle(i));
  });
  $("tbody", kap)?.addEventListener("mouseleave", () => isaretle(null));
  tuval.addEventListener("mousemove", (e) => {
    const i = cizici.konumdakiKutu(e);
    tuval.style.cursor = i == null ? "default" : "pointer";
    isaretle(i);
  });
  tuval.addEventListener("mouseleave", () => isaretle(null));
  return cizici;
}
