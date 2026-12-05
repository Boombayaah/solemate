async function initAdminDashboard() {
  const statsEl = $("#admin-stats");
  const recentEl = $("#admin-recent-orders");
  try {
    const [stats, orders] = await Promise.all([
      api("/api/admin/dashboard"),
      api("/api/orders"),
    ]);
    statsEl.replaceChildren(
      el("div", { class: "stat-card" }, [
        el("p", { class: "eyebrow" }, "TOTAL PESANAN"),
        el("p", { class: "stat-value" }, String(stats.orders)),
      ]),
      el("div", { class: "stat-card" }, [
        el("p", { class: "eyebrow" }, "PENDAPATAN TERCATAT"),
        el("p", { class: "stat-value" }, formatIDR(stats.revenue)),
      ]),
      el("div", { class: "stat-card" }, [
        el("p", { class: "eyebrow" }, "MENUNGGU PEMBAYARAN"),
        el("p", { class: "stat-value" }, String(stats.awaiting_payment)),
      ]),
      el("div", { class: "stat-card" }, [
        el("p", { class: "eyebrow" }, "PENGGUNA TERDAFTAR"),
        el("p", { class: "stat-value" }, String(stats.users)),
      ]),
    );

    if (!orders.length) {
      recentEl.replaceChildren(el("p", { class: "muted" }, "Belum ada transaksi."));
      return;
    }
    recentEl.replaceChildren(
      el("div", { class: "table-wrap" }, [
        el("table", {}, [
          el("thead", {}, el("tr", {}, [
            el("th", {}, "Kode"),
            el("th", {}, "Pelanggan"),
            el("th", {}, "Total"),
            el("th", {}, "Status"),
          ])),
          el(
            "tbody",
            {},
            orders.slice(0, 6).map((o) =>
              el("tr", {}, [
                el("td", {}, o.order_code),
                el("td", {}, o.user),
                el("td", {}, formatIDR(o.total)),
                el("td", {}, el("span", { class: `badge ${o.status}` }, orderStatusLabel(o.status))),
              ]),
            ),
          ),
        ]),
      ]),
    );
  } catch (err) {
    msg(err.message);
  }
}

