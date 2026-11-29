let token = localStorage.getItem("sm_token"),
  user = null,
  cart = [];
const $ = (s) => document.querySelector(s);
const msg = (t) => {
  $("#message").textContent = t;
  setTimeout(() => ($("#message").textContent = ""), 4000);
};
async function api(path, opts = {}) {
  opts.headers = {
    ...(opts.headers || {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
  if (opts.body && typeof opts.body !== "string") {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(opts.body);
  }
  const r = await fetch(path, opts);
  const d = await r.json().catch(() => ({ detail: "Terjadi kesalahan" }));
  if (!r.ok) throw Error(d.detail || "Permintaan gagal");
  return d;
}
function formData(f) {
  return Object.fromEntries(new FormData(f).entries());
}
$("#login").onsubmit = async (e) => {
  e.preventDefault();
  try {
    let d = await api("/api/auth/login", {
      method: "POST",
      body: formData(e.target),
    });
    token = d.access_token;
    localStorage.setItem("sm_token", token);
    await load();
  } catch (x) {
    msg(x.message);
  }
};
$("#register").onsubmit = async (e) => {
  e.preventDefault();
  try {
    await api("/api/auth/register", {
      method: "POST",
      body: formData(e.target),
    });
    msg("Pendaftaran berhasil. Silakan masuk.");
    e.target.reset();
  } catch (x) {
    msg(x.message);
  }
};
$("#logout").onclick = () => {
  localStorage.removeItem("sm_token");
  token = null;
  location.reload();
};
async function load() {
  if (!token) return;
  try {
    user = await api("/api/auth/me");
    $("#who").textContent = user.name;
    $("#logout").classList.remove("hidden");
    $("#shop").classList.remove("hidden");
    $("#akun").classList.add("hidden");
    if (user.role === "admin") {
      $("#admin-tools").classList.remove("hidden");
      $("#admin-panel").classList.remove("hidden");
    }
    await catalog();
    if (user.role === "admin") await orders();
  } catch (e) {
    token = null;
    localStorage.removeItem("sm_token");
  }
}
async function catalog() {
  let d = await api("/api/recommendations/me");
  $("#recommendation").textContent =
    `Kategori prioritas: ${d.recommended_category.toUpperCase()} · confidence ${(d.confidence * 100).toFixed(1)}%`;
  $("#catalog").innerHTML = d.products
    .map(
      (p) =>
        `<article class="product"><div class="visual">${p.category.toUpperCase()}</div><p class="eyebrow">${p.category}</p><h3>${esc(p.name)}</h3><p class="muted">${esc(p.description || "Sepatu pilihan SoleMate")}</p><p class="price">Rp ${p.price.toLocaleString("id-ID")}</p><p class="muted">Stok: ${p.stock}</p><form data-id="${p.id}"><input type="number" min="1" max="20" value="1"><button type="submit" ${p.stock < 1 ? "disabled" : ""}>Tambah</button></form><button class="quiet review" data-id="${p.id}">Ulasan</button>${user.role === "admin" ? `<button class="quiet sentiment" data-id="${p.id}">Sentimen</button>` : ""}</article>`,
    )
    .join("");
  document.querySelectorAll(".product form").forEach(
    (f) =>
      (f.onsubmit = (e) => {
        e.preventDefault();
        let id = +f.dataset.id,
          q = +f.querySelector("input").value;
        let old = cart.find((x) => x.product_id === id);
        if (old) old.quantity += q;
        else cart.push({ product_id: id, quantity: q });
        renderCart();
      }),
  );
  document
    .querySelectorAll(".review")
    .forEach((b) => (b.onclick = () => review(b.dataset.id)));
  document.querySelectorAll(".sentiment").forEach(
    (b) =>
      (b.onclick = async () => {
        try {
          let d = await api(`/api/products/${b.dataset.id}/sentiment`);
          msg(
            `Sentimen produk #${b.dataset.id}: positif ${d.positive}, negatif ${d.negative}, netral ${d.neutral}.`,
          );
        } catch (e) {
          msg(e.message);
        }
      }),
  );
}
function esc(s) {
  return String(s).replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
}
function renderCart() {
  $("#cart").textContent = cart.length
    ? cart.map((x) => `Produk #${x.product_id} × ${x.quantity}`).join(" · ")
    : "Keranjang kosong";
}
$("#checkout").onsubmit = async (e) => {
  e.preventDefault();
  if (!cart.length) return msg("Keranjang kosong");
  try {
    let d = await api("/api/orders/checkout", {
      method: "POST",
      body: { items: cart, shipping_address: e.target.address.value },
    });
    $("#payment").classList.remove("hidden");
    $("#payment").textContent = `Pesanan ${d.order_code}
Total: Rp ${d.total.toLocaleString("id-ID")}
Bank: ${d.payment.bank}
Nama rekening: ${d.payment.account_name}
Nomor rekening: ${d.payment.account_number}
${d.payment.instruction}`;
    cart = [];
    renderCart();
    await catalog();
    msg("Pesanan dibuat. Silakan lakukan transfer.");
  } catch (x) {
    msg(x.message);
  }
};
async function review(id) {
  let c = prompt("Tulis komentar ulasan (teks biasa):");
  if (!c) return;
  let r = prompt("Rating 1–5:", "5");
  try {
    await api(`/api/products/${id}/reviews`, {
      method: "POST",
      body: { comment: c, rating: +r },
    });
    let d = await api(`/api/products/${id}/reviews`);
    msg(
      `Ulasan tersimpan. Positif ${d.summary.positive}, negatif ${d.summary.negative}, netral ${d.summary.neutral}.`,
    );
  } catch (e) {
    msg(e.message);
  }
}
async function orders() {
  try {
    let stats = await api("/api/admin/dashboard");
    $("#admin-stats").textContent =
      `Ringkasan: ${stats.orders} pesanan · Pendapatan tercatat Rp ${stats.revenue.toLocaleString("id-ID")} · Menunggu pembayaran ${stats.awaiting_payment} · Pengguna ${stats.users}`;
    let rows = await api("/api/orders");
    $("#orders").innerHTML =
      rows
        .map(
          (o) =>
            `<div class="panel"><b>${esc(o.order_code)}</b> · ${esc(o.user)} · Rp ${o.total.toLocaleString("id-ID")}<p class="muted">${esc(o.status)} — ${esc(o.address)}</p><select id="s${o.id}">${["awaiting_payment", "paid", "processing", "shipped", "completed", "cancelled"].map((s) => `<option ${s === o.status ? "selected" : ""}>${s}</option>`).join("")}</select><input id="t${o.id}" placeholder="Nomor resi" value="${esc(o.tracking_number || "")}"><button onclick="updateOrder(${o.id})">Update</button></div>`,
        )
        .join("") || "Belum ada transaksi";
  } catch (e) {
    msg(e.message);
  }
}
window.updateOrder = async (id) => {
  try {
    await api(`/api/orders/${id}/status`, {
      method: "PATCH",
      body: { status: $(`#s${id}`).value, tracking_number: $(`#t${id}`).value },
    });
    msg("Status transaksi diperbarui");
    orders();
  } catch (e) {
    msg(e.message);
  }
};
$("#add-product").onsubmit = async (e) => {
  e.preventDefault();
  let d = formData(e.target);
  d.price = +d.price;
  d.stock = +d.stock;
  try {
    await api("/api/products", { method: "POST", body: d });
    msg("Produk ditambahkan");
    e.target.reset();
    catalog();
  } catch (x) {
    msg(x.message);
  }
};
$("#report").onclick = async () => {
  try {
    let r = await fetch("/api/admin/report.pdf", {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!r.ok) throw Error("Gagal membuat laporan");
    let a = document.createElement("a");
    a.href = URL.createObjectURL(await r.blob());
    a.download = "solemate-report.pdf";
    a.click();
    URL.revokeObjectURL(a.href);
  } catch (e) {
    msg(e.message);
  }
};
$("#clusters").onclick = async () => {
  try {
    let d = await api("/api/admin/clusters");
    $("#cluster-results").innerHTML =
      "<h3>Segmentasi pelanggan</h3>" +
      d.clusters
        .map(
          (c) =>
            `<p>Cluster ${c.cluster}: <b>${c.customer_count}</b> pelanggan</p>`,
        )
        .join("") +
      `<p class="muted">Total pelanggan dengan transaksi: ${d.total_customers_with_purchase}</p>`;
    msg("Data cluster diperbarui dari transaksi terkini.");
  } catch (e) {
    msg(e.message);
  }
};
load();
