function addToCart(productId, quantity = 1) {
  const qty = Math.max(1, Math.min(20, Number(quantity) || 1));
  const cart = getCart();
  const existing = cart.find((x) => x.product_id === productId);
  if (existing) {
    existing.quantity = Math.min(20, existing.quantity + qty);
  } else {
    cart.push({ product_id: productId, quantity: qty });
  }
  saveCart(cart);
  msg("Produk ditambahkan ke keranjang");
}

function buildProductCard(p) {
  const qtyInput = el("input", {
    type: "number",
    min: "1",
    max: String(Math.min(20, Math.max(1, p.stock))),
    value: "1",
  });
  const addBtn = el(
    "button",
    {
      type: "button",
      class: "btn-sm",
      disabled: p.stock < 1,
      onclick: () => addToCart(p.id, qtyInput.value),
    },
    p.stock < 1 ? "Habis" : "Tambah",
  );
  const detailLink = el(
    "a",
    { href: `/products/${p.id}`, class: "btn btn-secondary btn-sm" },
    "Detail",
  );

  return el("article", { class: "product-card" }, [
    el("div", {}, [
      el("div", { class: "product-visual" }, p.category.toUpperCase()),
      el("p", { class: "eyebrow", style: "margin-top:10px;" }, p.category),
      el("h3", {}, p.name),
      el("p", { class: "muted" }, p.description || "Sepatu pilihan SoleMate"),
    ]),
    el("div", {}, [
      el("p", { class: "price" }, formatIDR(p.price)),
      el("p", { class: "muted" }, `Stok: ${p.stock}`),
      el("div", { class: "product-actions" }, [qtyInput, addBtn, detailLink]),
    ]),
  ]);
}

async function initDashboard() {
  const recEl = $("#recommendation-text");
  const featuredEl = $("#featured-products");
  const ordersEl = $("#recent-orders");
  try {
    const [rec, orders] = await Promise.all([
      api("/api/recommendations/me"),
      api("/api/orders"),
    ]);
    recEl.textContent = `Kategori prioritas Anda: ${rec.recommended_category.toUpperCase()} (confidence ${(rec.confidence * 100).toFixed(1)}%)`;
    featuredEl.replaceChildren(...rec.products.slice(0, 3).map(buildProductCard));

    if (!orders.length) {
      ordersEl.replaceChildren(el("p", { class: "muted" }, "Belum ada pesanan."));
    } else {
      ordersEl.replaceChildren(
        ...orders.slice(0, 4).map((o) =>
          el("div", { class: "review-item" }, [
            el("strong", {}, o.order_code),
            " · ",
            el("span", { class: `badge ${o.status}` }, o.status),
            " · ",
            el("span", {}, formatIDR(o.total)),
          ]),
        ),
      );
    }
  } catch (err) {
    msg(err.message);
  }
}

async function initProductsPage() {
  const grid = $("#products-grid");
  const recBanner = $("#rec-banner");
  const catFilter = $("#category-filter");
  const searchInput = $("#search-input");
  let allProducts = [];

  function render() {
    const cat = catFilter.value;
    const q = searchInput.value.trim().toLowerCase();
    const filtered = allProducts.filter((p) => {
      const okCat = cat === "all" || p.category === cat;
      const okQ =
        !q ||
        p.name.toLowerCase().includes(q) ||
        (p.description || "").toLowerCase().includes(q);
      return okCat && okQ;
    });
    if (!filtered.length) {
      grid.replaceChildren(el("p", { class: "muted" }, "Tidak ada produk yang cocok."));
      return;
    }
    grid.replaceChildren(...filtered.map(buildProductCard));
  }

  try {
    const d = await api("/api/recommendations/me");
    allProducts = d.products;
    recBanner.textContent = `Diurutkan berdasarkan rekomendasi kategori: ${d.recommended_category.toUpperCase()} (${(d.confidence * 100).toFixed(1)}%)`;
    render();
    catFilter.addEventListener("change", render);
    searchInput.addEventListener("input", render);
  } catch (err) {
    msg(err.message);
  }
}

