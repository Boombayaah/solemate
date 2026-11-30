const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

let _msgTimer = null;
function msg(text) {
  const box = $("#message");
  if (!box) return;
  box.textContent = text;
  clearTimeout(_msgTimer);
  _msgTimer = setTimeout(() => {
    box.textContent = "";
  }, 4200);
}

function formatIDR(amount) {
  return "Rp " + Number(amount || 0).toLocaleString("id-ID");
}

function formData(form) {
  return Object.fromEntries(new FormData(form).entries());
}

const ORDER_STATUS_LABELS = {
  awaiting_payment: "Menunggu Pembayaran",
  paid: "Pembayaran Terverifikasi",
  processing: "Sedang Diproses",
  shipped: "Dalam Pengiriman",
  completed: "Selesai",
  cancelled: "Dibatalkan",
};

function orderStatusLabel(status) {
  return ORDER_STATUS_LABELS[status] || "Status Tidak Dikenal";
}

function productCategoryLabel(category) {
  const labels = { sport: "Olahraga", casual: "Kasual" };
  return labels[category] || "Kategori Tidak Dikenal";
}

function sentimentLabel(sentiment) {
  const labels = { positive: "Positif", neutral: "Netral", negative: "Negatif" };
  return labels[sentiment] || "Belum Diklasifikasikan";
}

function userRoleLabel(role) {
  const labels = { admin: "Administrator", user: "Pelanggan" };
  return labels[role] || "Tidak Diketahui";
}

/**
 * Safe DOM element builder. Strings in children are always inserted as text nodes
 * so untrusted API/user text is never interpreted as HTML.
 */
function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") node.className = v;
    else if (k === "dataset") {
      for (const [dk, dv] of Object.entries(v)) node.dataset[dk] = dv;
    } else if (k.startsWith("on") && typeof v === "function") {
      node.addEventListener(k.slice(2).toLowerCase(), v);
    } else {
      node.setAttribute(k, v === true ? "" : String(v));
    }
  }
  const list = Array.isArray(children) ? children : [children];
  for (const child of list) {
    if (child === null || child === undefined) continue;
    if (typeof child === "string" || typeof child === "number") {
      node.appendChild(document.createTextNode(String(child)));
    } else {
      node.appendChild(child);
    }
  }
  return node;
}

async function api(path, opts = {}) {
  const token = localStorage.getItem("sm_token");
  const headers = {
    ...(opts.headers || {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
  let body = opts.body;
  if (body && typeof body !== "string" && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }
  const res = await fetch(path, {
    ...opts,
    headers,
    body,
    credentials: "same-origin",
  });

  if (res.status === 401 && !opts.skipAuthRedirect) {
    localStorage.removeItem("sm_token");
    localStorage.removeItem("sm_user");
    window.location.href = "/login";
    throw new Error("Sesi berakhir. Silakan masuk kembali.");
  }

  const data = await res.json().catch(() => ({ detail: "Terjadi kesalahan." }));
  if (!res.ok) {
    if (typeof data.detail === "string" && data.detail) {
      throw new Error(data.detail);
    }
    const messages = {
      401: "Sesi berakhir. Silakan masuk kembali.",
      403: "Anda tidak memiliki izin untuk melakukan tindakan ini.",
      404: "Data yang diminta tidak ditemukan.",
      422: "Data yang dimasukkan tidak valid. Periksa kembali isian Anda.",
    };
    throw new Error(messages[res.status] || "Permintaan gagal. Silakan coba kembali.");
  }
  return data;
}

async function logout() {
  try {
    await fetch("/api/auth/logout", { method: "POST", credentials: "same-origin" });
  } catch (_) {
    // Ignore network error during logout cleanup
  }
  localStorage.removeItem("sm_token");
  localStorage.removeItem("sm_user");
  localStorage.removeItem("sm_cart");
  window.location.href = "/login";
}

function getCart() {
  try {
    const raw = localStorage.getItem("sm_cart");
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch (_) {
    return [];
  }
}

function saveCart(items) {
  localStorage.setItem("sm_cart", JSON.stringify(items));
  updateCartBadge();
}

function updateCartBadge() {
  const badge = $("#cart-count");
  if (!badge) return;
  const total = getCart().reduce((acc, item) => acc + Number(item.quantity || 0), 0);
  badge.textContent = total > 0 ? `(${total})` : "";
}

document.addEventListener("DOMContentLoaded", () => {
  updateCartBadge();
  const logoutBtn = $("#logout-btn");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", logout);
  }
});
