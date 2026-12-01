# BIZ District

Aplikasi utama proyek ini berada di **[`electronics/`](electronics/README.md)**: simulasi penjualan Laptop, Monitor, dan Printer, restok, negosiasi vendor, keuangan, penerimaan barang, serta tampilan distrik 3D.

## Instalasi dan menjalankan aplikasi

Gunakan Python **3.14 64-bit**. Jalankan dari folder utama repositori:

```powershell
py -3.14 electronics/install.py
```

Installer membuat lingkungan Python di `electronics/.venv`, memasang dependensi, menyiapkan model, lalu menjalankan server. Buka [BIZ District](http://127.0.0.1:8081) setelah alamat server muncul di terminal.

Untuk membuka kembali aplikasi setelah instalasi:

```powershell
.\electronics\.venv\Scripts\python.exe electronics/agent.py
```

Tekan **Ctrl+C** di terminal untuk menghentikan server.

## Struktur proyek

| Lokasi | Fungsi |
| --- | --- |
| `electronics/agent.py` | Server lokal, API, dan alur simulasi |
| `electronics/http_support.py`, `electronics/world_state.py` | Transport HTTP dan lifecycle dunia; fungsi lama tetap tersedia melalui `agent.py` |
| `electronics/domain.py`, `electronics/finance.py` | Katalog, aturan agen, dan keuangan |
| `electronics/train.py` | Pelatihan dan evaluasi model agen |
| `electronics/install.py`, `electronics/requirements.txt` | Instalasi dan dependensi aplikasi |
| `electronics/web/` | Antarmuka dan aset 3D |
| `electronics/data/` | Dataset, metrik, model, dan database lokal |
| `electronics/tests/` | Pengujian alur simulasi dan integrasi tampilan |

Data simulasi disimpan di `electronics/data/electronics.sqlite3`. Model, database, dan lingkungan Python lokal dikecualikan dari Git; installer menyiapkan model jika belum tersedia.

## Pengujian

Jalankan dari folder utama repositori setelah instalasi:

```powershell
.\electronics\.venv\Scripts\python.exe -m unittest discover -s electronics/tests -p test_receiving.py -v
node electronics/tests/check-3d-integration.cjs
```

Panduan penggunaan, dataset, pelatihan ulang, dan kredit aset tersedia di [panduan lengkap electronics](electronics/README.md).


## Ruang kerja per lantai dan perusahaan

Jika password demo tidak cocok pada instalasi laptop lain, perbarui kode lalu klik
dua kali **[`RESET-AKUN-DEMO.cmd`](RESET-AKUN-DEMO.cmd)** pada laptop yang menjalankan
server. Perintah ini menyelaraskan seluruh akun aktif dengan daftar demo, mencadangkan
SQLite, dan mempertahankan transaksi serta persetujuan. Pengguna perlu login kembali
tanpa wajib mengganti password demo. Jika memakai server bersama, reset dilakukan di server
yang diakses, bukan di laptop browser.

BIZ memakai enam akun lantai terpisah; tiap pemasok/ekspedisi memakai satu akun perusahaan. Data privat hanya dibuka oleh akun pemilik, termasuk melalui API. ID dan password demo instalasi baru tersedia di **[akun-lokal.md](electronics/akun-lokal.md)** dan disertakan di GitHub. Mode demo tidak mewajibkan penggantian password; mode random tetap mewajibkannya saat login pertama. Password akun yang sudah ada tetap dipertahankan saat restart atau pembaruan kode.

Gunakan `electronics/manage_accounts.py list` untuk daftar ID akun dan `reset --username ID --mode demo` dari terminal server jika lupa password. Perintah reset membuat cadangan, mencabut sesi akun, dan memperbarui dokumen privat di folder database. Untuk server dengan password awal acak, atur `BIZ_INITIAL_PASSWORD_MODE=random`. Lihat [panduan akun dan penggunaan](electronics/README.md#akun-lantai-biz-dan-perusahaan) serta [deployment backend](electronics/README.md#deployment-backend-python-dari-github).
