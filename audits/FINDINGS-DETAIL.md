# Detail Teknis Temuan Audit Keamanan — SoleMate

Dokumen ini berisi rincian teknis seluruh **37 temuan terverifikasi di kode sumber** (status: `needs_validation` karena pembuktian runtime terhalang ketiadaan *sandbox* OS pada host Windows dan tidak dibacanya `.secrets/.env`). Setiap entri mencakup pemetaan **CWE**, **OWASP Top 10:2025**, jejak kode sumber (`file:line`), *blocker*, rencana validasi lokal/deployment yang aman, serta rekomendasi perbaikan minimal.

---

## A. Autentikasi, Sesi & Kriptografi (`AUTH`)

### 1. `AUTH-01` — Token JWT Tidak Dicabut di Server Saat Logout
- **Fingerprint:** `auth-jwt-no-revocation-on-logout`
- **CWE:** `CWE-613` (*Insufficient Session Expiration*)
- **OWASP Top 10:2025:** `A07:2025 – Authentication Failures`
- **Jejak Kode:**
  - `authorization/auth.py:27-35` (`create_access_token` hanya menyertakan `sub`, `role`, `exp` tanpa `jti` atau `token_version`)
  - `app/routers/auth.py:63-66` (`POST /api/auth/logout` hanya memanggil `response.delete_cookie`)
  - `authorization/auth.py:50-61` (`_resolve_user_from_token` hanya memeriksa tanda tangan HS256, `exp`, dan `user.is_active`)
- **Blocker:** Eksekusi target terhalang ketiadaan *sandbox* OS pada Windows.
- **Rencana Validasi:** Tangkap JWT pengguna uji di *sandbox* terisolasi, panggil `POST /api/auth/logout`, lalu kirim ulang JWT via header `Authorization: Bearer` ke `GET /api/auth/me` untuk mengonfirmasi HTTP 200 masih dikembalikan.
- **Perbaikan Minimal:** Tambahkan kolom `token_version` pada model `User` dan klaim `token_version` / `jti` pada JWT; naikkan `token_version` saat *logout* dan tolak token yang versinya tidak cocok di `_resolve_user_from_token`.

### 2. `AUTH-02` — JWT Disimpan di `localStorage`, Melemahkan Cookie `HttpOnly`
- **Fingerprint:** `auth-token-in-localstorage-defeats-httponly`
- **CWE:** `CWE-922`, `CWE-522`
- **OWASP Top 10:2025:** `A04:2025 – Cryptographic Failures`, `A07:2025 – Authentication Failures`
- **Jejak Kode:**
  - `app/routers/auth.py:58-60` (mengembalikan `access_token` dalam respons JSON `TokenOut` bersamaan dengan cookie `HttpOnly`)
  - `app/static/auth/auth.js:12-13` (`localStorage.setItem("sm_token", d.access_token)`)
  - `app/static/shared/api.js:81-84` & `app/static/admin/admin.js:350-352` (membaca `sm_token` dan mengirimkannya via header `Authorization: Bearer`)
- **Blocker:** Eksekusi browser/server terhalang ketiadaan *sandbox* OS.
- **Rencana Validasi:** Masuk lewat `/login` di peramban uji terisolasi dan periksa `window.localStorage.getItem("sm_token")`.
- **Perbaikan Minimal:** Hapus penyimpanan `sm_token` di `localStorage` dan andalkan sepenuhnya cookie `HttpOnly; SameSite=Lax; Secure` untuk autentikasi peramban (hilangkan `access_token` dari respons login web jika tidak dibutuhkan klien non-browser).

### 3. `AUTH-03` — `GET /logout` Memicu Logout CSRF dan Desinkronisasi `cookie` vs `localStorage`
- **Fingerprint:** `auth-logout-get-csrf-and-desync`
- **CWE:** `CWE-352`, `CWE-613`
- **OWASP Top 10:2025:** `A01:2025 – Broken Access Control`, `A07:2025 – Authentication Failures`
- **Jejak Kode:**
  - `app/routers/pages.py:126-130` (`@router.get("/logout")` menghapus cookie `solemate_access_token` dan melakukan redirect 302)
  - `app/templates/partials/403.html:26` (menautkan `/logout`)
  - `authorization/auth.py:38-47` (`_extract_token` memprioritaskan `Authorization: Bearer` di atas cookie)
- **Blocker:** Pengujian navigasi peramban terhalang ketiadaan *sandbox* OS.
- **Rencana Validasi:** Akses `GET /logout` setelah login di peramban uji lokal, lalu periksa bahwa `localStorage.sm_token` tetap aktif dan memanggil API dengan status 200.
- **Perbaikan Minimal:** Hapus `GET /logout` yang mengubah status; gunakan `POST /api/auth/logout` dengan proteksi CSRF dan pastikan klien membersihkan `localStorage` saat *logout*.