async function initProductDetailPage(productId) {
  const detailContainer = $("#product-detail");
  const reviewsList = $("#reviews-list");
  const sentimentBox = $("#sentiment-summary");
  const reviewForm = $("#review-form");

  async function loadReviews() {
    const d = await api(`/api/products/${productId}/reviews`);
    sentimentBox.textContent = `Ringkasan ulasan (${d.summary.total}): Positif ${d.summary.positive} · Netral ${d.summary.negative ? d.summary.neutral : d.summary.neutral} · Negatif ${d.summary.negative}`;
    if (!d.reviews.length) {
      reviewsList.replaceChildren(el("p", { class: "muted" }, "Belum ada ulasan untuk produk ini."));
      return;
    }
    reviewsList.replaceChildren(
      ...d.reviews.map((r) =>
        el("div", { class: "review-item" }, [
          el("div", { style: "display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;" }, [
            el("strong", {}, `${r.name} · ${"★".repeat(r.rating)}${"☆".repeat(5 - r.rating)}`),
            el("span", { class: `badge ${r.sentiment}` }, r.sentiment),
          ]),
          el("p", { style: "margin:6px 0 0;" }, r.comment),
        ]),
      ),
    );
  }

  try {
    const p = await api(`/api/products/${productId}`);
    const qtyInput = el("input", {
      type: "number",
      min: "1",
      max: String(Math.min(20, Math.max(1, p.stock))),
      value: "1",
      style: "width:90px;margin:0;",
    });
    const addBtn = el(
      "button",
      {
        type: "button",
        disabled: p.stock < 1,
        onclick: () => addToCart(p.id, qtyInput.value),
      },
      p.stock < 1 ? "Stok Habis" : "Tambah ke Keranjang",
    );

    detailContainer.replaceChildren(
      el("div", { class: "detail-visual" }, p.category.toUpperCase()),
      el("div", {}, [
        el("p", { class: "eyebrow" }, p.category),
        el("h1", { style: "margin:4px 0 8px;font-family:Manrope;" }, p.name),
        el("p", { class: "muted" }, p.description || "Sepatu pilihan SoleMate"),
        el("p", { class: "price", style: "font-size:22px;margin:14px 0;" }, formatIDR(p.price)),
        el("p", { class: "muted" }, `Stok tersedia: ${p.stock}`),
        el("div", { style: "display:flex;gap:10px;align-items:center;margin-top:16px;" }, [
          qtyInput,
          addBtn,
        ]),
      ]),
    );
    await loadReviews();
  } catch (err) {
    msg(err.message);
  }

  if (reviewForm) {
    reviewForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const body = formData(reviewForm);
      body.rating = Number(body.rating);
      try {
        await api(`/api/products/${productId}/reviews`, { method: "POST", body });
        reviewForm.reset();
        msg("Ulasan berhasil disimpan.");
        await loadReviews();
      } catch (err) {
        msg(err.message);
      }
    });
  }
}

async function initCartPage() {
  const listEl = $("#cart-items");
  const totalEl = $("#cart-total");
  const checkoutLink = $("#to-checkout");

  let productMap = {};
  try {
    const products = await api("/api/products");
    productMap = Object.fromEntries(products.map((p) => [p.id, p]));
  } catch (err) {
    msg(err.message);
    return;
  }

  function render() {
    const cart = getCart().filter((item) => productMap[item.product_id]);
    saveCart(cart);
    if (!cart.length) {
      listEl.replaceChildren(el("p", { class: "muted" }, "Keranjang Anda masih kosong."));
      totalEl.textContent = formatIDR(0);
      checkoutLink.classList.add("hidden");
      return;
    }
    checkoutLink.classList.remove("hidden");
    let total = 0;
    const rows = cart.map((item) => {
      const p = productMap[item.product_id];
      const sub = p.price * item.quantity;
      total += sub;
      const qtyInput = el("input", {
        type: "number",
        min: "1",
        max: String(Math.min(20, Math.max(1, p.stock))),
        value: String(item.quantity),
        style: "width:76px;margin:0;",
        onchange: () => {
          item.quantity = Math.max(1, Math.min(20, Number(qtyInput.value) || 1));
          saveCart(cart);
          render();
        },
      });
      const removeBtn = el(
        "button",
        {
          type: "button",
          class: "secondary btn-sm",
          onclick: () => {
            saveCart(cart.filter((x) => x.product_id !== item.product_id));
            render();
          },
        },
        "Hapus",
      );
      return el("tr", {}, [
        el("td", {}, p.name),
        el("td", {}, formatIDR(p.price)),
        el("td", {}, qtyInput),
        el("td", {}, formatIDR(sub)),
        el("td", {}, removeBtn),
      ]);
    });

    listEl.replaceChildren(
      el("div", { class: "table-wrap" }, [
        el("table", {}, [
          el("thead", {}, el("tr", {}, [
            el("th", {}, "Produk"),
            el("th", {}, "Harga"),
            el("th", {}, "Jumlah"),
            el("th", {}, "Subtotal"),
            el("th", {}, "Aksi"),
          ])),
          el("tbody", {}, rows),
        ]),
      ]),
    );
    totalEl.textContent = formatIDR(total);
  }

  render();
}