async function initAdminProducts() {
  const form = $("#product-form");
  const tbody = $("#products-tbody");
  const cancelBtn = $("#cancel-edit");
  const formTitle = $("#product-form-title");
  const imageInput = $("#prod-image");
  const imagePreview = $("#product-image-preview");
  let editingId = null;
  let currentImageUrl = "";
  let previewObjectUrl = null;

  function showImagePreview(url, isObjectUrl = false) {
    if (previewObjectUrl) {
      URL.revokeObjectURL(previewObjectUrl);
      previewObjectUrl = null;
    }
    if (!url) {
      imagePreview.removeAttribute("src");
      imagePreview.hidden = true;
      return;
    }
    imagePreview.src = url;
    imagePreview.hidden = false;
    if (isObjectUrl) previewObjectUrl = url;
  }

  function resetForm() {
    editingId = null;
    currentImageUrl = "";
    form.reset();
    showImagePreview("");
    formTitle.textContent = "Tambah Produk Baru";
    cancelBtn.classList.add("hidden");
  }

  async function loadProducts() {
    const rows = await api("/api/admin/products");
    if (!rows.length) {
      tbody.replaceChildren(
        el("tr", {}, el("td", { colspan: "6", class: "muted" }, "Belum ada produk.")),
      );
      return;
    }
    tbody.replaceChildren(
      ...rows.map((p) => {
        const editBtn = el(
          "button",
          {
            type: "button",
            class: "secondary btn-sm",
            onclick: () => {
              editingId = p.id;
              form.name.value = p.name;
              form.category.value = p.category;
              form.price.value = p.price;
              form.stock.value = p.stock;
              form.description.value = p.description || "";
              currentImageUrl = p.image_url || "";
              showImagePreview(currentImageUrl);
              formTitle.textContent = `Ubah Produk #${p.id}`;
              cancelBtn.classList.remove("hidden");
              window.scrollTo({ top: 0, behavior: "smooth" });
            },
          },
          "Ubah",
        );
        const toggleBtn = p.is_active
          ? el(
              "button",
              {
                type: "button",
                class: "danger btn-sm",
                onclick: async () => {
                  try {
                    await api(`/api/products/${p.id}`, { method: "DELETE" });
                    msg("Produk dinonaktifkan.");
                    await loadProducts();
                  } catch (err) {
                    msg(err.message);
                  }
                },
              },
              "Nonaktifkan",
            )
          : el(
              "button",
              {
                type: "button",
                class: "secondary btn-sm",
                onclick: async () => {
                  try {
                    await api(`/api/admin/products/${p.id}/activate`, { method: "PATCH" });
                    msg("Produk diaktifkan kembali.");
                    await loadProducts();
                  } catch (err) {
                    msg(err.message);
                  }
                },
              },
              "Aktifkan",
            );
        const deleteBtn = el(
          "button",
          {
            type: "button",
            class: "danger btn-sm",
            onclick: async () => {
              if (!window.confirm(`Hapus produk "${p.name}" secara permanen?`)) return;
              try {
                await api(`/api/admin/products/${p.id}`, { method: "DELETE" });
                msg("Produk berhasil dihapus.");
                await loadProducts();
              } catch (err) {
                msg(err.message);
              }
            },
          },
          "Hapus",
        );

        return el("tr", {}, [
          el("td", {}, p.name),
          el("td", {}, productCategoryLabel(p.category)),
          el("td", {}, formatIDR(p.price)),
          el("td", {}, String(p.stock)),
          el(
            "td",
            {},
            el("span", { class: `badge ${p.is_active ? "ok" : "danger"}` }, p.is_active ? "Aktif" : "Nonaktif"),
          ),
          el("td", {}, el("div", { class: "inline-controls" }, [editBtn, toggleBtn, deleteBtn])),
        ]);
      }),
    );
  }

  cancelBtn.addEventListener("click", resetForm);

  imageInput.addEventListener("change", () => {
    const selectedImage = imageInput.files[0];
    if (selectedImage) {
      showImagePreview(URL.createObjectURL(selectedImage), true);
    } else {
      showImagePreview(currentImageUrl);
    }
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = formData(form);
    delete payload.product_image;
    payload.price = Number(payload.price);
    payload.stock = Number(payload.stock);
    try {
      const selectedImage = imageInput.files[0];
      if (selectedImage) {
        const uploadData = new FormData();
        uploadData.append("file", selectedImage);
        const uploaded = await api("/api/products/upload-image", {
          method: "POST",
          body: uploadData,
        });
        payload.image_url = uploaded.image_url;
      } else {
        payload.image_url = currentImageUrl;
      }

      if (editingId) {
        await api(`/api/products/${editingId}`, { method: "PATCH", body: payload });
        msg("Produk diperbarui.");
      } else {
        await api("/api/products", { method: "POST", body: payload });
        msg("Produk ditambahkan.");
      }
      resetForm();
      await loadProducts();
    } catch (err) {
      msg(err.message);
    }
  });

  try {
    await loadProducts();
  } catch (err) {
    msg(err.message);
  }
}