### 4. `AUTH-04` — Endpoint API Ber-Cookie Tanpa Token CSRF atau Validasi `Origin`
- **Fingerprint:** `auth-cookie-csrf-missing-on-api`
- **CWE:** `CWE-352`
- **OWASP Top 10:2025:** `A01:2025 – Broken Access Control`
- **Jejak Kode:**
  - `authorization/auth.py:38-47` (`_extract_token` menerima cookie `solemate_access_token`)
  - `app/routers/auth.py:63-66,74-86` (`POST /api/auth/logout`, `PATCH /api/auth/me` serta seluruh endpoint mutasi lain bila diakses via cookie)
- **Blocker:** Ketiadaan *sandbox* OS dan topologi subdomain produksi tidak terlihat di repositori.
- **Rencana Validasi:** Uji permintaan *cross-site* dan *same-site subdomain* dengan hanya cookie sesi; periksa apakah subdomain tidak tepercaya berbagi `eTLD+1` dengan domain aplikasi.
- **Perbaikan Minimal:** Terapkan token anti-CSRF (*double-submit cookie* atau *synchronizer token*) serta validasi header `Origin`/`Referer` pada permintaan mutasi yang diautentikasi via cookie.

### 5. `AUTH-05` — Flag `Secure` Cookie Nonaktif di Luar `environment == "production"` & `not debug`
- **Fingerprint:** `auth-cookie-secure-flag-conditional`
- **CWE:** `CWE-614`
- **OWASP Top 10:2025:** `A02:2025 – Security Misconfiguration`, `A07:2025 – Authentication Failures`
- **Jejak Kode:**
  - `app/routers/auth.py:24` (`secure=(settings.environment == "production" and not settings.debug)`)
  - `authorization/settings.py:7-8` (`environment: str = "development"`, `debug: bool = False`)
  - `.secrets/.env.example:2-3` (`ENVIRONMENT=development`, `DEBUG=true`)
- **Blocker:** `.secrets/.env` tidak dibaca; header `Set-Cookie` runtime tidak diamati.
- **Rencana Validasi:** Periksa header `Set-Cookie` pada `POST /api/auth/login` di lingkungan target dan pastikan `ENVIRONMENT=production` serta `DEBUG=false` aktif.
- **Perbaikan Minimal:** Aktifkan `secure=True` secara default (kecuali dimatikan secara eksplisit untuk `localhost` lokal) dan pastikan produksi berjalan di balik HTTPS.

### 6. `AUTH-06` — Tanpa Rate Limiting / Lockout dan Batas Panjang Sandi pada Login (Brute-Force & Bcrypt DoS)
- **Fingerprint:** `auth-login-no-rate-limit-bcrypt-dos`
- **CWE:** `CWE-307`, `CWE-400`, `CWE-770`
- **OWASP Top 10:2025:** `A07:2025 – Authentication Failures`, `A06:2025 – Insecure Design`
- **Jejak Kode:**
  - `app/routers/auth.py:30-60` (`register` dan `login` tanpa pembatasan laju atau penguncian akun)
  - `app/schemas/auth.py:16` (`LoginIn.password: str` tanpa `max_length`)
  - `authorization/auth.py:23-24` (`verify_password` mengeksekusi `bcrypt` secara sinkron)
- **Blocker:** Ketiadaan *sandbox* OS dan konfigurasi *rate-limit* reverse proxy tidak terlihat di repositori.
- **Rencana Validasi:** Kirim >20 permintaan login gagal di *sandbox* terisolasi dan periksa aturan *rate-limiting* pada reverse proxy/WAF.
- **Perbaikan Minimal:** Tambahkan `max_length=128` pada `LoginIn.password` dan terapkan pembatasan laju per IP/akun serta *exponential backoff* pada endpoint `/api/auth/login` dan `/api/auth/register`.

### 7. `AUTH-07` — Pemotongan Diam-Diam `bcrypt` pada 72 Byte vs Skema 128 Karakter
- **Fingerprint:** `auth-bcrypt-72-byte-silent-truncation`
- **CWE:** `CWE-328`, `CWE-916`
- **OWASP Top 10:2025:** `A04:2025 – Cryptographic Failures`, `A07:2025 – Authentication Failures`
- **Jejak Kode:**
  - `app/schemas/auth.py:8` (`password: str = Field(min_length=10, max_length=128)`)
  - `authorization/auth.py:13,17-24` (`CryptContext(schemes=["bcrypt"])`)
  - `pyproject.toml:11` (`bcrypt<4.1`)
- **Blocker:** Ketiadaan *sandbox* OS untuk uji registrasi/login 90 karakter.
- **Rencana Validasi:** Daftarkan pengguna dummy dengan sandi 90 karakter dan uji login dengan 72 byte pertama saja di lingkungan terisolasi.
- **Perbaikan Minimal:** Batasi panjang sandi maksimum menjadi 72 byte UTF-8 pada validasi skema atau lakukan *pre-hashing* SHA-256 (atau migrasi ke Argon2id).

### 8. `AUTH-08` — `Settings.secret_key` Tanpa Validasi Entropi/Panjang atau Penolakan Placeholder
- **Fingerprint:** `auth-weak-secret-key-unvalidated`
- **CWE:** `CWE-798`, `CWE-321`
- **OWASP Top 10:2025:** `A02:2025 – Security Misconfiguration`, `A04:2025 – Cryptographic Failures`
- **Jejak Kode:**
  - `authorization/settings.py:9` (`secret_key: str` tanpa validator)
  - `.secrets/.env.example:4` (`SECRET_KEY=CHANGE_THIS_TO_A_LONG_RANDOM_SECRET`)
