# Akun demo BIZ District

Dokumen publik ini boleh disertakan di GitHub. ID dan password berikut berlaku pada
**instalasi baru** dengan mode bawaan `demo`. Password demo langsung dapat dipakai tanpa wajib mengganti password. Akun yang sudah ada mempertahankan ID,
password, dan riwayatnya saat kode diperbarui.

| Perusahaan / lantai | ID login (username) | Password awal demo |
|---|---|---|
| BIZ · Toko (L1) | `toko.biz` | `biz12345` |
| BIZ · Gudang (L2) | `gudang.biz` | `biz12345` |
| BIZ · Keuangan (L3) | `keuangan.biz` | `biz12345` |
| BIZ · Pengadaan (L4) | `pengadaan.biz` | `biz12345` |
| BIZ · Negosiasi (L5) | `negosiasi.biz` | `biz12345` |
| BIZ · Direktur (L6) | `direktur.biz` | `biz12345` |
| CloudSoft Corp. | `admin.cloudsoft` | `cloudsoft12345` |
| FurniWorks Ltd. | `admin.furniworks` | `furniworks12345` |
| QuickDeliver Ltd. | `admin.quickdeliver` | `quickdeliver12345` |
| TechMart Inc. | `admin.techmart` | `techmart12345` |
| JNE | `admin.jne` | `jne12345` |
| J&T Cargo | `admin.jt-cargo` | `jnt12345` |
| Pos Logistik Indonesia | `admin.pos-logistik` | `poslogistik12345` |
| Pengaturan simulasi | `simulator` | `simulator12345` |
3
Login melalui website perusahaan yang sesuai. Semua akun BIZ memakai tombol Login
yang sama di `/biz/`, kemudian diarahkan ke lantai pemilik akun. Akun simulator masuk
melalui Pengaturan simulasi di distrik. `admin.biz` sudah tidak aktif.

## Setelah clone / instalasi baru

Jalankan installer atau server sesuai README. Akun yang belum ada dibuat otomatis.
Username di tabel merupakan ID login; nomor internal SQLite tidak perlu diisi.
Password awal yang dibuat server juga ditulis ke `data/akun-lokal.md`, atau di sebelah
SQLite jika memakai `BIZ_DATABASE_PATH`. Dokumen di folder database bersifat privat
dan tidak ikut GitHub. Tabel publik ini tidak mengikuti perubahan password pengguna.
Jika SQLite ditempatkan langsung di folder `electronics/`, ekspor privat dipindahkan
ke `electronics/.biz-private/akun-lokal.md` agar dokumen publik ini tidak tertimpa.

## Pemulihan opsional jika lupa password

Pull/restart tidak mereset password dan tidak meminta penggantian password demo.
Reset berikut hanya dipakai jika administrator memang lupa password lama.

Jika password pernah diganti dan terlupa, **klik dua kali
`RESET-AKUN-DEMO.cmd` di folder utama proyek pada laptop yang menjalankan server**.
Jendela akan menampilkan ID/password demo yang telah diterapkan. Skrip dapat memakai
Python tanpa memuat model AI, dan membuat akun yang belum ada sebelum melakukan reset.
Jika browser membuka server laptop lain, jalankan reset pada laptop server tersebut.

Jalankan dari folder utama repositori menggunakan Python di lingkungan aplikasi:

```powershell
.\electronics\.venv\Scripts\python.exe electronics/manage_accounts.py list
.\electronics\.venv\Scripts\python.exe electronics/manage_accounts.py reset --username direktur.biz --mode demo
```

Ganti username untuk akun lain. Untuk mengembalikan seluruh akun aktif ke password
demo, gunakan `reset --all --mode demo`. Reset membuat cadangan SQLite, mencabut sesi
akun yang direset dan memperbarui dokumen privat. Mode demo tidak meminta ganti password.
Transaksi, akun perusahaan lain, dan hak akses tetap dipertahankan.

Untuk server publik yang menghendaki password awal acak, atur
`BIZ_INITIAL_PASSWORD_MODE=random` **sebelum instalasi pertama**, atau gunakan
`reset --all --mode random` untuk akun yang sudah ada. Password baru tersedia hanya
di dokumen privat pada server. Password demo pada tabel ini memang bersifat publik.
