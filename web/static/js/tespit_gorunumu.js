// İşaretli görüntü + tespit tablosu. Rapor detayı ve yükleme sonuçlarında ortak kullanılır.
import { $, $$, SIDDETLER, TURLER, api, ham, html, puanCubugu, sayi, siddetRozeti, yuzde } from "./ortak.js";
import { KutuCizici, goruntuYukle } from "./kutular.js";

let sayac = 0;

/**
 * @param {HTMLElement} kap  İçine çizilecek eleman
 * @param {object} rapor     RaporDetay
 * @returns {Promise<KutuCizici|null>}
 */
export async function tespitGorunumu(kap, rapor) {
  const no = ++sayac;
  const satirlar = rapor.tespitler.map((t, i) => {
    const tur = TURLER[t.tur] || { ad: t.tur, renk: "#999" };
    const k = t.kutu;
    return html`
      <tr data-indeks="${i}" tabindex="0">
        <td><span class="tur-etiket" style="--renk:${tur.renk}">${tur.ad}</span> <span class="kod">${t.tur}</span></td>
        <td>${siddetRozeti(t.siddet)}</td>
        <td>${puanCubugu(t.puan, (SIDDETLER[t.siddet] || {}).renk)}</td>
        <td class="sayi">${yuzde(t.guven)}</td>
        <td class="sayi kod">${sayi(k.genislik, 0)}×${sayi(k.yukseklik, 0)} px</td>
      </tr>`;
  });

  kap.innerHTML = html`
    <div class="kart">
      <div class="kart-baslik">
        <h2>Görüntü</h2>
        <div class="goruntu-arac">
          <label><input type="checkbox" data-ayar="kutular" checked> Kutular</label>
          <label><input type="checkbox" data-ayar="etiketler" checked> Etiketler</label>
          <label for="renk-${no}">Renk</label>
          <select id="renk-${no}" class="girdi" data-ayar="renk" style="height:30px;width:auto;padding:0 6px;font-size:13px">
            <option value="tur">Hasar türü</option>
            <option value="siddet">Şiddet</option>
          </select>
        </div>
      </div>
      <div class="kart-ic">
        <div class="goruntu-kap"><canvas></canvas></div>
      </div>
    </div>
    <div class="kart" style="margin-top:18px">
      <div class="kart-baslik"><h2>Tespitler</h2><span class="kod">${rapor.tespitler.length} adet</span></div>
      ${rapor.tespitler.length
        ? html`<div class="tablo-kap"><table class="tablo">
            <thead><tr><th>Tür</th><th>Şiddet</th><th>Puan</th><th class="sayi">Güven</th><th class="sayi">Boyut</th></tr></thead>
            <tbody>${ham(satirlar.join(""))}</tbody>
          </table></div>`
        : html`<div class="bos"><strong>Hasar tespit edilmedi</strong>Bu görüntüde işaretlenecek bir şey bulunamadı.</div>`}
    </div>`;

  const tuval = $("canvas", kap);
  let cizici = null;
  try {
    const img = await goruntuYukle(api.url(rapor.goruntu_url));
    cizici = new KutuCizici(tuval, img, rapor.tespitler);
  } catch (hata) {
    $(".goruntu-kap", kap).outerHTML = html`<div class="bildirim hata">${hata.message}</div>`;
    return null;
  }

  $$("[data-ayar]", kap).forEach((el) =>
    el.addEventListener("change", () => {
      if (el.dataset.ayar === "renk") cizici.renklendirme = el.value;
      else cizici[el.dataset.ayar] = el.checked;
      cizici.ciz();
    })
  );

  const satirlarEl = $$("tbody tr", kap);
  const isaretle = (i) => {
    cizici.vurgula(i);
    satirlarEl.forEach((tr) => tr.classList.toggle("etkin", Number(tr.dataset.indeks) === i));
  };
  satirlarEl.forEach((tr) => {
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