- **Blocker:** `.secrets/.env` tidak dibaca sehingga nilai `SECRET_KEY` aktif tidak diamati.
- **Rencana Validasi:** Verifikasi di lingkungan deployment bahwa `SECRET_KEY` memiliki entropi acak minimal 256-bit (32+ byte) dan bukan nilai contoh.
- **Perbaikan Minimal:** Tambahkan `@field_validator("secret_key")` di `Settings` untuk menolak kunci < 32 karakter dan menolak string placeholder.

### 9. `AUTH-09` — Enumerasi Surel Akun Melalui Respons 409 Registrasi & Timing `bcrypt` Login
- **Fingerprint:** `auth-user-enumeration-register-and-login-timing`
- **CWE:** `CWE-204`, `CWE-208`
- **OWASP Top 10:2025:** `A07:2025 – Authentication Failures`
- **Jejak Kode:**
  - `app/routers/auth.py:32-33` (`HTTPException(409, "Alamat surel sudah terdaftar")`)
  - `app/routers/auth.py:52-57` (`if not user or not verify_password(...)` melewatkan `bcrypt` jika `user` `None`)
- **Blocker:** Ketiadaan *sandbox* OS untuk mengukur perbedaan latensi/respons.
- **Rencana Validasi:** Bandingkan latensi respons login dan kode status registrasi untuk surel terdaftar vs belum terdaftar di *sandbox* terisolasi.
- **Perbaikan Minimal:** Jalankan *dummy hash verification* saat `user is None` pada login untuk menyamakan waktu respons, dan pertimbangkan pesan generik / verifikasi surel saat registrasi bila kebijakan privasi mensyaratkan anti-enumerasi.

---

## B. Alur Bisnis, Produk, Pesanan & Ulasan (`COMM`)

### 10. `COMM-01` — *Bypass* Status Nonaktif (`is_active=False`) pada Endpoint Ulasan Produk
- **Fingerprint:** `commerce-reviews-inactive-product-bypass`
- **CWE:** `CWE-284`, `CWE-639`
- **OWASP Top 10:2025:** `A01:2025 – Broken Access Control`
- **Jejak Kode:**
  - `app/routers/reviews.py:27-35,105-115` (`add_review` & `list_reviews` hanya memeriksa `db.get(Product, product_id)` tanpa mengecek `p.is_active`)
  - Bandingkan `app/routers/products.py:150-152` (menolak produk nonaktif dengan 404 untuk non-admin)
- **Blocker:** Pengujian HTTP/DB tidak dijalankan karena ketiadaan *sandbox* OS.
- **Rencana Validasi:** Nonaktifkan produk dummy sebagai admin, lalu panggil `GET` dan `POST /api/products/{id}/reviews` sebagai pengguna biasa.
- **Perbaikan Minimal:** Tolak akses dengan HTTP 404 pada `add_review` dan `list_reviews` jika `not p.is_active` (kecuali admin untuk endpoint admin).

### 11. `COMM-02` — Pengaturan `UPLOAD_DISABLED` di `.env.example` Diabaikan
- **Fingerprint:** `commerce-upload-disabled-flag-ignored`
- **CWE:** `CWE-1188`, `CWE-284`, `CWE-636`
- **OWASP Top 10:2025:** `A02:2025 – Security Misconfiguration`
- **Jejak Kode:**
  - `.secrets/.env.example:10` (`UPLOAD_DISABLED=true`)
  - `authorization/settings.py:5-17` (`extra="ignore"`, tidak mendeklarasikan `upload_disabled`)
  - `app/routers/products.py:38-42` (`upload_product_image` tidak memeriksa flag penonaktifan unggahan)
- **Blocker:** `.secrets/.env` tidak dibaca dan server tidak dijalankan.
- **Rencana Validasi:** Jalankan aplikasi dengan `UPLOAD_DISABLED=true` di *sandbox* dan kirim `POST /api/products/upload-image`.
- **Perbaikan Minimal:** Deklarasikan `upload_disabled: bool = False` di `Settings` dan tolak permintaan dengan HTTP 403/404 di `upload_product_image` bila bernilai `True`.

### 12. `COMM-03` — Berkas Unggahan Yatim Tak Terbatas & Tidak Dibersihkan
- **Fingerprint:** `commerce-upload-orphaned-files-unbounded`
- **CWE:** `CWE-400`, `CWE-459`
- **OWASP Top 10:2025:** `A06:2025 – Insecure Design`
- **Jejak Kode:**
  - `app/routers/products.py:109-116,169-185` (menulis file UUID ke `uploads/` tanpa kuota direktori atau pembersihan saat diganti)
  - `app/routers/admin.py:36-59` (`delete_product` tidak menghapus berkas gambar terkait)
