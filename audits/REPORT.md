# Laporan Audit Keamanan — SoleMate (`uas`)

**Tanggal Audit:** 4 Desember 2026  
**Target Repositori:** `e:\Nando - Kuliah\uas`  
**Referensi Commit:** `4d0e938b0f6220fa9ddd51795f0244537a2a6d4d` (`dirty: false`)  
**Profil Audit:** `standard` (Baseline awal; belum ada ledger/audit sebelumnya)  
**Kebijakan Eksekusi:** `sandboxed-source-and-local-only` (inspeksi kode sumber *read-only* + pengecekan CVE dependensi via referensi publik; **tidak ada kode target yang dieksekusi** karena host Windows tidak menyediakan kontrol *sandbox* OS yang dipersyaratkan: *isolated loopback network namespace*, *read-only mounts*, pembatasan disk/`RLIMIT_FSIZE`, dan *descriptor promotion* `O_NOFOLLOW`; berkas `.secrets/.env` juga tidak dibaca sesuai aturan keamanan).

> [!IMPORTANT]
> **Status Bukti (`Needs Validation`):** Seluruh 37 temuan berakar kuat pada kode sumber (`trace` & `evidence` terverifikasi di baris kode nyata), namun berstatus **`needs_validation`** karena pembuktian runtime/deployment terhalang ketiadaan *sandbox* OS pada Windows serta konfigurasi `.secrets/.env` / reverse proxy yang berada di luar repositori. Sesuai metodologi audit, tidak ada tingkat keparahan final (`confirmed`) yang ditetapkan sebelum validasi lokal/deployment aman dijalankan; kolom **Prioritas Dampak Sumber** di bawah menunjukkan estimasi risiko arsitektural untuk membantu prioritas perbaikan.

---

## 1. Ringkasan Postur Keamanan

Aplikasi **SoleMate** (FastAPI + Jinja2 + SQLAlchemy + model ML `scikit-learn`/`joblib`/`NLTK`) telah memiliki fondasi kontrol akses yang baik pada beberapa batas inti:
- Registrasi publik (`POST /api/auth/register`) mengunci `role="user"`, dan seluruh endpoint admin memakai dependensi `require_admin` yang memverifikasi peran dari database.
- Checkout (`POST /api/orders/checkout`) menghitung harga dan total di sisi server dari tabel `Product`, menolak item duplikat, dan memisahkan status pembayaran (`awaiting_payment`) dari verifikasi admin (`verify-payment`).
- Pengunggahan foto produk (`POST /api/products/upload-image`) memvalidasi ekstensi/MIME, membatasi ukuran (`5 MB`) dan resolusi (`20 MP`), serta melakukan re-encoding Pillow dengan nama berkas UUID.
- Pembangun DOM sisi klien (`el()` di `app/static/shared/api.js`) menggunakan `document.createTextNode`, dan pencarian ulasan admin meng-escape wildcard `LIKE`.

