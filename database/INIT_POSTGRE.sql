-- Jalankan sebagai role PostgreSQL yang memiliki hak CREATEDB.
CREATE DATABASE solemate;
-- Setelah DATABASE_URL diarahkan ke database solemate, aplikasi membuat tabel ORM
-- users, products, orders, order_items, reviews, dan riwayat_prediksi_ai saat startup.
-- Kolom orders.status_updated_at ditambahkan otomatis pada startup untuk pesanan lama.
-- Untuk production gunakan Alembic migration; jangan mengandalkan create_all untuk migrasi skema.

-- Skema SQL untuk tabel hasil prediksi pada PostgreSQL.
CREATE TABLE IF NOT EXISTS riwayat_prediksi_ai (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    umur INTEGER NOT NULL,
    jenis_kelamin VARCHAR(20) NOT NULL,
    panjang_kaki DOUBLE PRECISION NOT NULL,
    aktivitas VARCHAR(40) NOT NULL,
    anggaran INTEGER NOT NULL,
    ukuran_prediksi INTEGER NOT NULL,
    kategori_prediksi VARCHAR(40) NOT NULL,
    tingkat_keyakinan DOUBLE PRECISION NOT NULL,
    catatan TEXT DEFAULT '',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