- **Blocker:** Pengujian sistem berkas terhalang ketiadaan *sandbox* OS.
- **Rencana Validasi:** Unggah gambar dummy lalu perbarui/hapus produk di kontainer terisolasi; amati file yatim tetap berada di `uploads/`.
- **Perbaikan Minimal:** Terapkan batas kuota/jumlah file di direktori `uploads/` dan hapus file lokal lama yang tidak lagi dirujuk saat produk dihapus atau gambarnya diganti.

### 13. `COMM-04` — Mutasi Filter `warnings` Global yang Tidak *Thread-Safe* saat Unggah Gambar
- **Fingerprint:** `commerce-upload-thread-unsafe-warnings`
- **CWE:** `CWE-362`
- **OWASP Top 10:2025:** `A10:2025 – Mishandling of Exceptional Conditions`
- **Jejak Kode:**
  - `app/routers/products.py:39,68-70` (handler sinkron `def` berjalan di threadpool AnyIO sambil memanggil `warnings.catch_warnings()` / `simplefilter`)
- **Blocker:** Uji konkurensi runtime tidak dijalankan.
- **Rencana Validasi:** Kirim permintaan unggah gambar normal dan gambar berdimensi piksel sangat besar secara bersamaan di kontainer terisolasi.
- **Perbaikan Minimal:** Hindari mutasi `warnings.filters` per-request (andalkan pengecekan `width * height > MAX_IMAGE_PIXELS` dan `Image.MAX_IMAGE_PIXELS` yang dikonfigurasi sekali saat startup modul).

### 14. `COMM-05` — `ProductIn.image_url` Tanpa Validasi Skema URL maupun Batas `max_length=500`
- **Fingerprint:** `commerce-product-image-url-unvalidated`
- **CWE:** `CWE-20`, `CWE-79`, `CWE-829`
- **OWASP Top 10:2025:** `A05:2025 – Injection`, `A06:2025 – Insecure Design`, `A10:2025 – Mishandling of Exceptional Conditions`
- **Jejak Kode:**
  - `app/schemas/product.py:10` (`image_url: str = ""` tanpa validator maupun `max_length`)
  - `app/models/product.py:14` (`String(500)`)
  - `app/templates/public/home.html:35`, `catalog.html:38`, `app/static/user/user.js:74`, `app/static/admin/admin.js:82,639`
- **Blocker:** Uji PostgreSQL/browser terhalang ketiadaan *sandbox* OS.
- **Rencana Validasi:** Kirim `POST /api/products` dengan `image_url` eksternal dan >500 karakter di lingkungan terisolasi.
- **Perbaikan Minimal:** Tambahkan `max_length=500` dan validator yang hanya mengizinkan string kosong atau jalur relatif `/static/images/products/...`.

### 15. `COMM-06` — *Race Condition* Stok Checkout di SQLite (`with_for_update()` No-Op)
- **Fingerprint:** `commerce-checkout-sqlite-stock-race`
- **CWE:** `CWE-362`
- **OWASP Top 10:2025:** `A06:2025 – Insecure Design`
- **Jejak Kode:**
  - `app/routers/orders.py:33,58` (`with_for_update()` diabaikan oleh SQLite; pengurangan stok tanpa kondisi atomik)
  - `app/models/product.py:13` (`Product.stock` tanpa `CheckConstraint("stock >= 0")`)
  - `session/database_session.py:5-10` (secara eksplisit mendukung SQLite)
- **Blocker:** Uji konkurensi DB tidak dijalankan.
- **Rencana Validasi:** Jalankan 5 permintaan `POST /api/orders/checkout` secara konkuren pada DB SQLite dengan `stock=1`.
- **Perbaikan Minimal:** Gunakan pembaruan atomik `UPDATE products SET stock = stock - :qty WHERE id = :id AND stock >= :qty AND is_active = true` serta tambahkan `CheckConstraint("stock >= 0")`.

### 16. `COMM-07` — Input Hanya Spasi Lolos Validasi `min_length`
- **Fingerprint:** `commerce-whitespace-only-input-bypass`
- **CWE:** `CWE-20`
- **OWASP Top 10:2025:** `A06:2025 – Insecure Design`
- **Jejak Kode:**
  - `app/schemas/order.py:11` (`shipping_address: min_length=10`) & `app/routers/orders.py:50` (`.strip()` setelah validasi)
  - `app/schemas/review.py:11` (`comment: min_length=3`) & `app/services/review_service.py:15` (`.strip()` setelah validasi)
- **Blocker:** Validasi HTTP runtime tidak dijalankan.
- **Rencana Validasi:** Kirim 10 spasi pada `shipping_address` dan 3 spasi pada `comment` di kontainer terisolasi.
- **Perbaikan Minimal:** Gunakan `Annotated[str, StringConstraints(strip_whitespace=True, min_length=...)]` pada skema Pydantic.

### 17. `COMM-08` — Ulasan Produk Tanpa Verifikasi Pembelian atau Batas Duplikasi
- **Fingerprint:** `commerce-reviews-no-purchase-spam-amplification`
- **CWE:** `CWE-799`, `CWE-840`
- **OWASP Top 10:2025:** `A06:2025 – Insecure Design`
- **Jejak Kode:**
  - `app/routers/reviews.py:27-44`, `app/services/review_service.py:7-25`
