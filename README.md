# SoleMate — Aplikasi Penjualan Sepatu + Machine Learning

Aplikasi FastAPI untuk toko sepatu sport dan casual. Termasuk autentikasi JWT, role user/admin, katalog, keranjang, checkout transfer bank, pengelolaan pesanan/pengiriman, laporan PDF, customer clustering, rekomendasi kategori, dan analisis sentimen ulasan Bahasa Indonesia.

## 1. Persyaratan
- Python 3.11–3.13
- PostgreSQL 14+
- pip

## 2. Instalasi lokal
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
python -m nltk.downloader punkt_tab stopwords wordnet omw-1.4
cp .secrets/.env.example .secrets/.env
# Sesuaikan DATABASE_URL, SECRET_KEY, dan rekening pada .secrets/.env
uvicorn app.main:app --reload
```
Buka `http://127.0.0.1:8000`. Dokumentasi API: `/docs`.

Aplikasi membuat tabel otomatis saat startup. Untuk deployment yang dikelola, gunakan migrasi Alembic (konfigurasi awal tersedia) dan jalankan `database/INIT_POSTGRE.sql` bila ingin membuat database secara manual.

## 3. Akun awal
Tidak ada password default atau backdoor. Daftarkan akun biasa melalui halaman Register. Buat administrator pertama secara eksplisit:
```bash
python scripts/create_admin.py --email admin@tokosepatu.id --password 'GantiPasswordKuat!'
```

## 4. Training model
```bash
python -m ai_model.training.generate_datasets --customers 1000000 --reviews 12000
python -m ai_model.training.train_all
```
Artefak disimpan ke `ai_model/artifacts/`. Untuk eksperimen terpisah, buka notebook di `ai_model/training/`.

Model:
- Clustering: `StandardScaler + KMeans(n_clusters=3)` dengan fitur `age`, `price_per_unit`, `units_sold`.
- Classification: `RandomForestClassifier` dengan fitur umur, gender, kota, harga/unit, jumlah unit; output kategori sport/casual.
- Sentimen: inference memakai `sentiment_pipeline.joblib` dari notebook dengan TF-IDF, Random Forest, dan preprocessing NLTK.

Unduh korpus NLTK sebelum menggunakan model notebook. Artefak notebook perlu berada di `ai_model/artifacts/sentiment_pipeline.joblib`; jalankan ulang sel ekspor notebook agar artefak baru turut menyimpan kamus segmentasi. Artefak lama tanpa kamus tetap dapat memakai kosakata TF-IDF sebagai fallback. Model sentimen dilatih pada dataset sintetis dan harus dievaluasi ulang menggunakan ulasan nyata yang telah dianotasi sebelum digunakan untuk keputusan bisnis. Prediksi sentimen bersifat indikatif.

## 5. Production notes
- Ganti `SECRET_KEY`, `DATABASE_URL`, dan kredensial bank; jangan commit `.secrets/.env`.
- Gunakan HTTPS di reverse proxy, secure cookies bila memakai sesi cookie, backup PostgreSQL, rate limiting/WAF, monitoring, dan secret manager.
- Jalankan dengan worker sesuai kapasitas, misalnya `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4`.
- Pembayaran transfer bank diverifikasi secara manual oleh administrator; tidak ada integrasi payment gateway.
- Setelah pembayaran diverifikasi, status pesanan berlanjut otomatis setiap 15 detik melalui Sedang Diproses, Dalam Pengiriman, lalu Selesai. Pelanggan dan administrator hanya dapat membatalkan pesanan sebelum verifikasi; stok yang dipesan akan dipulihkan.
- Pengiriman merupakan simulasi status otomatis dan belum terhubung ke API kurir atau nomor resi.
- Administrator dapat mengunggah foto produk berformat JPG, PNG, atau WebP, maksimal 5 MB dan 20 megapiksel. Berkas yang valid disimpan di `app/static/images/products/uploads/`; pastikan direktori ini persisten dan tercakup dalam pencadangan saat aplikasi dijalankan di production.
- Ubah `DEBUG=false` pada production.

## 6. Struktur penting
- `app/`: FastAPI, ORM, schema, router, service, template dan static.
- `authorization/`: konfigurasi dan JWT/password hashing.
- `session/`: database session dan helper user.
- `ai_model/training/`: generator dataset, training pipeline, notebook.
- `ai_model/inference/`: pemanggilan artefak untuk inferensi.
- `database/`: SQL PostgreSQL.

## 7. Halaman toko dan prediksi
Halaman publik utama tersedia pada `/`, `/katalog`, dan `/contact-us`. Halaman `/prediksi` memerlukan autentikasi; pelanggan hanya dapat melihat dan menghapus riwayat prediksinya sendiri, sedangkan administrator dapat mengelola seluruh riwayat. Saat aplikasi dimulai, kolom pemilik ditambahkan secara kompatibel ke tabel `riwayat_prediksi_ai` yang sudah ada.

Latih model rekomendasi terpisah (tidak mengubah artefak `ai_model/`) dengan:
```bash
python scripts/train_model.py
```
Skrip menghasilkan `scripts/artifacts/recommendation_model.joblib`, menampilkan akurasi dan F1-score, serta menggunakan Random Forest untuk prediksi ukuran dan kategori. Jika artefak belum tersedia, API memakai aturan cadangan yang ditandai pada antarmuka sebagai simulasi.
