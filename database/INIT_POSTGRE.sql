-- Jalankan sebagai role PostgreSQL yang memiliki hak CREATEDB.
CREATE DATABASE solemate;
-- Setelah DATABASE_URL diarahkan ke database solemate, aplikasi membuat tabel ORM
-- users, products, orders, order_items, reviews saat startup.
-- Untuk production gunakan Alembic migration; jangan mengandalkan create_all untuk migrasi skema.