- **Blocker:** Uji API runtime tidak dijalankan.
- **Rencana Validasi:** Kirim beberapa ulasan menggunakan akun dummy yang tidak pernah membeli produk tersebut.
- **Perbaikan Minimal:** Batasi 1 ulasan per `(user_id, product_id)` (atau wajibkan riwayat pesanan berstatus `paid`/`completed`) serta terapkan *rate limiting*.

### 18. `COMM-09` — Penguncian Stok Tak Terbatas oleh Pesanan `awaiting_payment`
- **Fingerprint:** `commerce-unpaid-order-inventory-lockup`
- **CWE:** `CWE-770`, `CWE-840`
- **OWASP Top 10:2025:** `A06:2025 – Insecure Design`
- **Jejak Kode:**
  - `app/routers/orders.py:51,58` (mengurangi stok langsung saat membuat `awaiting_payment` tanpa batas kedaluwarsa atau kuota per pengguna)
- **Blocker:** Simulasi checkout runtime tidak dijalankan.
- **Rencana Validasi:** Buat beberapa pesanan `awaiting_payment` tanpa verifikasi pembayaran dan amati stok tetap terkunci.
- **Perbaikan Minimal:** Batasi jumlah pesanan `awaiting_payment` aktif per pengguna dan tambahkan kedaluwarsa otomatis yang membatalkan pesanan tak terbayar serta memulihkan stok.

### 19. `COMM-10` — Eksekusi Ganda `advance_due_order_statuses` pada `GET /api/orders` & Thread 1 Detik
- **Fingerprint:** `commerce-duplicate-order-status-worker-on-get`
- **CWE:** `CWE-362`, `CWE-400`
- **OWASP Top 10:2025:** `A10:2025 – Mishandling of Exceptional Conditions`
- **Jejak Kode:**
  - `app/routers/orders.py:84` (`advance_due_order_statuses(db)` dipanggil pada setiap `GET /api/orders`)
  - `app/main.py:174-177` (thread daemon menjalankan fungsi yang sama setiap 1 detik)
- **Blocker:** Uji konkurensi SQLite tidak dijalankan.
- **Rencana Validasi:** Kirim beberapa `GET /api/orders` konkuren saat ada pesanan jatuh tempo di SQLite.
- **Perbaikan Minimal:** Hapus pemanggilan `advance_due_order_statuses(db)` dari endpoint `GET /api/orders` dan biarkan hanya worker latar belakang yang memajukan status.

---

## C. Admin, Pelaporan & Machine Learning (`ADMIN`, `ML`)

### 20. `ML-01` — Deserialisasi *Pickle* Tidak Aman via `joblib.load()` Tanpa Verifikasi Integritas
- **Fingerprint:** `ml-joblib-unsafe-pickle-deserialization`
- **CWE:** `CWE-502`
- **OWASP Top 10:2025:** `A08:2025 – Software or Data Integrity Failures`
- **Jejak Kode:**
  - `app/routers/predictions.py:29` (`scripts/artifacts/recommendation_model.joblib`)
  - `ai_model/inference/classification.py:13` (`ai_model/artifacts/classification.joblib`)
  - `ai_model/inference/clustering.py:15` (`ai_model/artifacts/clustering.joblib`)
  - `ai_model/inference/comments_segmenting.py:63` (`ai_model/artifacts/sentiment_pipeline.joblib`)
- **Blocker:** Pengujian runtime/artefak terhalang ketiadaan *sandbox* OS.
- **Rencana Validasi:** Uji verifikasi SHA-256 sebelum `joblib.load()` menggunakan artefak dummy yang dimodifikasi di kontainer terisolasi.
- **Perbaikan Minimal:** Verifikasi *digest* SHA-256 yang dipin atau tanda tangan kriptografis pada setiap berkas `.joblib` sebelum memuatnya, atau migrasi ke format aman non-pickle (mis. ONNX / parameter JSON).

### 21. `ML-02` — `joblib.load()` Per Pelanggan & *N+1 Query* di `refresh_customer_clusters()`
- **Fingerprint:** `ml-clusters-n-plus-one-and-per-user-joblib-load`
- **CWE:** `CWE-400`, `CWE-770`, `CWE-1050`
- **OWASP Top 10:2025:** `A06:2025 – Insecure Design`
- **Jejak Kode:**
  - `app/routers/admin.py:86-88`
  - `ai_model/inference/clustering.py:15,32-43` (melakukan query `OrderItem` per user dan memuat ulang `clustering.joblib` di setiap iterasi loop)
- **Blocker:** Profiling beban DB/CPU tidak dijalankan.
- **Rencana Validasi:** Isi 500 pelanggan dummy di kontainer terisolasi dan ukur jumlah query SQL serta waktu respons `GET /api/admin/clusters`.
- **Perbaikan Minimal:** Cache `clustering.joblib` dengan `@lru_cache(maxsize=1)`, agregasi `units_sold` & harga tertimbang dalam satu query SQL `GROUP BY`, dan jalankan prediksi batch dalam satu DataFrame.