async function initCheckoutPage() {
  const summaryEl = $("#checkout-summary");
  const form = $("#checkout-form");
  const paymentBox = $("#payment-instructions");

  let productMap = {};
  try {
    const products = await api("/api/products");
    productMap = Object.fromEntries(products.map((p) => [p.id, p]));
  } catch (err) {
    msg(err.message);
    return;
  }

  const cart = getCart().filter((item) => productMap[item.product_id]);
  if (!cart.length) {
    summaryEl.replaceChildren(
      el("p", { class: "muted" }, "Keranjang kosong. Silakan pilih produk terlebih dahulu."),
    );
    form.classList.add("hidden");
    return;
  }

  let total = 0;
  const itemsEls = cart.map((item) => {
    const p = productMap[item.product_id];
    const sub = p.price * item.quantity;
    total += sub;
    return el("div", { class: "review-item" }, [
      el("strong", {}, `${p.name} × ${item.quantity}`),
      el("span", { style: "float:right;" }, formatIDR(sub)),
    ]);
  });
  itemsEls.push(
    el("p", { class: "price", style: "margin-top:12px;" }, `Total Pembayaran: ${formatIDR(total)}`),
  );
  summaryEl.replaceChildren(...itemsEls);

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const d = await api("/api/orders/checkout", {
        method: "POST",
        body: { items: cart, shipping_address: form.shipping_address.value },
      });
      saveCart([]);
      form.classList.add("hidden");
      paymentBox.classList.remove("hidden");
      paymentBox.textContent =
        `Kode Pesanan: ${d.order_code}\n` +
        `Total: ${formatIDR(d.total)}\n` +
        `Status: ${d.status}\n` +
        `Bank: ${d.payment.bank}\n` +
        `Nama Rekening: ${d.payment.account_name}\n` +
        `Nomor Rekening: ${d.payment.account_number}\n\n` +
        `${d.payment.instruction}`;
      msg("Pesanan berhasil dibuat.");
    } catch (err) {
      msg(err.message);
    }
  });
}

async function initOrdersPage() {
  const container = $("#orders-list");
  try {
    const rows = await api("/api/orders");
    if (!rows.length) {
      container.replaceChildren(el("p", { class: "muted" }, "Anda belum memiliki pesanan."));
      return;
    }
    container.replaceChildren(
      ...rows.map((o) =>
        el("article", { class: "panel" }, [
          el("div", { style: "display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;" }, [
            el("div", {}, [
              el("strong", {}, o.order_code),
              el("p", { class: "muted", style: "margin:4px 0 0;" }, `Alamat: ${o.address}`),
              o.tracking_number
                ? el("p", { class: "muted", style: "margin:2px 0 0;" }, `Nomor Resi: ${o.tracking_number}`)
                : null,
            ]),
            el("div", { style: "text-align:right;" }, [
              el("span", { class: `badge ${o.status}` }, o.status),
              el("p", { class: "price", style: "margin:6px 0 0;" }, formatIDR(o.total)),
            ]),
          ]),
          el(
            "ul",
            { style: "margin:12px 0 0;padding-left:18px;font-size:14px;" },
            o.items.map((it) => el("li", {}, `${it.product} × ${it.quantity} — ${formatIDR(it.unit_price)}`)),
          ),
        ]),
      ),
    );
  } catch (err) {
    msg(err.message);
  }
}

async function initProfilePage() {
  const form = $("#profile-form");
  try {
    const me = await api("/api/auth/me");
    form.name.value = me.name;
    form.email.value = me.email;
    form.role.value = me.role;
    form.age.value = me.age;
    form.gender.value = me.gender;
    form.city.value = me.city;
  } catch (err) {
    msg(err.message);
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api("/api/auth/me", {
        method: "PATCH",
        body: {
          name: form.name.value,
          age: Number(form.age.value),
          gender: form.gender.value,
          city: form.city.value,
        },
      });
      msg("Profil berhasil diperbarui.");
    } catch (err) {
      msg(err.message);
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  const page = document.body.dataset.page;
  if (page === "user-dashboard") initDashboard();
  else if (page === "user-products") initProductsPage();
  else if (page === "user-product-detail") initProductDetailPage(document.body.dataset.productId);
  else if (page === "user-cart") initCartPage();
  else if (page === "user-checkout") initCheckoutPage();
  else if (page === "user-orders") initOrdersPage();
  else if (page === "user-profile") initProfilePage();
});
