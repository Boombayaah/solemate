function cartItems() {
  try { return JSON.parse(localStorage.getItem("sm_cart") || "[]"); }
  catch (_) { return []; }
}
function saveCart(items) {
  localStorage.setItem("sm_cart", JSON.stringify(items));
  const count = items.reduce((sum, item) => sum + Number(item.quantity || 0), 0);
  const badge = document.querySelector("#mini-cart-count");
  if (badge) badge.textContent = `${count} produk`;
  if (typeof updateCartBadge === "function") updateCartBadge();
}

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("img[data-fallback]").forEach((image) => {
    image.addEventListener(
      "error",
      () => {
        image.src = image.dataset.fallback;
      },
      { once: true },
    );
  });
  const page = document.body.dataset.page;
  if (page === "public-catalog") initCatalog();
  if (page === "public-prediction") initPrediction();
  if (page === "public-contact") initContact();
  const saved = cartItems();
  saveCart(saved);
});

function initCatalog() {
  const search = document.querySelector("#catalog-search");
  const category = document.querySelector("#catalog-category");
  const price = document.querySelector("#catalog-price");
  const emptyState = document.querySelector("#catalog-empty-state");
  const cards = [...document.querySelectorAll(".product-card")];
  const requestedCategory = new URLSearchParams(window.location.search).get("category");
  if (["sport", "casual", "formal"].includes(requestedCategory)) {
    category.value = requestedCategory;
  }
  function render() {
    const q = search.value.trim().toLowerCase();
    let visibleCount = 0;
    cards.forEach((card) => {
      const matchCategory = category.value === "all" || card.dataset.category === category.value;
      const value = Number(card.dataset.price);
      let matchPrice = price.value === "all";
      if (price.value === "500") matchPrice = value < 500000;
      if (price.value === "1000") matchPrice = value >= 500000 && value <= 1000000;
      if (price.value === "above") matchPrice = value > 1000000;
      const visible = matchCategory && matchPrice && card.dataset.search.includes(q);
      card.classList.toggle("hidden", !visible);
      if (visible) visibleCount += 1;
    });
    emptyState.classList.toggle("hidden", visibleCount > 0);
  }
  [search, category, price].forEach((control) => control.addEventListener("input", render));
  render();
  document.querySelectorAll(".add-cart").forEach((button) => {
    button.addEventListener("click", () => {
      const id = Number(button.dataset.id);
      const cart = cartItems();
      const existing = cart.find((item) => item.product_id === id);
      if (existing) existing.quantity = Math.min(20, existing.quantity + 1);
      else cart.push({ product_id: id, quantity: 1 });
      saveCart(cart);
      if (typeof msg === "function") msg(`${button.dataset.name} ditambahkan ke keranjang.`);
    });
  });
}

async function initPrediction() {
  const form = document.querySelector("#prediction-form");
  const result = document.querySelector("#prediction-result");
  const search = document.querySelector("#history-search");
  const body = document.querySelector("#history-body");
  let history = [];

  async function loadHistory() {
    try {
      history = await api("/api/prediksi");
      renderHistory();
    } catch (err) {
      body.replaceChildren(el("tr", {}, el("td", { colspan: "9", class: "muted" }, err.message)));
    }
  }

  function renderHistory() {
    const q = search.value.trim().toLowerCase();
    const rows = history.filter((row) => JSON.stringify(row).toLowerCase().includes(q));
    if (!rows.length) {
      body.replaceChildren(el("tr", {}, el("td", { colspan: "9", class: "muted" }, "Tidak ada riwayat yang cocok.")));
      return;
    }
    body.replaceChildren(...rows.map((row) => el("tr", {}, [
      el("td", {}, new Date(row.created_at).toLocaleString("id-ID")),
      el("td", {}, row.umur),
      el("td", {}, row.jenis_kelamin),
      el("td", {}, `${row.panjang_kaki} cm`),
      el("td", {}, row.aktivitas),
      el("td", {}, row.ukuran_prediksi),
      el("td", {}, row.kategori_prediksi === "sport" ? "Olahraga" : "Kasual"),
      el("td", {}, `${(row.tingkat_keyakinan * 100).toFixed(1)}%`),
      el("td", {}, el("button", { type: "button", class: "danger btn-sm", onclick: async () => {
        await api(`/api/prediksi/${row.id}`, { method: "DELETE" });
        await loadHistory();
      } }, "Hapus")),
    ])));
  }

  search.addEventListener("input", renderHistory);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = Object.fromEntries(new FormData(form).entries());
    payload.umur = Number(payload.umur);
    payload.panjang_kaki = Number(payload.panjang_kaki);
    payload.anggaran = Number(payload.anggaran);
    try {
      const row = await api("/api/prediksi", { method: "POST", body: payload });
      const label = row.kategori_prediksi === "sport" ? "Olahraga" : "Kasual";
      result.replaceChildren(
        el("p", { class: "eyebrow" }, "Hasil Prediksi"),
        el("h2", {}, `Ukuran ${row.ukuran_prediksi}`),
        el("p", {}, `Jenis sepatu yang direkomendasikan: ${label}`),
        el("p", {}, `Tingkat keyakinan: ${(row.tingkat_keyakinan * 100).toFixed(1)}%`),
        el("p", { class: "muted" }, "Hasil telah disimpan ke riwayat prediksi."),
      );
      await loadHistory();
    } catch (err) {
      if (typeof msg === "function") msg(err.message);
    }
  });
  await loadHistory();
}

function initContact() {
  const form = document.querySelector("#contact-form");
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(form).entries());
    const subject = encodeURIComponent(`Pesan layanan pelanggan dari ${values.nama}`);
    const body = encodeURIComponent(
      `Nama: ${values.nama}\nAlamat surel: ${values.email}\n\nPesan:\n${values.pesan}`,
    );
    window.location.href = `mailto:solemateofficial@gmail.com?subject=${subject}&body=${body}`;
    if (typeof msg === "function") {
      msg("Draf pesan telah disiapkan. Silakan kirim melalui aplikasi surel Anda.");
    }
  });
}