### 22. `ML-03` — `joblib.load()` Berulang di Setiap Request `/api/prediksi` & `/api/recommendations/me`
- **Fingerprint:** `ml-prediction-recommendation-uncached-joblib-load`
- **CWE:** `CWE-400`, `CWE-770`
- **OWASP Top 10:2025:** `A06:2025 – Insecure Design`
- **Jejak Kode:**
  - `app/routers/predictions.py:29` & `ai_model/inference/classification.py:13`
- **Blocker:** Profiling beban request tidak dijalankan.
- **Rencana Validasi:** Kirim 20 request berurutan ke kedua endpoint di kontainer terisolasi dan amati I/O disk berulang.
- **Perbaikan Minimal:** Gunakan `@lru_cache(maxsize=1)` untuk memuat bundel model sekali per proses worker.

### 23. `ML-04` — Korpora NLTK Hilang Memicu `RuntimeError` (HTTP 500) pada Ulasan Bintang 2–4
- **Fingerprint:** `ml-sentiment-missing-nltk-corpora-unhandled-500`
- **CWE:** `CWE-248`, `CWE-755`, `CWE-703`
- **OWASP Top 10:2025:** `A10:2025 – Mishandling of Exceptional Conditions`
- **Jejak Kode:**
  - `ai_model/inference/comments_segmenting.py:103-115,153-163` (`wordnet`/`omw-1.4` tidak tersedia lokal; `LookupError` diangkat menjadi `RuntimeError`)
  - `app/services/review_service.py:21` & `app/routers/reviews.py:27-44` (tidak menangkap `RuntimeError`)
  - `Dockerfile:1-8` (tidak menjalankan `nltk.downloader`)
- **Blocker:** Eksekusi aplikasi terhalang ketiadaan *sandbox* OS.
- **Rencana Validasi:** Kirim ulasan bintang 3 di kontainer terisolasi tanpa korpora `wordnet`/`omw-1.4` sementara `sentiment_pipeline.joblib` tersedia.
- **Perbaikan Minimal:** Unduh korpora NLTK yang dibutuhkan saat build `Dockerfile` dan tangkap `RuntimeError`/`LookupError` di `predict_sentiment()` dengan fallback aman (`"neutral"`) + log peringatan.

### 24. `ML-05` — Pesanan Berstatus `cancelled` Ikut Dihitung dalam Rekomendasi ML
- **Fingerprint:** `ml-recommendations-includes-cancelled-orders`
- **CWE:** `CWE-840`, `CWE-20`
- **OWASP Top 10:2025:** `A06:2025 – Insecure Design`
- **Jejak Kode:**
  - `app/routers/recommendations.py:23-29` (tidak memfilter `Order.status != "cancelled"`)
- **Blocker:** Pengujian API tidak dijalankan.
- **Rencana Validasi:** Buat lalu batalkan pesanan dummy bernilai tinggi, kemudian panggil `GET /api/recommendations/me`.
- **Perbaikan Minimal:** Tambahkan filter `Order.status != "cancelled"` pada query di `app/routers/recommendations.py`.

### 25. `ADMIN-01` — Endpoint `/api/admin/clusters` Memaparkan Metrik Transaksi Rinci Per `user_id`
- **Fingerprint:** `admin-clusters-per-customer-metric-exposure`
- **CWE:** `CWE-200`, `CWE-213`
- **OWASP Top 10:2025:** `A01:2025 – Broken Access Control`
- **Jejak Kode:**
  - `app/routers/admin.py:86-88`, `ai_model/inference/clustering.py:44-61`
- **Blocker:** Pengujian API tidak dijalankan.
- **Rencana Validasi:** Panggil `GET /api/admin/clusters` di kontainer terisolasi dengan pesanan dummy dan periksa field respons.
- **Perbaikan Minimal:** Kembalikan statistik agregat per klaster (jumlah pelanggan, rata-rata) dan hindari mengembalikan daftar rinci per `user_id` kecuali diperlukan secara eksplisit.

### 26. `ADMIN-02` — Kueri `.all()` Tak Terbatas di Dashboard, Riwayat Prediksi & Worker Pesanan
- **Fingerprint:** `admin-unbounded-queries-and-worker-scan`
- **CWE:** `CWE-400`, `CWE-770`
- **OWASP Top 10:2025:** `A06:2025 – Insecure Design`
- **Jejak Kode:**
  - `app/routers/admin.py:21-23` (memuat seluruh `Order` ke Python untuk menjumlahkan `total`)
  - `app/routers/predictions.py:66-73` (mengembalikan seluruh baris `PredictionHistory` tanpa paginasi)
  - `app/services/order_workflow.py:26-30` (memindai seluruh pesanan otomatis aktif setiap detik)
- **Blocker:** Pengujian skala data tidak dijalankan.
- **Rencana Validasi:** Isi 10.000 baris dummy di kontainer terisolasi dan ukur penggunaan memori serta waktu eksekusi.
- **Perbaikan Minimal:** Gunakan `func.sum(Order.total)` di SQL untuk dashboard, tambahkan `limit`/`offset` pada `GET /api/prediksi`, dan batasi ukuran batch pada worker.

---

## D. Browser UI, Deployment, Container & Supply Chain (`UI`, `DEP`, `SUP`)

