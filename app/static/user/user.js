function reviewWindow(data, requestedPage) {
  const pageSize = 5;
  const reviews = Array.isArray(data.reviews) ? data.reviews : [];
  const total = Number.isInteger(data.total)
    ? data.total
    : Number.isInteger(data.summary?.total)
      ? data.summary.total
      : reviews.length;
  const pages = Number.isInteger(data.pages)
    ? Math.max(1, data.pages)
    : Math.max(1, Math.ceil(total / pageSize));
  const hasServerPage = Number.isInteger(data.page) && Number.isInteger(data.pages);
  const page = hasServerPage
    ? Math.min(Math.max(1, data.page), pages)
    : Math.min(Math.max(1, requestedPage), pages);

  return {
    reviews: hasServerPage
      ? reviews.slice(0, pageSize)
      : reviews.slice((page - 1) * pageSize, page * pageSize),
    page,
    pages,
  };
}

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

function productImage(p, className = "product-image") {
  const productImages = {
    "AeroRun Pro": "/static/images/products/aerorun%20pro.jpg",
    "CourtFlex One": "/static/images/products/court%20flex%20one.jpg",
    TrailMotion: "/static/images/products/trail%20motion.jpg",
    "Daily Canvas": "/static/images/products/daily%20canvas.jpg",
    "Urban Low": "/static/images/products/urban%20low.jpg",
    "Street Classic": "/static/images/products/street%20classic.jpg",
  };
  const legacyImagePaths = new Set([
    "/static/images/products/pelari.jpg",
    "/static/images/products/sepatu-olahraga.jpg",
    "/static/images/products/sepatu-kasual.jpg",
    "/static/images/products/court%20flex%20one.webp",
    "/static/images/products/aerorun%20pro.png",
    "/static/images/products/court%20flex%20one.png",
    "/static/images/products/trail%20motion.png",
    "/static/images/products/daily%20canvas.png",
    "/static/images/products/urban%20low.png",
    "/static/images/products/street%20classic.png",
    "/static/images/products/court%20flex%20one.webp",
    "/static/images/products/trail%20motion.jpg",
    "/static/images/products/daily%20canvas.jpg",
    "/static/images/products/urban%20low.jpg",
    "/static/images/products/street%20classic.jpg",
  ]);
  const fallback =
    productImages[p.name] ||
    (p.category === "casual"
      ? "/static/images/products/daily%20canvas.jpg"
      : "/static/images/products/aerorun%20pro.jpg");
  const imageSource =
    p.image_url && !legacyImagePaths.has(p.image_url) ? p.image_url : fallback;
  return el("img", {
    class: className,
    src: imageSource,
    alt: `Ilustrasi produk ${p.name}`,
    loading: "lazy",
    onerror: (event) => {
      event.currentTarget.onerror = null;
      event.currentTarget.src = fallback;
    },
  });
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
    p.stock < 1 ? "Stok Habis" : "Tambahkan",
  );
  const detailLink = el(
    "a",
    { href: `/products/${p.id}`, class: "btn btn-secondary btn-sm" },
    "Detail",
  );

  return el("article", { class: "product-card" }, [
    el("div", {}, [
      el("div", { class: "product-visual" }, productImage(p)),
      el("p", { class: "eyebrow", style: "margin-top:10px;" }, productCategoryLabel(p.category)),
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

async function initProductsPage() {
  const grid = $("#products-grid");
  const recommendedGrid = $("#recommended-products-grid");
  const recBanner = $("#rec-banner");
  const catFilter = $("#category-filter");
  const priceFilter = $("#price-filter");
  const searchInput = $("#search-input");
  let allProducts = [];
  let recommendedProducts = [];

  function render() {
    const cat = catFilter.value;
    const price = priceFilter.value;
    const q = searchInput.value.trim().toLowerCase();
    const matchesFilters = (p) => {
      const okCat = cat === "all" || p.category === cat;
      const okPrice =
        price === "all" ||
        (price === "500" && p.price < 500000) ||
        (price === "1000" && p.price >= 500000 && p.price <= 1000000) ||
        (price === "above" && p.price > 1000000);
      const okQ =
        !q ||
        p.name.toLowerCase().includes(q) ||
        (p.description || "").toLowerCase().includes(q);
      return okCat && okPrice && okQ;
    };
    const filtered = allProducts.filter(matchesFilters);
    recommendedGrid.replaceChildren(
      ...(recommendedProducts.length
        ? recommendedProducts.map(buildProductCard)
        : [el("p", { class: "muted" }, "Tidak ada rekomendasi yang sesuai dengan filter.")]),
    );
    if (!filtered.length) {
      grid.replaceChildren(el("p", { class: "muted" }, "Tidak ada produk yang cocok."));
      return;
    }
    grid.replaceChildren(...filtered.map(buildProductCard));
  }

  try {
    const d = await api("/api/recommendations/me");
    const requestedCategory = new URLSearchParams(window.location.search).get("category");
    if (["sport", "casual", "formal"].includes(requestedCategory)) {
      catFilter.value = requestedCategory;
    }
    allProducts = d.products;
    recommendedProducts = allProducts
      .filter((product) => product.category === d.recommended_category)
      .slice(0, 3);
    recBanner.textContent = `Diurutkan berdasarkan kategori rekomendasi: ${productCategoryLabel(d.recommended_category)} (tingkat keyakinan ${(d.confidence * 100).toFixed(1)}%)`;
    render();
    [catFilter, priceFilter].forEach((control) => control.addEventListener("change", render));
    searchInput.addEventListener("input", render);
  } catch (err) {
    msg(err.message);
  }
}

async function initProductDetailPage(productId) {
  const detailContainer = $("#product-detail");
  const reviewsList = $("#reviews-list");
  const reviewsPagination = $("#reviews-pagination");
  const reviewForm = $("#review-form");

  async function loadReviews(page = 1) {
    const d = await api(`/api/products/${productId}/reviews?page=${page}`);
    const { reviews: pageReviews, page: currentPage, pages } = reviewWindow(d, page);

    if (!pageReviews.length) {
      reviewsList.replaceChildren(el("p", { class: "muted" }, "Belum ada ulasan untuk produk ini."));
    } else {
      reviewsList.replaceChildren(
        ...pageReviews.map((r) =>
          el("div", { class: "review-item" }, [
            el("div", { class: "review-heading" }, [
              el("strong", {}, r.name),
              el(
                "span",
                { class: "review-rating", "aria-label": `${r.rating} dari 5 bintang` },
                [
                  el("span", { class: "review-star-filled", "aria-hidden": "true" }, "★".repeat(r.rating)),
                  el("span", { class: "review-star-empty", "aria-hidden": "true" }, "☆".repeat(5 - r.rating)),
                ],
              ),
            ]),
            el("p", { style: "margin:6px 0 0;" }, r.comment),
          ]),
        ),
      );
    }

    if (pages <= 1) {
      reviewsPagination.replaceChildren();
      return;
    }

    reviewsPagination.replaceChildren(
      el(
        "button",
        {
          type: "button",
          class: "btn btn-secondary btn-sm",
          disabled: currentPage <= 1,
          onclick: () => loadReviews(currentPage - 1).catch((err) => msg(err.message)),
        },
        "Sebelumnya",
      ),
      el("span", { class: "muted", "aria-live": "polite" }, `Halaman ${currentPage} dari ${pages}`),
      el(
        "button",
        {
          type: "button",
          class: "btn btn-secondary btn-sm",
          disabled: currentPage >= pages,
          onclick: () => loadReviews(currentPage + 1).catch((err) => msg(err.message)),
        },
        "Berikutnya",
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
      el("div", { class: "detail-visual" }, productImage(p, "detail-image")),
      el("div", {}, [
        el("p", { class: "eyebrow" }, productCategoryLabel(p.category)),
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
        `Status: ${orderStatusLabel(d.status)}\n` +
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
  async function load() {
    const rows = await api("/api/orders");
    if (!rows.length) {
      container.replaceChildren(el("p", { class: "muted" }, "Anda belum memiliki pesanan."));
      return;
    }
    container.replaceChildren(
      ...rows.map((o) => {
        const children = [
          el("div", { style: "display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;" }, [
            el("div", {}, [
              el("strong", {}, o.order_code),
              el("p", { class: "muted", style: "margin:4px 0 0;" }, `Alamat: ${o.address}`),
            ]),
            el("div", { style: "text-align:right;" }, [
              el("span", { class: `badge ${o.status}` }, orderStatusLabel(o.status)),
              el("p", { class: "price", style: "margin:6px 0 0;" }, formatIDR(o.total)),
            ]),
          ]),
          el(
            "ul",
            { style: "margin:12px 0 0;padding-left:18px;font-size:14px;" },
            o.items.map((it) => el("li", {}, `${it.product} × ${it.quantity} — ${formatIDR(it.unit_price)}`)),
          ),
        ];
        if (o.status === "awaiting_payment") {
          children.push(
            el(
              "button",
              {
                type: "button",
                class: "danger btn-sm",
                style: "margin-top:12px;",
                onclick: async () => {
                  if (!window.confirm(`Batalkan pesanan ${o.order_code}?`)) return;
                  try {
                    await api(`/api/orders/${o.id}/cancel`, { method: "POST" });
                    msg("Pesanan dibatalkan dan stok telah dipulihkan.");
                    await load();
                  } catch (err) {
                    msg(err.message);
                  }
                },
              },
              "Batalkan Pesanan",
            ),
          );
        }
        return el("article", { class: "panel" }, children);
      }),
    );
  }

  try {
    await load();
    window.setInterval(() => {
      load().catch((err) => msg(err.message));
    }, 2000);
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
    form.role.value = userRoleLabel(me.role);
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

  const passwordForm = $("#password-form");
  passwordForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const body = formData(passwordForm);
    if (body.password !== body.confirm_password) {
      msg("Kata sandi dan konfirmasi kata sandi tidak sama.");
      $("#profile-confirm-password").focus();
      return;
    }

    try {
      await api("/api/auth/me/password", { method: "PATCH", body });
      passwordForm.reset();
      msg("Kata sandi berhasil diubah.");
    } catch (err) {
      msg(err.message);
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  const page = document.body.dataset.page;
  if (page === "user-products") initProductsPage();
  else if (page === "user-product-detail") initProductDetailPage(document.body.dataset.productId);
  else if (page === "user-cart") initCartPage();
  else if (page === "user-checkout") initCheckoutPage();
  else if (page === "user-orders") initOrdersPage();
  else if (page === "user-profile") initProfilePage();
});