Namun, audit mengidentifikasi **37 celah yang memerlukan validasi dan perbaikan**, terutama pada:
1. **Manajemen Sesi & Autentikasi (`A07:2025`, `A01:2025`, `A04:2025`)**: JWT disimpan ganda di `localStorage` (`sm_token`, melemahkan cookie `HttpOnly`), tidak ada pencabutan JWT di server saat *logout*, `GET /logout` memicu *logout CSRF* dan desinkronisasi `cookie` vs `localStorage`, tidak ada *rate limiting*/*lockout* pada `/login` & `/register` (risiko *brute-force* & *bcrypt CPU DoS*), serta pemotongan diam-diam *password* `bcrypt` pada 72 byte.
2. **Deserialisasi ML & Ketersediaan Layanan (`A08:2025`, `A06:2025`, `A10:2025`)**: seluruh inferensi ML memanggil `joblib.load()` (basis *pickle*) tanpa verifikasi integritas/SHA-256; `refresh_customer_clusters()` melakukan *N+1 query* + `joblib.load()` berulang di dalam loop per pelanggan; korpora NLTK `wordnet`/`omw-1.4` belum terpasang di `Dockerfile` sehingga ulasan bintang 2–4 memicu `RuntimeError` (HTTP 500) yang tidak tertangani.
3. **Konfigurasi Deployment, Container & Rantai Pasok (`A02:2025`, `A03:2025`, `A04:2025`)**: tidak ada `.dockerignore` (berisiko menyalin `.secrets/.env` dan `solemate_dev.db` ke image Docker), `Dockerfile` berjalan sebagai `root` dan merujuk `requirements.txt` / `uv` yang tidak tersedia, `docker-compose.yml` menanamkan `POSTGRES_PASSWORD: admin`, `.gitignore` mengomentari `# .secrets/.env`, dan `app/main.py` tidak memasang *security headers* (`CSP`, `X-Frame-Options`, `TrustedHostMiddleware`).

---

## 2. Pemetaan OWASP Top 10:2025

| Kategori OWASP Top 10:2025 | Jumlah Temuan | ID Temuan Terkait | Ringkasan Celah Utama |
|---|---:|---|---|
| **A01:2025 – Broken Access Control** | 5 | `AUTH-03`, `AUTH-04`, `COMM-01`, `ADMIN-01` (+ lintas komponen) | `GET /logout` tanpa proteksi CSRF, endpoint API ber-cookie tanpa token CSRF/cek `Origin`, ulasan masih dapat dibaca/dikirim pada produk nonaktif (`is_active=False`), paparan metrik per pelanggan di `/api/admin/clusters`. |
| **A02:2025 – Security Misconfiguration** | 11 | `AUTH-05`, `AUTH-08`, `COMM-02`, `UI-01`, `DEP-01` s.d. `DEP-07` | Tidak ada *security headers* (`X-Frame-Options`, `CSP`, `HSTS`) & `TrustedHostMiddleware`, cookie `Secure` nonaktif di mode non-produksi/`debug`, `UPLOAD_DISABLED` diabaikan, `/docs` & `/health` terbuka, `Dockerfile` tanpa `.dockerignore` & berjalan sebagai `root`, `.gitignore` mengomentari `.secrets/.env`, DDL startup tanpa Alembic. |
| **A03:2025 – Software Supply Chain Failures** | 5 | `DEP-02`, `DEP-03`, `SUP-01`, `SUP-02`, `SUP-03` | `Pillow` dipakai tanpa deklarasi di `pyproject.toml`, `passlib` tidak terawat memaksa `bcrypt<4.1`, `Dockerfile` gagal sinkron dengan `uv.lock`/`requirements.txt`, `@import` Google Fonts eksternal tanpa SRI. *(Lihat juga bagian CVE Dependensi di bawah.)* |
| **A04:2025 – Cryptographic Failures** | 5 | `AUTH-02`, `AUTH-07`, `AUTH-08`, `DEP-04`, `DEP-07` | Pemotongan `bcrypt` 72 byte vs batas skema 128 karakter, `Settings.secret_key` tanpa validasi entropi/placeholder, kredensial DB `admin` *hardcoded* di `docker-compose.yml`, risiko kebocoran `.secrets/.env` akibat `.gitignore` & missing `.dockerignore`. |
| **A05:2025 – Injection** | 1 | `COMM-05` | `ProductIn.image_url` tanpa validasi skema/asal URL atau batas panjang, dirender langsung ke `<img src>` di template Jinja2 dan JS. *(Catatan: ORM SQLAlchemy dan helper `el()` berbasis `createTextNode` mencegah SQLi dan HTML XSS langsung pada teks ulasan/nama.)* |
| **A06:2025 – Insecure Design** | 11 | `AUTH-06`, `COMM-03`, `COMM-05` s.d. `COMM-09`, `ML-02`, `ML-03`, `ML-05`, `ADMIN-02`, `DEP-06`, `UI-01` | Tidak ada *rate limiting*/kuota pada login, ulasan tanpa verifikasi pembelian, penguncian stok tanpa batas waktu pada pesanan `awaiting_payment`, *race condition* stok di SQLite (`with_for_update` no-op), file unggahan yatim tak terhapus, `N+1` + `joblib.load` berulang di klastering/prediksi, kueri `.all()` tak terbatas. |
| **A07:2025 – Authentication Failures** | 7 | `AUTH-01` s.d. `AUTH-07`, `AUTH-09` | JWT tidak dicabut saat *logout*, `localStorage` menyimpan JWT melemahkan `HttpOnly`, desinkronisasi `GET /logout`, tanpa *rate limit*/*lockout*, enumerasi email (HTTP 409 & *timing* `bcrypt`). |
| **A08:2025 – Software or Data Integrity Failures** | 2 | `ML-01`, `SUP-01` | Deserialisasi *pickle* via `joblib.load()` pada 4 berkas `.joblib` tanpa verifikasi tanda tangan/SHA-256, serta CSS eksternal tanpa SRI. |
| **A09:2025 – Security Logging and Alerting Failures** | 0 (Catatan Hardening) | *(Dicatat pada bagian Hardening)* | Tidak ada pencatatan terstruktur (*audit log*) untuk kegagalan login berulang, verifikasi pembayaran, atau perubahan produk admin; pemantauan operasional tidak terlihat di kode sumber. |
| **A10:2025 – Mishandling of Exceptional Conditions** | 4 | `COMM-04`, `COMM-05`, `COMM-10`, `ML-04` | `LookupError`/`RuntimeError` NLTK korpora hilang menyebabkan HTTP 500 pada ulasan bintang 2–4; mutasi `warnings.simplefilter` global tidak *thread-safe* saat unggah gambar; duplikasi worker status pesanan di `GET /api/orders`; `image_url` > 500 karakter berisiko `DataError` PostgreSQL. |

---

## 3. Audit CVE Dependensi & Base Image (`uv.lock`, `pyproject.toml`, `Dockerfile`, `docker-compose.yml`)

Pemeriksaan dilakukan terhadap versi terkunci di `uv.lock`, deklarasi `pyproject.toml`, serta image di `Dockerfile` dan `docker-compose.yml` menggunakan referensi penasihat keamanan publik (2024–2026):

| Paket / Komponen | Versi di Proyek | Status CVE (2024–2026) | Referensi CVE Relevan | Catatan & Rekomendasi |
|---|---|---|---|---|
| **starlette** | `1.10.0` (`uv.lock`) | Terpatch terhadap CVE yang diperiksa | `CVE-2026-48710` (fix `>=1.0.1`), `CVE-2026-48817` (fix `>=1.1.0`), `CVE-2026-54282`/`54283` | Versi `1.10.0` sudah di atas versi perbaikan; tetap pantau pembaruan minor. |
| **fastapi** | `0.165.0` (`uv.lock`) | Terpatch (bergantung pada Starlette `1.10.0`) | Mengikuti CVE Starlette & `python-multipart` | `pyproject.toml:21` memakai batas longgar `>=0.110,<1.0`; pastikan selalu sinkron dari `uv.lock`. |
| **python-multipart** | `0.0.34` (`uv.lock`) | Terpatch terhadap CVE yang diperiksa | `CVE-2026-42561` (fix `>=0.0.27`), `CVE-2026-53539` (fix `>=0.0.30`), `CVE-2026-24486` | `0.0.34` sudah memuat perbaikan DoS parser querystring/multipart; `pyproject.toml:49` masih `>=0.0.9`. |
| **h11** | `0.16.0` (`uv.lock`) | Terpatch | `CVE-2025-43859` (HTTP Request Smuggling, fix `>=0.16.0`) | Sudah pada versi aman `0.16.0`. |
| **jinja2** | `3.1.6` (`uv.lock`) | Terpatch | `CVE-2025-27516` (Sandbox bypass via `\|attr`, fix `>=3.1.6`) | Sudah pada `3.1.6`; `pyproject.toml:24` masih `>=3.1`. |
| **pyjwt** | `2.15.1` (`uv.lock`) | Terpatch | `CVE-2026-102268`, `CVE-2026-103001`, `CVE-2026-48525`, `CVE-2026-32597`, `CVE-2024-53861` (fix `>=2.15.0`) | Sudah terkunci di `2.15.1` (`>=2.15.0`). |
| **cryptography** | `50.0.2` (`uv.lock`) | Terpatch | `CVE-2026-34073` (fix `>=46.0.6`), `CVE-2024-26130` (fix `>=42.0.4`) | Sudah pada `50.0.2`. |
| **pillow** | `13.0.0` (`uv.lock`) | Terpatch, **tetapi tidak dideklarasikan di `pyproject.toml`** | `CVE-2026-96639`, `CVE-2026-112900`, `CVE-2026-112393`, `CVE-2026-128066` (patch di `13.0.0`) | **Perhatian:** `pillow` tidak ada di `pyproject.toml` (`SUP-01`), sehingga instalasi tanpa `uv.lock` berisiko menarik versi rentan atau gagal impor. |
| **nltk** | `3.10.4` (`uv.lock`) | Terpatch | `CVE-2026-54293`, `CVE-2026-62385`, `CVE-2026-129223`, `CVE-2026-129224` (fix `>=3.10.4`) | Sudah pada `3.10.4`. |
| **urllib3** & **requests** | `urllib3==2.8.0`, `requests==2.34.2` | Terpatch | `CVE-2026-97687`/`97689` (`urllib3>=2.8.0`), `CVE-2024-47081` (`requests>=2.32.4`) | Kedua paket sudah pada versi terpatch. |
| **reportlab** & **scikit-learn** | `5.1.2`, `1.6.1` | Tidak ada CVE aktif untuk versi terkunci ini | Historis: `CVE-2023-33733` (ReportLab), `CVE-2024-5206` (scikit-learn `<1.5.0`) | Versi saat ini aman dari CVE historis tersebut. |
| **passlib** & **bcrypt** | `passlib==1.9.5`, `bcrypt==4.0.1` | **Risiko rantai pasok / paket usang** | `passlib` upstream berhenti terawat; `pyproject.toml:11` mengunci `bcrypt<4.1` | Migrasi ke `bcrypt` langsung (`>=4.1`) atau `pwdlib` (`argon2id`). |
| **python:3.11-slim** & **postgres:16** | Tag mengambang (*unpinned*) di `Dockerfile:1` & `docker-compose.yml:3` | **`Needs Validation`** (bergantung pada digest saat build/pull) | CVE PostgreSQL 16 (mis. `CVE-2026-6460`, `CVE-2026-116304`, `CVE-2026-120152`, fix di `16.16+`) & paket Debian `slim` | Kunci tag/digest image spesifik (mis. `postgres:16.16-alpine` / SHA256 digest) dan pindai image dengan Trivy/Grype setelah `Dockerfile` diperbaiki. |

---

## 4. Ringkasan Pemetaan CWE

- **CWE-20** (Improper Input Validation): `COMM-05`, `COMM-07`, `ML-05`
- **CWE-79** (Cross-site Scripting / Unsafe URL Sink): `COMM-05`
- **CWE-200 / CWE-213 / CWE-538** (Information Exposure / Build Context Leak): `ADMIN-01`, `DEP-02`, `DEP-05`
- **CWE-204 / CWE-208** (Response & Timing Discrepancy / User Enumeration): `AUTH-09`
- **CWE-248 / CWE-703 / CWE-755** (Uncaught Exception / Improper Check): `ML-04`
- **CWE-250 / CWE-269** (Execution with Unnecessary Privileges — Root Container): `DEP-01`
- **CWE-284 / CWE-636 / CWE-639** (Improper Access Control / Soft-Delete Bypass): `COMM-01`, `COMM-02`
- **CWE-307** (Improper Restriction of Excessive Authentication Attempts): `AUTH-06`
- **CWE-312 / CWE-319 / CWE-798 / CWE-321** (Hardcoded/Cleartext Secrets & Weak Key): `AUTH-08`, `DEP-04`, `DEP-07`
- **CWE-328 / CWE-916** (Bcrypt 72-Byte Truncation): `AUTH-07`
- **CWE-352** (Cross-Site Request Forgery): `AUTH-03`, `AUTH-04`
- **CWE-353 / CWE-829** (Untrusted Third-Party Resource Without SRI): `SUP-03`
- **CWE-362** (Race Condition): `COMM-04`, `COMM-06`, `COMM-10`
- **CWE-400 / CWE-459 / CWE-770 / CWE-1050** (Resource Exhaustion / Unbounded Allocation / N+1): `ADMIN-02`, `AUTH-06`, `COMM-03`, `COMM-09`, `COMM-10`, `ML-02`, `ML-03`, `UI-01`
- **CWE-502** (Deserialization of Untrusted Data — `joblib.load`): `ML-01`
- **CWE-522 / CWE-922** (Insecure Storage of JWT in `localStorage`): `AUTH-02`
- **CWE-613 / CWE-614** (Insufficient Session Expiration & Conditional `Secure` Cookie): `AUTH-01`, `AUTH-03`, `AUTH-05`
- **CWE-664 / CWE-1188** (Insecure Initialization / Startup DDL & Broken Manifest): `COMM-02`, `DEP-03`, `DEP-05`, `DEP-06`
- **CWE-693 / CWE-942 / CWE-1021** (Missing Security Headers & Clickjacking): `UI-01`
- **CWE-799 / CWE-840** (Business Logic / Review Spam / Cancelled Orders in ML): `COMM-08`, `COMM-09`, `ML-05`
- **CWE-1104 / CWE-1357** (Unmaintained / Undeclared Dependencies): `DEP-03`, `SUP-01`, `SUP-02`

---

## 5. Daftar Temuan (`Needs Validation` — Terverifikasi pada Kode Sumber)

| ID | Prioritas Dampak Sumber | Judul Temuan | CWE | OWASP Top 10:2025 | Lokasi Utama |
|---|---|---|---|---|---|
| `ML-01` | Tinggi | Deserialisasi *pickle* via `joblib.load()` tanpa verifikasi integritas | CWE-502 | A08:2025 | `app/routers/predictions.py:29`, `ai_model/inference/*.py` |
| `ML-02` | Tinggi | `joblib.load()` per pelanggan & *N+1 query* di `refresh_customer_clusters()` | CWE-400, CWE-770, CWE-1050 | A06:2025 | `ai_model/inference/clustering.py:15,32-43` |
| `ML-04` | Tinggi | Korpora NLTK hilang memicu `RuntimeError` (HTTP 500) pada ulasan bintang 2–4 | CWE-248, CWE-755 | A10:2025 | `ai_model/inference/comments_segmenting.py:114`, `Dockerfile:1` |
| `AUTH-06` | Tinggi | Tanpa *rate limit* / *lockout* dan batas panjang sandi di login (risiko *brute-force* & *bcrypt DoS*) | CWE-307, CWE-400, CWE-770 | A07:2025, A06:2025 | `app/routers/auth.py:49`, `app/schemas/auth.py:16` |
| `COMM-06` | Tinggi | *Race condition* stok saat checkout pada SQLite (`with_for_update()` no-op) | CWE-362 | A06:2025 | `app/routers/orders.py:33,58`, `app/models/product.py:13` |
| `DEP-02` | Tinggi | Tidak adanya `.dockerignore` membocorkan `.secrets/.env` & DB lokal ke image Docker | CWE-200, CWE-538 | A02:2025, A03:2025 | `Dockerfile:6` |
| `DEP-03` | Tinggi | `Dockerfile` merujuk `requirements.txt` & biner `uv` yang tidak ada | CWE-1188, CWE-1357 | A02:2025, A03:2025 | `Dockerfile:4-5,8` |
| `DEP-04` | Tinggi | Kredensial PostgreSQL `admin` *hardcoded* & port HTTP tak terenkripsi di `docker-compose.yml` | CWE-798, CWE-319 | A04:2025, A02:2025 | `docker-compose.yml:7,14,17` |
| `DEP-07` | Tinggi | `.gitignore` mengomentari `# .secrets/.env` dan `# ai_model/artifacts/*` | CWE-312, CWE-798 | A04:2025, A02:2025 | `.gitignore:4-5` |
| `AUTH-01` | Sedang | Token JWT tidak dicabut di server saat *logout* | CWE-613 | A07:2025 | `app/routers/auth.py:63-66`, `authorization/auth.py:50-61` |
| `AUTH-02` | Sedang | JWT dikembalikan di JSON dan disimpan di `localStorage`, melemahkan cookie `HttpOnly` | CWE-922, CWE-522 | A04:2025, A07:2025 | `app/routers/auth.py:60`, `app/static/auth/auth.js:12` |
| `AUTH-03` | Sedang | `GET /logout` memicu *logout CSRF* dan desinkronisasi cookie vs `localStorage` | CWE-352, CWE-613 | A01:2025, A07:2025 | `app/routers/pages.py:126-130`, `app/static/shared/api.js:81` |
| `AUTH-04` | Sedang | Endpoint API ber-cookie (`PATCH /api/auth/me`, `POST /logout`) tanpa token CSRF / cek `Origin` | CWE-352 | A01:2025 | `authorization/auth.py:38-47`, `app/routers/auth.py:74` |
| `AUTH-05` | Sedang | Flag `Secure` cookie nonaktif kecuali `environment == "production"` dan `not debug` | CWE-614 | A02:2025, A07:2025 | `app/routers/auth.py:24`, `authorization/settings.py:7-8` |
| `AUTH-07` | Sedang | Pemotongan sandi `bcrypt` diam-diam pada 72 byte vs batas skema 128 karakter | CWE-328, CWE-916 | A04:2025, A07:2025 | `app/schemas/auth.py:8`, `authorization/auth.py:17` |
| `AUTH-08` | Sedang | `Settings.secret_key` tanpa validasi panjang/entropi minimum atau penolakan placeholder | CWE-798, CWE-321 | A02:2025, A04:2025 | `authorization/settings.py:9`, `.secrets/.env.example:4` |
| `AUTH-09` | Sedang | Enumerasi surel akun via respons 409 saat registrasi & *timing* `bcrypt` saat login | CWE-204, CWE-208 | A07:2025 | `app/routers/auth.py:32,52` |
| `COMM-01` | Sedang | *Bypass* status nonaktif (`is_active=False`) pada endpoint ulasan produk | CWE-284, CWE-639 | A01:2025 | `app/routers/reviews.py:34,112` |
| `COMM-02` | Sedang | Pengaturan `UPLOAD_DISABLED` di `.env.example` diabaikan oleh endpoint unggah foto | CWE-1188, CWE-284 | A02:2025 | `.secrets/.env.example:10`, `app/routers/products.py:38` |
| `COMM-03` | Sedang | Berkas unggahan yatim tak terbatas dan tidak dibersihkan saat pembaruan/penghapusan produk | CWE-400, CWE-459 | A06:2025 | `app/routers/products.py:109`, `app/routers/admin.py:36` |
| `COMM-05` | Sedang | `ProductIn.image_url` tanpa validasi skema URL maupun batas `max_length=500` | CWE-20, CWE-79, CWE-829 | A05:2025, A06:2025, A10:2025 | `app/schemas/product.py:10`, `app/templates/public/catalog.html:38` |
| `COMM-08` | Sedang | Ulasan produk tanpa verifikasi pembelian atau batas duplikasi (spam & amplifikasi ML) | CWE-799, CWE-840 | A06:2025 | `app/routers/reviews.py:27`, `app/services/review_service.py:7` |
| `COMM-09` | Sedang | Penguncian stok tak terbatas oleh pesanan `awaiting_payment` tanpa kedaluwarsa | CWE-770, CWE-840 | A06:2025 | `app/routers/orders.py:51,58` |
| `ML-03` | Sedang | `joblib.load()` berulang pada setiap request di `/api/prediksi` & `/api/recommendations/me` | CWE-400, CWE-770 | A06:2025 | `app/routers/predictions.py:29`, `ai_model/inference/classification.py:13` |
| `ADMIN-02` | Sedang | Kueri `.all()` tak terbatas di dashboard admin, riwayat prediksi, dan worker pesanan | CWE-400, CWE-770 | A06:2025 | `app/routers/admin.py:22`, `app/routers/predictions.py:70` |
| `UI-01` | Sedang | Tidak ada *security headers* (`X-Frame-Options`, `CSP`), kebijakan CORS, atau `TrustedHostMiddleware` | CWE-1021, CWE-693, CWE-942 | A02:2025, A06:2025 | `app/main.py:19`, `app/routers/pages.py:18` |
| `DEP-01` | Sedang | Container Docker berjalan sebagai pengguna `root` tanpa direktif `USER` | CWE-250, CWE-269 | A02:2025 | `Dockerfile:1-8` |
| `DEP-06` | Sedang | `Base.metadata.create_all` & `ALTER TABLE` dijalankan saat startup tanpa migrasi Alembic | CWE-664, CWE-1188 | A02:2025, A06:2025 | `app/main.py:30-54` |
| `SUP-01` | Sedang | `Pillow` diimpor di runtime tanpa dideklarasikan di `pyproject.toml` | CWE-1357, CWE-1104 | A03:2025 | `app/routers/products.py:10`, `pyproject.toml:10-61` |
| `SUP-02` | Sedang | Dependensi `passlib` tidak terawat memaksa pembatasan `bcrypt<4.1` | CWE-1104, CWE-1357 | A03:2025 | `pyproject.toml:11,36`, `authorization/auth.py:13` |
| `COMM-04` | Rendah | Mutasi filter `warnings` global yang tidak *thread-safe* saat unggah gambar konkuren | CWE-362 | A10:2025 | `app/routers/products.py:39,68` |
| `COMM-07` | Rendah | Input hanya spasi (*whitespace*) lolos validasi `min_length` pada alamat & komentar | CWE-20 | A06:2025 | `app/schemas/order.py:11`, `app/routers/orders.py:50` |
| `COMM-10` | Rendah | Eksekusi ganda `advance_due_order_statuses` di `GET /api/orders` & thread 1 detik | CWE-362, CWE-400 | A10:2025 | `app/routers/orders.py:84`, `app/main.py:174` |
| `ML-05` | Rendah | Pesanan berstatus `cancelled` ikut dihitung dalam profil rekomendasi ML | CWE-840, CWE-20 | A06:2025 | `app/routers/recommendations.py:23-29` |
| `ADMIN-01` | Rendah | Endpoint `/api/admin/clusters` memaparkan metrik transaksi rinci per `user_id` | CWE-200, CWE-213 | A01:2025 | `ai_model/inference/clustering.py:44-51` |
| `DEP-05` | Rendah | Dokumentasi `/docs`, `/redoc`, `/openapi.json` aktif tanpa syarat & `/health` membuka `environment` | CWE-200, CWE-1188 | A02:2025 | `app/main.py:19-23,189-191` |
| `SUP-03` | Rendah | `@import` eksternal Google Fonts di `base.css` tanpa SRI atau *self-hosting* | CWE-829, CWE-353 | A03:2025, A08:2025 | `app/static/shared/base.css:1` |

*(Detail teknis lengkap, jejak baris kode, dan rencana validasi tersedia di [FINDINGS-DETAIL.md](file:///e:/Nando%20-%20Kuliah/uas/audits/FINDINGS-DETAIL.md).)*

---

## 6. Catatan Hardening & Pola Positif

### Pola Keamanan Positif yang Sudah Ada
- **Penguncian Peran Server-Side:** `POST /api/auth/register` mengunci `role="user"`, `ProfileUpdateIn` membatasi pembaruan profil, dan `require_admin` memeriksa `user.role` langsung dari database (`authorization/auth.py:89-94`).
- **Integritas Harga & Transaksi:** `POST /api/orders/checkout` menolak `product_id` duplikat dan menghitung harga langsung dari `Product.price`; `verify-payment` dan `cancel` memakai pembaruan atomik bersyarat (`WHERE id AND status = 'awaiting_payment'`).
- **Redaksi Sentimen & Escaping:** Endpoint ulasan pelanggan tidak mengekspos `sentiment`; pencarian admin meng-escape karakter `LIKE` (`\`, `%`, `_`); `el()` menggunakan `createTextNode` untuk mencegah injeksi HTML.
- **Validasi Upload & PDF:** `upload-image` memvalidasi format nyata dan melakukan re-encoding Pillow; `sales_report()` membatasi baris PDF hingga 500 entri.

### Catatan Hardening Tambahan
- **Logging & Alerting (`A09:2025`):** Tambahkan pencatatan audit terstruktur untuk kegagalan autentikasi berulang, verifikasi pembayaran, perubahan stok/produk admin, serta ekspor laporan PDF.
- **Klaim JWT & Skrip Admin:** Tambahkan klaim `iss`, `aud`, `iat`, dan `jti` pada JWT; gunakan `getpass` atau variabel lingkungan di `scripts/create_admin.py` alih-alih argumen CLI `--password`.
- **Konsistensi Frontend:** Gunakan `encodeURIComponent(productId)` di `app/static/user/user.js` dan hapus opsi kategori `'formal'` yang tidak didukung di UI.

---

## 7. Ringkasan Cakupan (*Coverage Ledger*)

- **Total Unit Cakupan:** `13` unit deterministik di 5 subsistem (`auth-session`, `commerce-api`, `admin-reporting-ml`, `browser-ui`, `deploy-supply-chain`, plus `cross-cutting`).
- **Status Unit:** `13` unit berstatus `candidate` (seluruhnya terhubung ke 37 *fingerprint* unik di `findings.json`); `0` `planned`; `0` `blocked`; `0` `deferred`; `0` `out_of_scope`.
- **Hasil Coverage Critic:** `Post-Wave Coverage Critic` mengembalikan `stop: true` (`missing_units: []`, `reassign_ids: []`).
- **Batas Cakupan:** Berkas `.secrets/.env` tidak diinspeksi, dan pengujian dinamis/runtime tidak dijalankan karena host Windows tidak memiliki *sandbox* OS terisolasi.