### 27. `UI-01` — Tidak Ada *Security Headers*, Proteksi Clickjacking, CORS, maupun `TrustedHostMiddleware`
- **Fingerprint:** `ui-missing-security-and-clickjacking-headers`
- **CWE:** `CWE-1021`, `CWE-693`, `CWE-942`
- **OWASP Top 10:2025:** `A02:2025 – Security Misconfiguration`, `A06:2025 – Insecure Design`
- **Jejak Kode:**
  - `app/main.py:19-24` & `app/routers/pages.py:18-35`
- **Blocker:** Ketiadaan *sandbox* OS dan konfigurasi header pada reverse proxy produksi tidak terlihat di repositori.
- **Rencana Validasi:** Periksa header respons HTTP di kontainer terisolasi dan verifikasi apakah reverse proxy menambahkan CSP/`X-Frame-Options`/HSTS.
- **Perbaikan Minimal:** Tambahkan middleware di `app/main.py` untuk `X-Frame-Options: DENY`, `Content-Security-Policy` (`frame-ancestors 'none'`), `X-Content-Type-Options: nosniff`, `Referrer-Policy`, serta `TrustedHostMiddleware`.

### 28. `DEP-01` — Container Docker Berjalan Sebagai `root` Tanpa Direktif `USER`
- **Fingerprint:** `deploy-dockerfile-root-user`
- **CWE:** `CWE-250`, `CWE-269`
- **OWASP Top 10:2025:** `A02:2025 – Security Misconfiguration`
- **Jejak Kode:** `Dockerfile:1-8`
- **Blocker:** Build/runtime container tidak dijalankan.
- **Rencana Validasi:** Periksa `id` proses di dalam container yang berjalan pada deployment.
- **Perbaikan Minimal:** Tambahkan user non-root khusus (`useradd --system appuser`) dan tetapkan `USER appuser` sebelum `CMD`.

### 29. `DEP-02` — Tidak Ada `.dockerignore`, Membocorkan `.secrets/.env` & DB Lokal ke Image Docker
- **Fingerprint:** `deploy-missing-dockerignore-secret-leak`
- **CWE:** `CWE-200`, `CWE-538`
- **OWASP Top 10:2025:** `A02:2025 – Security Misconfiguration`, `A03:2025 – Software Supply Chain Failures`
- **Jejak Kode:** `Dockerfile:6` (`COPY . .`) dan ketiadaan berkas `.dockerignore`
- **Blocker:** Build image container dilarang dalam audit luring ini.
- **Rencana Validasi:** Periksa isi layer image setelah menambahkan `.dockerignore` yang mengecualikan `.secrets/.env`, `.git/`, `.venv/`, `*.db`, dan `__pycache__/`.
- **Perbaikan Minimal:** Buat `.dockerignore` di root repositori untuk mengecualikan `.secrets/.env`, `.git`, `.venv`, `*.db`, dan cache lokal.

### 30. `DEP-03` — `Dockerfile` Merujuk `requirements.txt` & Biner `uv` yang Tidak Ada
- **Fingerprint:** `deploy-dockerfile-broken-manifest-and-uv`
- **CWE:** `CWE-1188`, `CWE-1357`
- **OWASP Top 10:2025:** `A02:2025 – Security Misconfiguration`, `A03:2025 – Software Supply Chain Failures`
- **Jejak Kode:** `Dockerfile:4-5,8` (menyalin `requirements.txt` yang tidak ada dan memanggil `uv run` pada `python:3.11-slim`)
- **Blocker:** Build image tidak dijalankan.
- **Rencana Validasi:** Uji build container luring setelah menyelaraskan `Dockerfile` dengan `pyproject.toml` + `uv.lock`.
- **Perbaikan Minimal:** Pasang `uv` dari image resmi terpin, jalankan `uv sync --frozen --no-dev` menggunakan `pyproject.toml` dan `uv.lock`, dan jalankan `.venv/bin/uvicorn`.

### 31. `DEP-04` — Kredensial PostgreSQL `admin` *Hardcoded* & Port HTTP Terbuka di `docker-compose.yml`
- **Fingerprint:** `deploy-compose-hardcoded-db-creds-and-http`
- **CWE:** `CWE-798`, `CWE-319`
- **OWASP Top 10:2025:** `A04:2025 – Cryptographic Failures`, `A02:2025 – Security Misconfiguration`
- **Jejak Kode:** `docker-compose.yml:7,14,17`
- **Blocker:** Override/reverse-proxy di lingkungan deployment tidak terlihat.
- **Rencana Validasi:** Verifikasi file override `docker-compose` dan pengikatan port reverse proxy TLS di server target.
- **Perbaikan Minimal:** Hapus `POSTGRES_PASSWORD: admin` dan override `DATABASE_URL` yang *hardcoded*; suntikkan kredensial dari secret manager dan ikat port aplikasi ke `127.0.0.1:8000` di belakang reverse proxy HTTPS.

