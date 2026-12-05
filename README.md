# SoleMate

Aplikasi toko sepatu **sport** dan **casual** berbasis FastAPI. SoleMate menyediakan katalog, akun pelanggan dan admin, pemesanan dengan pembayaran transfer bank, serta beberapa fitur machine learning untuk rekomendasi dan analisis.

> [!NOTE]
> Dokumen ini mengikuti konfigurasi yang ada saat ini. Aplikasi membuat tabel database saat startup; model ML tidak wajib dilatih untuk menjalankan web. Status Docker saat ini dijelaskan pada bagian [Menjalankan dengan Docker](#menjalankan-dengan-docker).

## Gambaran sistem

```mermaid
flowchart LR
    Browser["Browser pelanggan / admin"] --> Web["FastAPI + halaman Jinja2"]
    Web --> Auth["Autentikasi JWT dan role"]
    Web --> DB[("PostgreSQL")]
    Web --> ML["Modul inferensi ML"]
    ML --> Artifacts["Artefak model opsional (.joblib)"]
    Web --> Static["CSS, JavaScript, dan gambar"]
```

### Fitur utama

| Area | Kegunaan |
|---|---|
| Toko | Katalog sepatu sport/casual, ulasan, checkout, dan instruksi transfer bank. |
| Akun | Registrasi pelanggan dan autentikasi; operasi admin dilindungi role admin. |
| Pesanan | Admin memverifikasi pembayaran. Setelah diverifikasi, status pesanan bergerak otomatis; pembatalan hanya diperbolehkan sebelum verifikasi dan stok dipulihkan. |
| Admin | Pengelolaan produk, ringkasan penjualan, laporan PDF, ringkasan sentimen, dan clustering pelanggan yang pernah bertransaksi. |
| ML | Rekomendasi kategori, clustering pelanggan, prediksi ukuran/kategori pada halaman prediksi, dan klasifikasi sentimen ulasan. |

Pembayaran belum terhubung ke payment gateway. Status pengiriman merupakan alur otomatis di aplikasi, bukan integrasi kurir atau pelacakan resi.

```mermaid
flowchart LR
    Browse["Pilih produk"] --> Checkout["Checkout"]
    Checkout --> Waiting["Menunggu verifikasi transfer"]
    Waiting -->|Admin memverifikasi| Processing["Diproses"]
    Processing --> Shipping["Dikirim"]
    Shipping --> Complete["Selesai"]
    Waiting -->|Dibatalkan sebelum verifikasi| Cancelled["Dibatalkan; stok dipulihkan"]
```

## Machine learning

```mermaid
flowchart TD
    Profile["Umur, gender, kota,\nriwayat transaksi"] --> Category["Klasifikasi kategori\nsport / casual"]
    Transactions["Agregat transaksi\npelanggan yang membeli"] --> Cluster["Clustering pelanggan\nStandardScaler + K-Means (3 cluster)"]
    Review["Rating dan teks ulasan"] --> Sentiment["Sentimen Bahasa Indonesia\npreprocessing + TF-IDF + model tersimpan"]
    Form["Umur, gender, panjang kaki,\naktivitas, anggaran"] --> SizeCategory["Prediksi ukuran dan kategori\nmodel terpisah"]
```

| Workflow | Tujuan dan masukan | Artefak / perilaku tanpa artefak |
|---|---|---|
| Klasifikasi kategori produk | Memprioritaskan `sport` atau `casual` berdasarkan profil umur, gender, kota, harga per unit, dan jumlah unit. Menggunakan pipeline One-Hot Encoding dan Random Forest. | `ai_model/artifacts/classification.joblib`. Jika belum tersedia, endpoint rekomendasi memakai fallback kategori `casual` dengan confidence `0.0`. |
| Clustering pelanggan | Mengelompokkan pelanggan yang memiliki transaksi dari fitur `age`, `price_per_unit`, dan `units_sold`. Data diskalakan sebelum K-Means tiga cluster. | `ai_model/artifacts/clustering.joblib`. Jika belum tersedia, endpoint admin memberi tahu bahwa model belum dilatih. |
| Sentimen ulasan | Mengklasifikasikan ulasan menjadi `positive`, `negative`, atau `neutral`. Rating 1 otomatis negatif dan rating 5 otomatis positif; rating 2–4 memakai model teks bila tersedia. | `ai_model/artifacts/sentiment_pipeline.joblib`. Tanpa artefak, ulasan rating 2–4 diklasifikasikan netral. Model teks yang ada menggunakan preprocessing Indonesia, TF-IDF, dan artefak model yang dibuat melalui workflow training/notebook. |
| Prediksi ukuran dan kategori | Prediksi dari umur, jenis kelamin, panjang kaki, aktivitas, dan anggaran. Ini workflow terpisah dari rekomendasi kategori katalog. | `scripts/artifacts/recommendation_model.joblib`. Tanpa artefak, endpoint menggunakan aturan fallback sederhana. |

Artefak model tidak diperlukan untuk menjalankan aplikasi. Dataset sintetis dan skor evaluasinya hanya untuk pengembangan, bukan bukti performa pada pelanggan atau ulasan nyata. Jangan memuat berkas `.joblib` ke dalam apliksi yang Anda buat sendiri, hanya dapat dijalankan untuk aplikasi Solemate [for education purpose only].

## Persyaratan

- **Python 3.11–3.13** (`requires-python = ">=3.11,<3.14"`; versi proyek saat ini 3.13).
- **PostgreSQL 14+** untuk instalasi lokal; Compose mendefinisikan PostgreSQL 16.
- **uv** untuk memasang dependency yang terkunci di `uv.lock`.
- **Docker Desktop / Docker Compose** hanya jika ingin mencoba container.

## Setup lokal: database hingga Uvicorn

```mermaid
flowchart LR
    DB["Buat PostgreSQL dan database"] --> Env["Atur .secrets/.env"]
    Env --> Dependencies["Pasang dependency dengan uv"]
    Dependencies --> Optional["Training model opsional"]
    Optional --> Admin["Buat akun admin opsional"]
    Admin --> Run["Jalankan Uvicorn"]
    Run --> Docs["Buka toko, /docs, atau /health"]
```

### 1. Siapkan PostgreSQL

Jalankan PostgreSQL lokal, lalu buat role dan database (ganti password dengan nilai milik Anda):

```sql
CREATE USER solemate WITH PASSWORD 'password-kuat-lokal';
CREATE DATABASE solemate OWNER solemate;
```

Contoh menjalankan SQL tersebut melalui `psql`:

```bash
psql -U postgres
```

Di prompt `psql`, jalankan perintah SQL di atas, lalu keluar dengan `\q`. Jika menggunakan SQL GUI, jalankan perintah yang sama pada server PostgreSQL.

### 2. Buat konfigurasi lokal

Salin template konfigurasi:

```powershell
Copy-Item .secrets\.env.example .secrets\.env
```

Atau pada macOS/Linux:

```bash
cp .secrets/.env.example .secrets/.env
```

Edit `.secrets/.env` dan sesuaikan setidaknya `SECRET_KEY` serta `DATABASE_URL`, misalnya:

```dotenv
ENVIRONMENT=development
DEBUG=true
SECRET_KEY=ganti-dengan-random-secret-yang-panjang
DATABASE_URL=postgresql+psycopg://solemate:password-kuat-lokal@localhost:5432/solemate
```

Jika password database berisi karakter khusus, URL-encode password tersebut. Jangan commit `.secrets/.env` atau gunakan contoh password lokal untuk deployment.

### 3. Pasang dependency

Pastikan interpreter Python yang aktif berada pada versi 3.11–3.13. Pasang `uv` bila belum ada, kemudian sinkronkan environment dari lockfile:

```bash
python -m pip install uv
uv sync --locked
```

`uv sync` membuat `.venv` dan memasang dependency proyek, termasuk FastAPI, SQLAlchemy, psycopg, scikit-learn, serta Uvicorn.

### 4. (Opsional) Siapkan korpus NLTK

Langkah ini diperlukan jika artefak sentimen tersedia dan inference perlu memproses teks. Tidak diperlukan untuk menyalakan web atau menjalankan model lain.

```bash
uv run python -m nltk.downloader punkt_tab stopwords wordnet omw-1.4
```

### 5. (Opsional) Latih model

Training tidak dijalankan otomatis saat startup. Untuk membuat dataset profil pelanggan berukuran lebih kecil dan melatih clustering serta klasifikasi kategori:

```bash
uv run python -m ai_model.training.generate_datasets --customers 1000000 --reviews 12000
uv run python -m ai_model.training.train_cluster_classif
```

Hasilnya disimpan di `ai_model/artifacts/`. Jika dataset CSV belum dibuat, modul training dapat membangkitkan dataset default berukuran besar secara langsung; karena itu contoh di atas membuat dataset yang lebih kecil terlebih dahulu.

Untuk mengevaluasi artefak classification dan clustering yang sudah tersimpan:

```bash
uv run python -m ai_model.training.evaluate_models
```

Skrip akan menampilkan akurasi, classification report, confusion matrix, silhouette score, Davies-Bouldin score, Calinski-Harabasz score, jumlah anggota setiap cluster, serta centroid dalam satuan asal. Gunakan data sintetis hanya sebagai evaluasi pengembangan, bukan sebagai bukti performa pada pelanggan nyata.

Model prediksi ukuran/kategori yang terpisah dapat dilatih secara opsional:

```bash
uv run python scripts/train_model.py
```

Skrip tersebut menghasilkan `scripts/artifacts/recommendation_model.joblib`. Workflow sentimen tidak memiliki perintah training mandiri yang dikonsolidasikan dalam modul training tersebut; aplikasi hanya memuat artefak `sentiment_pipeline.joblib` jika tersedia.

### 6. Buat akun administrator (opsional)

Registrasi publik membuat akun dengan role pelanggan. Buat admin secara eksplisit:

```bash
uv run python scripts/create_admin.py --email admin@solemate.id --password "GantiDenganPasswordKuat"
```

Jangan memakai password di atas sebagai kredensial sungguhan.

### 7. Jalankan aplikasi

Jika ingin dijalankan secara localhost

```bash
uv run uvicorn app.main:app --reload 
```

atau jika ingin dijalankan dalam satu jaringan local area network yang sama (harus mematikan firewall untuk private networks)

```bash
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 80 --workers 4
```

Saat startup, aplikasi membuat tabel ORM jika belum ada dan menambahkan beberapa kolom kompatibilitas untuk instalasi lama. Pada katalog kosong, aplikasi mengisi contoh produk awal. Perubahan skema production sebaiknya dikelola dengan migrasi; `create_all()` bukan sistem migrasi.

Buka:

- Toko: <http://127.0.0.1:8000>
- Dokumentasi API: <http://127.0.0.1:8000/docs>
- Health check: <http://127.0.0.1:8000/health>

Uji smoke test bila diperlukan:

```bash
uv run pytest
```

## Menjalankan dengan Docker

Compose mendefinisikan service PostgreSQL 16 dan web, menunggu health check database, serta menyimpan data PostgreSQL pada volume `pgdata`.

Sebelum Compose dijalankan, buat `.secrets/.env` dari `.secrets/.env.example` seperti pada langkah setup lokal. Compose mengatur `DATABASE_URL` container agar menunjuk service `db`; database tersebut terpisah dari PostgreSQL lokal. Untuk penggunaan lokal saja, jalankan:

```bash
docker compose up --build
```

Setelah service berjalan, buka <http://localhost:8000>. Hentikan dengan `Ctrl+C`; untuk menghentikan container tanpa menghapus volume, jalankan `docker compose down`.

> [!WARNING]
> **Build Docker saat ini belum dapat dijalankan apa adanya.** `Dockerfile` mencoba menyalin `requirements.txt`, sedangkan dependency proyek berada di `pyproject.toml`/`uv.lock` dan file `requirements.txt` tidak ada. Dockerfile juga menjalankan `uv run` tanpa memasang `uv` ke image. Perbaiki Dockerfile agar memakai dependency manager proyek sebelum mengandalkan perintah Compose di atas. Jangan menaruh `.secrets/.env` berisi kredensial nyata ke dalam image.

## Struktur proyek

```text
app/                    FastAPI, ORM, schema, router, layanan, template, aset
authorization/          Pengaturan aplikasi, JWT, hashing, pemeriksaan role
session/                Engine SQLAlchemy dan dependency database
database/               SQL inisialisasi PostgreSQL
ai_model/training/      Generator data sintetis dan training model
ai_model/inference/     Pemanggilan model untuk kebutuhan aplikasi
scripts/                Pembuatan admin dan training prediksi ukuran/kategori
tests/                  Tes otomatis
```

## Catatan operasional

- Gunakan `SECRET_KEY` unik, `DEBUG=false`, HTTPS, backup database, dan pengelolaan secret yang aman untuk deployment.
- Ganti kredensial database dan rekening transfer contoh melalui konfigurasi, bukan source code.
- Verifikasi pembayaran transfer tetap dilakukan admin secara manual. Tidak ada payment gateway atau integrasi kurir.
- Tabel dibuat pada startup; untuk database yang sudah digunakan, siapkan migrasi skema terkontrol dan backup sebelum deployment.