async function initAdminOrders() {
  const container = $("#admin-orders-list");
  const filter = $("#order-status-filter");
  let allOrders = [];

  function render() {
    const f = filter.value;
    const rows = f === "all" ? allOrders : allOrders.filter((o) => o.status === f);
    if (!rows.length) {
      container.replaceChildren(el("p", { class: "muted" }, "Tidak ada pesanan."));
      return;
    }
    container.replaceChildren(
      ...rows.map((o) => {
        const actions = [];
        if (o.status === "awaiting_payment") {
          actions.push(
            el(
              "button",
              {
                type: "button",
                class: "btn-sm",
                onclick: async () => {
                  try {
                    await api(`/api/orders/${o.id}/verify-payment`, { method: "POST" });
                    msg(`Pembayaran pesanan ${o.order_code} telah diverifikasi.`);
                    await load();
                  } catch (err) {
                    msg(err.message);
                  }
                },
              },
              "Verifikasi Pembayaran",
            ),
            el(
              "button",
              {
                type: "button",
                class: "danger btn-sm",
                onclick: async () => {
                  if (!window.confirm(`Batalkan pesanan ${o.order_code}?`)) return;
                  try {
                    await api(`/api/orders/${o.id}/cancel`, { method: "POST" });
                    msg(`Pesanan ${o.order_code} dibatalkan.`);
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

        return el("article", { class: "panel" }, [
          el("div", { style: "display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;" }, [
            el("div", {}, [
              el("strong", {}, `${o.order_code} · ${o.user}`),
              el("p", { class: "muted", style: "margin:4px 0 0;" }, `Alamat: ${o.address}`),
            ]),
            el("div", { style: "text-align:right;" }, [
              el("span", { class: `badge ${o.status}` }, orderStatusLabel(o.status)),
              el("p", { style: "font-weight:700;margin:6px 0 0;" }, formatIDR(o.total)),
            ]),
          ]),
          el(
            "ul",
            { style: "margin:10px 0;padding-left:18px;font-size:14px;" },
            o.items.map((i) => el("li", {}, `${i.product} × ${i.quantity} (${formatIDR(i.unit_price)})`)),
          ),
          actions.length
            ? el("div", { class: "inline-controls" }, actions)
            : el("p", { class: "muted", style: "margin:10px 0 0;" }, "Status berikutnya akan diperbarui otomatis."),
        ]);
      }),
    );
  }

  async function load() {
    allOrders = await api("/api/orders");
    render();
  }

  filter.addEventListener("change", render);
  try {
    await load();
    window.setInterval(() => {
      load().catch((err) => msg(err.message));
    }, 2000);
  } catch (err) {
    msg(err.message);
  }
}

async function initAdminReports() {
  const summaryEl = $("#report-summary");
  const downloadBtn = $("#download-pdf");

  downloadBtn.addEventListener("click", async () => {
    try {
      const token = localStorage.getItem("sm_token");
      const res = await fetch("/api/admin/report.pdf", {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        credentials: "same-origin",
      });
      if (res.status === 401) {
        window.location.href = "/login";
        return;
      }
      if (!res.ok) throw new Error("Gagal mengunduh laporan PDF");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "solemate-sales-report.pdf";
      a.click();
      URL.revokeObjectURL(url);
      msg("Laporan PDF berhasil diunduh.");
    } catch (err) {
      msg(err.message);
    }
  });

  try {
    const stats = await api("/api/admin/dashboard");
    summaryEl.replaceChildren(
      el("p", {}, `Total Pesanan: ${stats.orders}`),
      el("p", {}, `Total Pendapatan Tercatat: ${formatIDR(stats.revenue)}`),
      el("p", {}, `Menunggu Verifikasi Pembayaran: ${stats.awaiting_payment}`),
      el("p", {}, `Total Pelanggan Terdaftar: ${stats.users}`),
    );
  } catch (err) {
    msg(err.message);
  }
}

async function initAdminCustomers() {
  const summaryEl = $("#cluster-summary");
  const gridEl = $("#clusters-grid");
  const refreshBtn = $("#refresh-clusters");

  async function load() {
    const d = await api("/api/admin/clusters");
    if (d.message) {
      summaryEl.textContent = d.message;
      gridEl.replaceChildren();
      return;
    }
    summaryEl.textContent = `Jumlah pelanggan dengan transaksi valid: ${d.total_customers_with_purchase}`;
    gridEl.replaceChildren(
      ...d.clusters.map((c) =>
        el("article", { class: "cluster-card" }, [
          el("p", { class: "eyebrow" }, `KELOMPOK ${c.display_cluster ?? c.cluster + 1}`),
          el("h3", {}, `${c.customer_count} Pelanggan`),
          c.profile
            ? el("div", { class: "cluster-profile" }, [
                el("h4", {}, c.profile.label),
                el(
                  "p",
                  { class: "cluster-centroid" },
                  `Centroid: umur ${c.profile.age.toFixed ? c.profile.age.toFixed(1) : c.profile.age} tahun · ${formatIDR(c.profile.price_per_unit)} · ${c.profile.units_sold.toFixed ? c.profile.units_sold.toFixed(1) : c.profile.units_sold} unit`,
                ),
              ])
            : null,
          c.customers.length
            ? el(
                "ul",
                { style: "padding-left:18px;font-size:13px;" },
                c.customers.slice(0, 10).map((cust) =>
                  el(
                    "li",
                    {},
                    `${cust.name || `Pelanggan #${cust.user_id}`} · ${cust.age ?? "-"} tahun · ${cust.units_sold} unit · harga rata-rata ${formatIDR(cust.price_per_unit)}`,
                  ),
                ),
              )
            : el("p", { class: "muted" }, "Belum ada pelanggan di cluster ini."),
        ]),
      ),
    );
  }

  refreshBtn.addEventListener("click", async () => {
    try {
      await load();
      msg("Segmentasi pelanggan berhasil diperbarui.");
    } catch (err) {
      msg(err.message);
    }
  });

  try {
    await load();
  } catch (err) {
    msg(err.message);
  }
}

async function initAdminSentiment() {
  const container = $("#sentiment-list");
  try {
    const products = await api("/api/admin/products");
    if (!products.length) {
      container.replaceChildren(el("p", { class: "muted" }, "Belum ada produk."));
      return;
    }
    const items = await Promise.all(
      products.map(async (p) => {
        const [summary, reviewsData] = await Promise.all([
          api(`/api/products/${p.id}/sentiment`),
          api(`/api/products/${p.id}/reviews/admin`),
        ]);
        const classifiedReviews = reviewsData.reviews.filter(
          (review) => review.sentiment === "positive" || review.sentiment === "negative",
        );
        return { p, summary, reviews: classifiedReviews };
      }),
    );

    container.replaceChildren(
      ...items.map(({ p, summary, reviews }) =>
        el(
          "a",
          {
            class: "sentiment-product-link",
            href: `/admin/sentiment/${encodeURIComponent(p.id)}`,
          },
          el("article", { class: "panel sentiment-product-card" }, [
            el("div", { style: "display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;" }, [
              el("div", {}, [
                el("p", { class: "eyebrow" }, productCategoryLabel(p.category)),
                el("h3", { style: "margin:0;" }, p.name),
              ]),
              el("div", { class: "sentiment-bar" }, [
                el("span", { class: "badge positive" }, `${sentimentLabel("positive")}: ${summary.positive}`),
                el("span", { class: "badge negative" }, `${sentimentLabel("negative")}: ${summary.negative}`),
              ]),
            ]),
            reviews.length
              ? el(
                  "ul",
                  { style: "margin:10px 0 0;padding-left:18px;font-size:13px;" },
                  reviews.slice(0, 5).map((r) =>
                    el("li", {}, `[${sentimentLabel(r.sentiment)}] ${r.name} (${r.rating}★): ${r.comment}`),
                  ),
                )
              : el(
                  "p",
                  { class: "muted", style: "margin:8px 0 0;" },
                  "Belum ada ulasan positif atau negatif untuk ditampilkan.",
                ),
          ]),
        ),
      ),
    );
  } catch (err) {
    msg(err.message);
  }
}

async function initAdminSentimentDetail() {
  const productId = document.body.dataset.productId;
  const productEl = $("#sentiment-product");
  const ratingChart = $("#rating-chart");
  const sentimentChart = $("#sentiment-chart");
  const totalEl = $("#review-total");
  const summaryEl = $("#sentiment-summary");
  const searchInput = $("#review-search");
  const sentimentFilter = $("#sentiment-filter");
  const tableBody = $("#reviews-table-body");
  const previousBtn = $("#reviews-previous");
  const nextBtn = $("#reviews-next");
  const pageLabel = $("#reviews-page-label");
  const sortButton = $("#review-date-sort");
  const dateHeading = $("#review-date-heading");
  let page = 1;
  let sort = "newest";
  let searchTimer;
  let requestNumber = 0;

  function dominantSentiment(counts) {
    if (!Object.values(counts).some((count) => count > 0)) return "neutral";
    return ["positive", "neutral", "negative"].reduce((dominant, current) =>
      counts[current] > counts[dominant] ? current : dominant,
    "positive");
  }

  function renderCharts(detail) {
    const ratings = Object.entries(detail.ratings);
    const maximumRatingCount = Math.max(0, ...ratings.map(([, count]) => count));
    ratingChart.replaceChildren(
      ...ratings.map(([rating, count]) => {
        const height = maximumRatingCount ? (count / maximumRatingCount) * 100 : 0;
        return el("div", { class: "rating-chart-column", "aria-label": `Rating ${rating}: ${count} ulasan` }, [
          el("span", { class: "rating-chart-count" }, String(count)),
          el("div", { class: "rating-chart-track" }, [
            el("div", { class: "rating-chart-bar", style: `height:${height}%` }),
          ]),
          el("span", { class: "rating-chart-label" }, `${rating} ★`),
        ]);
      }),
    );

    const colors = {
      positive: "#22c55e",
      neutral: "#94a3b8",
      negative: "#ef4444",
    };
    const total = Object.values(detail.sentiment).reduce((sum, count) => sum + count, 0);
    let position = 0;
    const stops = ["positive", "neutral", "negative"].map((key) => {
      const start = position;
      position += total ? (detail.sentiment[key] / total) * 100 : 0;
      return `${colors[key]} ${start}% ${position}%`;
    });
    const pie = el("div", {
      class: "sentiment-pie",
      role: "img",
      "aria-label": `Grafik sentimen: positif ${detail.sentiment.positive}, netral ${detail.sentiment.neutral}, negatif ${detail.sentiment.negative}`,
      style: `background:${total ? `conic-gradient(${stops.join(",")})` : "#e2e8f0"}`,
    });
    const legend = el(
      "ul",
      { class: "sentiment-chart-legend" },
      ["positive", "neutral", "negative"].map((key) => {
        const count = detail.sentiment[key];
        const percentage = total ? (count / total) * 100 : 0;
        return el("li", {}, [
          el("span", { class: `sentiment-legend-dot ${key}`, "aria-hidden": "true" }),
          el("span", {}, sentimentLabel(key)),
          el("strong", {}, `${percentage.toFixed(1)}%`),
        ]);
      }),
    );
    sentimentChart.replaceChildren(pie, legend);
  }

  function formatReviewDate(value) {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "-";
    return new Intl.DateTimeFormat("id-ID", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
      timeZone: "Asia/Jakarta",
    }).format(date);
  }

  function renderReviews(data) {
    pageLabel.textContent = `Halaman ${data.page} dari ${data.pages}`;
    previousBtn.disabled = data.page <= 1;
    nextBtn.disabled = data.page >= data.pages;
    if (!data.reviews.length) {
      tableBody.replaceChildren(
        el("tr", {}, el("td", { colspan: "5", class: "review-empty" }, "Tidak ada ulasan yang cocok")),
      );
      return;
    }
    tableBody.replaceChildren(
      ...data.reviews.map((review) =>
        el("tr", {}, [
          el("td", {}, formatReviewDate(review.created_at)),
          el("td", {}, review.name),
          el("td", { class: "review-rating" }, [
            el("span", { "aria-label": `Rating ${review.rating} dari 5` }, "★".repeat(review.rating)),
            el("span", {}, ` ${review.rating}/5`),
          ]),
          el("td", { class: "review-comment" }, review.comment),
          el("td", {}, el("span", { class: `badge ${review.sentiment}` }, sentimentLabel(review.sentiment))),
        ]),
      ),
    );
  }

  async function loadReviews() {
    const currentRequest = ++requestNumber;
    const params = new URLSearchParams({ page: String(page), sort });
    const q = searchInput.value.trim();
    if (q) params.set("q", q);
    if (sentimentFilter.value) params.set("sentiment", sentimentFilter.value);
    try {
      const data = await api(`/api/products/${encodeURIComponent(productId)}/reviews/admin?${params}`);
      if (currentRequest === requestNumber) renderReviews(data);
    } catch (err) {
      if (currentRequest === requestNumber) msg(err.message);
    }
  }

  try {
    const detail = await api(`/api/products/${encodeURIComponent(productId)}/sentiment/detail`);
    const dominant = dominantSentiment(detail.sentiment);
    const dominantLabels = {
      positive: "+ Sentimen Positif",
      neutral: "Sentimen Netral",
      negative: "- Sentimen Negatif",
    };
    const image = detail.product.image_url
      ? el("img", {
          class: "sentiment-product-image",
          src: detail.product.image_url,
          alt: `Foto ${detail.product.name}`,
          onerror: (event) => event.currentTarget.remove(),
        })
      : null;
    productEl.replaceChildren(
      el("section", { class: "panel sentiment-product-header" }, [
        image,
        el("div", { class: "sentiment-product-info" }, [
          el("p", { class: "eyebrow" }, productCategoryLabel(detail.product.category)),
          el("h1", {}, detail.product.name),
          el("span", { class: `badge ${dominant}` }, dominantLabels[dominant]),
        ]),
        el("a", { class: "btn btn-secondary sentiment-back-link", href: "/admin/sentiment" }, "Kembali"),
      ]),
    );
    renderCharts(detail);
    totalEl.textContent = `Total Ulasan: ${detail.total}`;
    summaryEl.replaceChildren(
      ...["positive", "neutral", "negative"].map((key) =>
        el("span", { class: `badge ${key}` }, `${sentimentLabel(key)}: ${detail.sentiment[key]}`),
      ),
    );
    await loadReviews();
  } catch (err) {
    msg(err.message);
    return;
  }

  searchInput.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      page = 1;
      loadReviews();
    }, 300);
  });
  sentimentFilter.addEventListener("change", () => {
    page = 1;
    loadReviews();
  });
  previousBtn.addEventListener("click", () => {
    if (page > 1) {
      page -= 1;
      loadReviews();
    }
  });
  nextBtn.addEventListener("click", () => {
    page += 1;
    loadReviews();
  });
  sortButton.addEventListener("click", () => {
    sort = sort === "newest" ? "oldest" : "newest";
    const arrow = sort === "newest" ? "↓" : "↑";
    sortButton.replaceChildren("Waktu ", el("span", { "aria-hidden": "true" }, arrow));
    dateHeading.setAttribute("aria-sort", sort === "newest" ? "descending" : "ascending");
    page = 1;
    loadReviews();
  });
}

document.addEventListener("DOMContentLoaded", () => {
  const page = document.body.dataset.page;
  if (page === "admin-dashboard") initAdminDashboard();
  else if (page === "admin-products") initAdminProducts();
  else if (page === "admin-orders") initAdminOrders();
  else if (page === "admin-reports") initAdminReports();
  else if (page === "admin-customers") initAdminCustomers();
  else if (page === "admin-sentiment") initAdminSentiment();
  else if (page === "admin-sentiment-detail") initAdminSentimentDetail();
});