### 32. `DEP-05` — Dokumentasi `/docs`, `/redoc`, `/openapi.json` Aktif Tanpa Syarat & `/health` Membuka `environment`
- **Fingerprint:** `deploy-openapi-and-health-info-disclosure`
- **CWE:** `CWE-200`, `CWE-1188`
- **OWASP Top 10:2025:** `A02:2025 – Security Misconfiguration`
- **Jejak Kode:** `app/main.py:19-23,189-191`
- **Blocker:** Pengujian HTTP tidak dijalankan.
- **Rencana Validasi:** Uji `GET /docs`, `GET /openapi.json`, dan `GET /health` dengan `ENVIRONMENT=production` di kontainer terisolasi.
- **Perbaikan Minimal:** Nonaktifkan `docs_url`, `redoc_url`, dan `openapi_url` bila `not settings.debug`, dan kembalikan hanya `{"status": "ok"}` dari `/health`.

### 33. `DEP-06` — `Base.metadata.create_all` & `ALTER TABLE` Saat Startup Tanpa Migrasi Alembic
- **Fingerprint:** `deploy-startup-ddl-without-migrations`
- **CWE:** `CWE-664`, `CWE-1188`
- **OWASP Top 10:2025:** `A02:2025 – Security Misconfiguration`, `A06:2025 – Insecure Design`
- **Jejak Kode:** `app/main.py:27-54` dan ketiadaan `alembic.ini`
- **Blocker:** Hak akses role PostgreSQL di deployment tidak diamati.
- **Rencana Validasi:** Periksa hak istimewa role DB runtime dan perilaku startup multi-worker pada PostgreSQL.
- **Perbaikan Minimal:** Pindahkan skema DDL ke migrasi Alembic terpisah dan batasi role DB runtime hanya ke hak DML (*least privilege*).

### 34. `DEP-07` — `.gitignore` Mengomentari `# .secrets/.env` dan `# ai_model/artifacts/*`
- **Fingerprint:** `deploy-gitignore-comments-out-secrets`
- **CWE:** `CWE-312`, `CWE-798`
- **OWASP Top 10:2025:** `A04:2025 – Cryptographic Failures`, `A02:2025 – Security Misconfiguration`
- **Jejak Kode:** `.gitignore:4-5`
- **Blocker:** Ketiadaan *sandbox* OS (pengubahan `.gitignore` merupakan modifikasi target di luar cakupan audit).
- **Rencana Validasi:** Hapus komentar pada baris 4–5 `.gitignore` dan jalankan `git status --ignored` untuk memastikan `.secrets/.env` terabaikan.
- **Perbaikan Minimal:** Aktifkan kembali aturan `.secrets/.env` dan `ai_model/artifacts/*` di `.gitignore` serta audit riwayat git bila `.secrets/.env` pernah ter-commit.

### 35. `SUP-01` — `Pillow` Diimpor di Runtime Tanpa Deklarasi di `pyproject.toml`
- **Fingerprint:** `supply-pillow-undeclared-in-pyproject`
- **CWE:** `CWE-1357`, `CWE-1104`
- **OWASP Top 10:2025:** `A03:2025 – Software Supply Chain Failures`
- **Jejak Kode:** `app/routers/products.py:10`, `pyproject.toml:10-61`
- **Blocker:** Build lingkungan bersih tidak dijalankan.
- **Rencana Validasi:** Uji instalasi bersih hanya dari `pyproject.toml` di kontainer terisolasi.
- **Perbaikan Minimal:** Deklarasikan `"pillow>=13.0.0"` secara eksplisit di `pyproject.toml` dan perbarui `uv.lock`.

### 36. `SUP-02` — Dependensi `passlib` Tidak Terawat Memaksa Pembatasan `bcrypt<4.1`
- **Fingerprint:** `supply-unmaintained-passlib-caps-bcrypt`
- **CWE:** `CWE-1104`, `CWE-1357`
- **OWASP Top 10:2025:** `A03:2025 – Software Supply Chain Failures`
- **Jejak Kode:** `pyproject.toml:11,36`, `authorization/auth.py:4,13`
- **Blocker:** Uji migrasi pustaka hashing tidak dijalankan.
- **Rencana Validasi:** Uji unit `hash_password` / `verify_password` setelah mengganti `passlib` dengan `bcrypt>=4.1` atau `pwdlib`.
- **Perbaikan Minimal:** Hapus ketergantungan pada `passlib` di `authorization/auth.py` dan gunakan `bcrypt` langsung (atau `pwdlib` dengan Argon2id).

### 37. `SUP-03` — `@import` Eksternal Google Fonts di `base.css` Tanpa SRI atau *Self-Hosting*
- **Fingerprint:** `supply-external-google-fonts-no-sri`
- **CWE:** `CWE-829`, `CWE-353`
- **OWASP Top 10:2025:** `A03:2025 – Software Supply Chain Failures`, `A08:2025 – Software or Data Integrity Failures`
- **Jejak Kode:** `app/static/shared/base.css:1`, `app/templates/base.html:7`
- **Blocker:** Pengujian permintaan jaringan peramban tidak dijalankan.
- **Rencana Validasi:** Muat halaman di peramban uji lokal dan amati permintaan eksternal ke `fonts.googleapis.com`.
- **Perbaikan Minimal:** *Self-host* berkas font DM Sans dan Manrope di `app/static/fonts/` agar dapat menerapkan CSP ketat `style-src 'self'`.
