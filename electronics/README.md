# BIZ District

Simulasi PT. Biz Indonesia Market yang menghubungkan penjualan Laptop, Monitor, dan Printer dengan restok, negosiasi vendor, keuangan, dan penerimaan barang.

## Instalasi pertama di Windows

Siapkan **Python 3.14 64-bit**, koneksi internet untuk mengunduh dependensi, dan browser dengan WebGL 2 untuk tampilan 3D. Di GitHub, gunakan **Code → Download ZIP** atau clone repositori. Buka PowerShell di folder yang langsung berisi `electronics/`. Jika CSV katalog belum tersedia, ikuti petunjuk di bagian [Dataset dan pelatihan](#dataset-dan-pelatihan).

```powershell
py -3.14 electronics/install.py
```

Installer membuat `electronics/.venv`, memasang dependensi, mengunduh dataset pemasok Kaggle jika diperlukan, menyiapkan model, lalu menjalankan server lokal. Tunggu hingga terminal menampilkan alamat server. Jika `py -3.14` gagal menemukan Python, periksa `python --version`. Jika hasilnya Python 3.14, jalankan `python electronics/install.py`.

## Membuka kembali setelah instalasi

Jalankan server langsung dari PowerShell di folder proyek.

```powershell
.\electronics\.venv\Scripts\python.exe electronics/agent.py
```

Biarkan PowerShell terbuka selama aplikasi dipakai. Tekan **Ctrl+C** untuk menghentikan server. Jika port 8081 dipakai aplikasi lain, tambahkan `--port 8085` pada perintah di atas dan gunakan port tersebut. Jika lingkungan Python belum ada atau dependensi di `requirements.txt` berubah, jalankan kembali perintah instalasi. [Buka BIZ District di localhost:8081](http://127.0.0.1:8081)

Jika pilihan **Otomatis · awal acak** ditolak setelah pembaruan, hentikan server yang lama, jalankan ulang perintah di atas dari folder proyek yang diperbarui, lalu muat ulang halaman.

SQLite sudah tersedia melalui Python. Saat pertama kali berjalan, server membuat `electronics/data/electronics.sqlite3` untuk menyimpan stok, kas, antrean, transaksi, pajak, dan giliran terakhir. Server memakai database yang sama saat dibuka kembali. Git mengecualikan lingkungan Python, database, hasil model `models.joblib`, dan log server.

## Deployment backend Python dari GitHub

Push GitHub memperbarui kode; akun, password, dan sesi berasal dari SQLite di server.
Database baru memakai ID dan password awal demo yang sama dengan
[akun-lokal.md](akun-lokal.md), sehingga hasil clone dapat langsung dicoba orang lain.
Enam akun BIZ memakai `biz12345`; perusahaan lain memakai pola masing-masing pada tabel.
Atur `BIZ_INITIAL_PASSWORD_MODE=random` sebelum inisialisasi untuk memilih password
acak per akun pada server. Pilihan mode hanya memengaruhi akun yang belum ada.
Password demo dapat langsung dipakai tanpa wajib diganti. Mode random tetap meminta penggantian saat login pertama.
Password yang sudah diganti tidak ditimpa saat restart atau pembaruan dari GitHub.

Simpan SQLite pada disk/volume persisten dan atur `BIZ_DATABASE_PATH` ke path absolutnya.
Ini menjaga akun dan transaksi saat aplikasi direstart atau kode diperbarui. Contoh Linux,
setelah dependensi, dataset, dan model disiapkan:

```sh
export BIZ_DATABASE_PATH=/var/lib/biz-district/electronics.sqlite3
export BIZ_LOCAL_DOMAINS=0
export BIZ_INITIAL_PASSWORD_MODE=random
./electronics/.venv/bin/python electronics/agent.py --host 127.0.0.1 --port 8081
```

Gunakan HTTPS pada reverse proxy yang meneruskan permintaan ke backend tersebut.
Untuk platform/container yang memerlukan bind semua antarmuka, atur `BIZ_BIND_HOST=0.0.0.0`;
server juga membaca variabel `PORT`. `BIZ_LOCAL_DOMAINS=0` memakai satu origin HTTPS
dengan path perusahaan seperti `/biz/` dan `/jne/`, tanpa pengalihan ke domain lokal.
Jangan menjalankan dua instance independen dengan
salinan database berbeda untuk satu aplikasi. Domain pada bagian berikut merupakan alias
komputer lokal, bukan konfigurasi DNS publik; uji URL dan navigasi domain produksi sebelum rilis.

`electronics/akun-lokal.md` merupakan daftar demo publik yang disertakan di GitHub.
Jangan unggah dokumen akun pada folder database, SQLite, backup, `.env`, atau hasil debug. File lokal itu
dikecualikan oleh `.gitignore`; file yang sudah pernah dilacak Git perlu diperiksa secara
terpisah sebelum push. Pada Linux, dokumen password yang baru diekspor hanya dapat dibaca
dan ditulis oleh pemilik file.

## Domain lokal

Pengaturan ini memberi nama alamat di komputer sendiri. Buka PowerShell sebagai Administrator dari root proyek dan jalankan satu kali.

~~~powershell
python electronics/local_domains.py
~~~

Hentikan server lama dengan Ctrl+C, kemudian jalankan kembali dari PowerShell biasa.

~~~powershell
.\electronics\.venv\Scripts\python.exe electronics/agent.py
~~~

| Halaman | Alamat lokal |
| --- | --- |
| Tower Agent · peta distrik | http://www.toweragent.com/ |
| PT. Biz Indonesia Market | http://www.bizdistrik.com/ |
| CloudSoft | http://www.cloudsoft-bizdistrik.com/ |
| FurniWorks | http://www.furniworks-bizdistrik.com/ |
| QuickDeliver | http://www.quickdeliver-bizdistrik.com/ |
| TechMart | http://www.techmart-bizdistrik.com/ |
| JNE | http://www.jne-bizdistrik.com/ |
| J&T Cargo | http://www.jtcargo-bizdistrik.com/ |
| Pos Logistik Indonesia | http://www.poslogistik-bizdistrik.com/ |

Gunakan awalan **http://**. Alias disimpan dalam blok khusus pada file hosts Windows. Server menerima domain di port 80 dan alamat localhost di port 8081, dengan database simulasi yang sama. Tautan perusahaan di peta domain mengarah ke domain masing-masing. Website tetap mengikuti status online/offline perusahaan.

Untuk menghapus alias, jalankan perintah "python electronics/local_domains.py --remove" dari PowerShell Administrator. Saat membagikan proyek, tiap pengguna menjalankan pengaturan domain di komputernya.

## Menggunakan aplikasi

Panel **Kontrol simulasi → Mode saat mulai ulang** menyediakan kondisi awal dan
panduan pengujian. Selain stok sehat/kosong, dana terbatas, kerusakan, permintaan
naik, dan hari biasa, tersedia penantian Direktur, keputusan Ya/Tidak dan PO ganda,
pemasok termurah offline, ekspedisi termurah offline, hak akses, jam tutup, serta
pemulihan setelah restart. Pilih mode lalu gunakan **Mulai ulang skenario** dengan
akun simulator. **Otomatis · awal acak** memilih dari seluruh 13 kondisi awal.

Reset pada skenario persetujuan/restart menjalankan agen sampai usulan lolos
Keuangan dan menunggu Direktur (maksimal 60 giliran persiapan). Langkah dan memori
tersebut tetap dicatat; tidak ada persetujuan atau PO otomatis. Skenario hak akses
dan restart memerlukan tindakan nyata sesuai panduan. Untuk menguji restart,
hentikan/jalankan server dengan database yang sama; jangan memakai tombol reset.
Sesi legacy tanpa kalender tetap memakai enam kondisi awal lama.

Gerakan agen 3D memakai jalur yang mempertimbangkan meja, kursi, rak, dan area muat. Agen memutari furnitur saat berganti tugas, masuk kantor, dan keluar kantor. Target di rak diarahkan ke sisi yang dapat dijangkau.

Saat pemasok atau pengangkut di-offline-kan, agen di ruangannya berjalan ke pintu lalu menghilang. Saat perusahaan diaktifkan, agen masuk melalui pintu dan kembali ke tempat kerja. Ruangan yang dibuka dalam kondisi offline langsung kosong. Preferensi kurangi gerakan menampilkan perubahan secara langsung.

Website pemasok dan pengangkut mengikuti status online/offline perusahaan. Profil publik tetap dapat dibaca ketika perusahaan ditutup, dengan pemberitahuan status. Pemilik tetap dapat login untuk membuka kembali operasionalnya. Tab memeriksa status setiap tiga detik dan memuat ulang ketika status berubah.

- Buka **Perusahaan online / offline** di peta 3D, atau gunakan tombol di ruang pemasok dan pengangkut. Perusahaan offline keluar dari pemilihan PO baru. Pengemasan, keberangkatan, atau koreksi faktur yang masih membutuhkan perusahaan tersebut menunggu dibuka kembali. Barang yang sudah dalam perjalanan tetap diproses.
- Klik judul perusahaan untuk membuka portal, lalu pilih **Jadwal & negosiasi**. Pada akses pertama, atur sandi minimal delapan karakter untuk perusahaan itu. Portal menyimpan jadwal negosiasi, jadwal pengiriman, dan riwayat lengkap di SQLite. Ringkasan status kiriman dan penawaran yang sedang divisualisasikan tersedia di simulasi. Reset membersihkan catatan skenario dan sesi akses, dengan sandi tetap berlaku.
- **Control Tower** memuat lima output tiap RFQ, prakiraan tiga hari dan ROP dinamis, skor pemasok, event EPCIS, anomali, dan memori agen. Nama SAP, Oracle SCM, GPS/IoT dan PostgreSQL WMS menandai sumber aliran dalam simulasi. Objek EPCIS memakai pengenal lot lokal.

- **Dunia** memakai **Otomatis · awal acak** untuk sesi baru. Server mengundi kondisi awal lalu menjalankan penjualan, restok, negosiasi, pengiriman, dan pembayaran dalam satu sesi. Pilihan kondisi khusus tersedia untuk uji ulang. Pemilihan kondisi diterapkan saat **Mulai ulang skenario**. Klik lantai atau gedung vendor untuk melihat aktivitasnya.
- **BIZ Store di lantai 1** menggabungkan lobi, booth Laptop Lenovo di tengah, Printer Epson di kanan atas, Monitor Lenovo di kanan bawah, dan kasir di kiri. Klik pengunjung untuk melihat model, tujuan kunjungan, dan posisinya. Penjual menjawab pertanyaan di booth, kasir memeriksa barang dan mencatat pembayaran, dan petugas penyiapan mengisi booth setelah gudang menerima unit layak jual. Setiap booth memuat tiga model dengan harga tetap termasuk PPN dan stok masing-masing.
- **Laba perusahaan** menampilkan grafik pendapatan, laba kotor, dan saldo kas, serta rincian faktur vendor, penjualan, dan posisi pajak.
- **Model agen** menampilkan metrik validasi dan pengujian serta model pilihan tiap agen.
- **Pasokan & pengiriman** menampilkan stok tiap vendor, kapasitas tersedia, skor risiko setelah penawaran, serta jumlah, rute, tenggat, dan faktur per kiriman. Gunakan **+**, **−**, atau **Lihat semua** untuk mengatur peta 3D.
- Klik lantai BIZ, gedung pemasok, atau terminal pengangkut untuk membuka **Profil**, **Aturan**, dan **Biaya logistik** perusahaan. Biaya logistik merangkum ongkir pada faktur terbuka dan dibayar. Kalkulator dapat membandingkan estimasi biaya tetap dan biaya per unit untuk sebuah kiriman.
- Klik **nama perusahaan** di dalam gedung untuk membuka profil satu halaman dengan desain perusahaan tersebut. Tombol **Login** di header mengarahkan akun ke ruang kerjanya. Aturan operasional, biaya aktual, dan rute tersedia secara privat sesuai hak akun.

Tombol **Mulai ulang skenario** mengembalikan stok, kas, riwayat, dan pencatatan pajak lokal ke kondisi awal skenario terpilih.

### Mencoba skenario barang rusak

1. Di tab **Dunia**, pilih **Barang rusak → koreksi faktur**.
2. Klik **Mulai ulang skenario** dan ikuti aktivitas gudang, vendor, dan keuangan. Gunakan **Jeda** dan **Giliran berikutnya** untuk melihat tiap keputusan.
3. Buka **Laba perusahaan** untuk membandingkan faktur awal dengan faktur setelah koreksi, serta jumlah barang layak jual dan rusak.

### Mencoba lonjakan permintaan dan penurunan kapasitas

1. Pilih **Permintaan naik → pasokan terbatas** di tab **Dunia**, lalu klik **Mulai ulang skenario**.
2. BIZ membutuhkan 30 Laptop dengan tenggat empat hari simulasi. Kapasitas vendor pertama, CloudSoft Corp., turun dari 7 menjadi 4 unit per periode. Buka gedung vendor untuk melihat stok dan sisa kapasitasnya.
3. Pantau **Pasokan & pengiriman**. Pengadaan mengalokasikan kebutuhan ke beberapa vendor dan memilih layanan pengiriman. Setelah pemasok mengemas pesanan, kendaraan berangkat dari terminal pengangkut, berhenti menjemput barang di vendor, lalu mengantar ke Gudang BIZ. Gudang memproses kiriman menurut urutan jadwal kedatangan. Keuangan mencocokkan dan membayar setiap faktur.

Pengangkut yang dapat dipilih adalah [JNE](https://www.jne.co.id/jtr-id), [J&T Cargo](https://www.jtcargo.id/serviceProducts), dan [Pos Logistik Indonesia](https://admin-piol.posindonesia.co.id/media/AR%20POS%202024%20HiRes.pdf). Kapasitas per kiriman, ongkir, rute, dan jadwal yang terlihat di aplikasi adalah parameter simulasi. Rujukan resmi digunakan untuk identitas dan profil perusahaan.

## Alur simulasi dan model

Modul keputusan ada di `agents/`, penyimpanan dan kontrol akses di `database/`, pembacaan sumber data di `datasets/`, pelatihan di `training/`, dan konfigurasi lokasi di `paths.py`. Perintah pelatihan lama tetap tersedia dari folder utama proyek.

Memori agen merekam keputusan dan fakta dari state transaksi yang sama. Gunakan `GET /api/memory` atau `GET /api/memory/<role>` untuk membacanya. Uji Python dapat dijalankan dengan `python -m unittest discover -s electronics/tests`, dan uji frontend dengan `node electronics/tests/check-3d-integration.cjs`.

Server menjalankan satu pengatur waktu bersama. Pada kecepatan 1×, siang 06.00–18.00 berlangsung 10 menit dan malam berlangsung 30 detik; toko buka 08.00–17.00. Browser hanya membaca pembaruan; membuka banyak tab tidak menambah giliran. Server menyimpan dunia dan audit keputusan dalam transaksi SQLite. Dunia terus berjalan selama server hidup, meskipun browser ditutup.

| Agen | Model utama | Peran |
| --- | --- | --- |
| Pembeli | Logistic Regression | Benchmark minat beli; mode kalender memakai perilaku pelanggan dan batas anggaran. |
| Penjual | Gradient Boosting | Benchmark pelayanan; stok aktual tetap menjadi batas wajib. |
| Stock | Logistic Regression | Memperkirakan kebutuhan restok dari stok, permintaan tercatat, dan titik pesan. |
| Pengadaan | SVM | Memprioritaskan vendor untuk dimintai penawaran. |
| Vendor | SVM | Benchmark tawaran berdasarkan batas harga dan kapasitas. |
| Negosiasi | KNN | Menilai apakah tawaran dapat disepakati. |
| Keuangan | KNN | Membandingkan kelayakan pembelian; keputusan akhir mengikuti kas, anggaran, dan proyeksi laba. |

Mode kalender menggunakan Gradient Boosting Regressor untuk prakiraan permintaan, dua Logistic Regression untuk risiko terlambat/rusak, KNN untuk respons negosiasi, dan SVM untuk prioritas pemasok. Seluruh hasil model ini berasal dari evaluasi sintetis, bukan validasi transaksi elektronik nyata.

Pencatatan beban dan pajak manual BIZ dinonaktifkan secara default, termasuk melalui API. PPN pada faktur pemasok tetap berjalan. `BIZ_MANUAL_FINANCE=1` hanya mengaktifkan kembali kompatibilitas pencatatan manual; perubahan dicatat beserta akun pelakunya. Installer memakai model prediktif yang sudah tersedia (`--ensure`) agar instalasi ulang tidak melatih ulang tanpa kebutuhan.

Saat stok rendah atau kebutuhan mendatang diperkirakan melebihi persediaan, agen Stock mengajukan restok. Jika dana kurang, permintaan tetap tersimpan dan toko melayani penjualan dari stok yang tersedia. Dana pengadaan diisi kembali dari modal barang yang terjual dan 50% laba kotor positif. Saat kas bebas dan anggaran cukup untuk melanjutkan, Pengadaan memproses permintaan yang tertahan.

Pengadaan membandingkan penawaran empat pemasok. Tiap pemasok mendapat hingga tiga putaran tawar balik dan dapat menawarkan sebagian dari kebutuhan. Sebelum persetujuan keuangan, fase penawaran ekspedisi memperlihatkan pilihan layanan tiga pengangkut dan menandai layanan terpilih. Pengalokasi memeriksa tenggat, stok, kapasitas, anggaran, dan target laba. Biaya yang dibandingkan meliputi barang, ongkir tetap/per unit, PPN simulasi, dan penalti biaya barang × skor risiko × 0,15.

Menu **Pengadaan** di portal BIZ memperlihatkan perbandingan stok dan harga dasar vendor untuk sembilan model. Portal setiap pemasok memuat **Katalog & harga**, sementara estimasi ongkir kurir memakai model dan harga dasar yang dipilih. Harga dasar simulasi dicatat sebelum PPN dan ongkir. Sumber harga jual dan acuan biaya lokal ada di `store_catalog.py`.

Stok dan kapasitas vendor disimpan di SQLite. Saat pesanan disetujui, stok dan kapasitasnya berkurang. Setiap 24 giliran kapasitas terisi kembali dan stok bertambah sampai batas simulasi. Rute memakai graf distrik dengan terminal pengangkut sebagai bagian perjalanan. Layanan ekspres memakai koridor selatan, dengan ongkir dan waktu tempuh yang berbeda dari layanan reguler. Hari simulasi mengikuti kedatangan, sedangkan giliran memajukan langkah kerja agen.

Keuangan mencadangkan total semua faktur yang disetujui. Tiap pembayaran kemudian mengurangi kas dan melepas cadangan faktur tersebut. Saat barang rusak, faktur mengurangi nilai barang yang tidak lolos penerimaan. Ongkir tetap menjadi biaya kiriman.

Pada uji barang rusak, dua unit pada kiriman pertama dipisahkan untuk retur. Mode otomatis juga dapat memunculkan barang rusak pada kiriman lain. Keuangan menahan pembayaran sampai vendor menerbitkan faktur pengganti. Kas dan PPN masukan dicatat berdasarkan faktur pengganti, lalu selisih dana dikembalikan ke anggaran pengadaan.

## Dataset dan pelatihan

CSV `spend_analysis_dataset.csv` memberi acuan produk, vendor, dan harga dari 146 transaksi elektronik dalam 500 baris. Jika CSV belum ada di salinan repositori, unduh arsip sumber dan ekstrak berkas CSV ke `electronics/data/spend_analysis_dataset.csv`. [Company Purchasing Dataset oleh Shahriar Kabir di Kaggle](https://www.kaggle.com/datasets/shahriarkabir/company-purchasing-dataset)

Dataset tambahan [Supply Chain Shipment Pricing Data di Kaggle](https://www.kaggle.com/datasets/divyeshardeshana/supply-chain-shipment-pricing-data) melatih CatBoost untuk memberi skor keterlambatan pemasok. Jadwal di simulator mengikuti jadwal historis yang dikonversi ke hari simulasi. Pada validasi, jadwal acuan menghasilkan galat lebih rendah daripada model regresi. Lihat [sumber, pembagian data, dan hasil uji pemasok](data/supplier/README.md).

Skenario barang rusak menggunakan aturan simulasi. Untuk melatih prediksi risiko kerusakan, gunakan data pemeriksaan penerimaan yang mencakup kiriman layak dan rusak, dengan produk, vendor, pengangkut, jumlah, dan kondisi barang.

Pelatihan membagi riwayat elektronik secara kronologis menjadi 100 baris latih, 23 validasi, dan 23 uji. Dari setiap bagian, `train.py` membuat 1.600 contoh berlabel per agen dengan seed berbeda. Label stok memakai stok setelah memenuhi permintaan. Label keuangan membandingkan dana tersedia dengan faktur termasuk PPN dan memeriksa proyeksi laba kotor. Sembilan algoritme dibandingkan. Model utama dipilih berdasarkan akurasi seimbang validasi dengan syarat berbeda antartujuh agen. Empat model cadangan disimpan per agen. Akurasi uji mengukur kesesuaian prediksi dengan aturan pemberian label.

Hasil pelatihan disimpan di `data/models.joblib` dan `data/metrics.json`. Untuk melatih ulang di Windows setelah instalasi, hentikan server dan jalankan dari root repositori.

```powershell
.\electronics\.venv\Scripts\python.exe electronics/train.py
```

## Kas dan pajak

Satu satuan dataset setara Rp10.000 di simulasi. Faktur vendor menampilkan harga dasar, PPN masukan, dan total pembelian. Penjualan mencatat PPN keluaran serta pendapatan sebelum PPN. Laba kotor adalah pendapatan dikurangi harga pokok penjualan.

PPN efektif 11% berlaku untuk skenario barang elektronik domestik nonmewah, dengan asumsi BIZ dan vendor berstatus PKP dan faktur masukan memenuhi syarat pengkreditan. Dashboard mencatat saldo PPN kumulatif sejak fitur aktif. [Ketentuan PPN DJP](https://pajak.go.id/id/peraturan/perlakuan-pajak-pertambahan-nilai-atas-impor-barang-kena-pajak-penyerahan-barang-kena)

Masukkan nominal PBB-P2 berdasarkan SPPT, atau nominal PPh Badan, PPh 21, PPh 23, dan Bea Meterai melalui formulir tagihan. **Catat setoran** mengurangi kas dan mencatat pembayaran di simulasi lokal. [Buku elektronik DJP](https://pajak.go.id/id/buku-elektronik-page)

## Aset 3D

Three.js merender distrik, animasi agen, dan interior di browser. Model Poly Pizza untuk gedung vendor, truk, sofa, laptop, monitor, dan printer dimuat dari berkas GLB lokal. Nama pembuat, sumber, dan lisensi tercantum di [kredit aset](web/assets/CREDITS.md).

## Struktur folder

| Lokasi | Isi |
| --- | --- |
| `install.py` | Instalasi lokal, penyiapan model, dan peluncuran server |
| `agent.py` | Entry point server, kompatibilitas fungsi lama, dan koordinasi API |
| `http_support.py` | Transport HTTP, buffering permintaan, header respons, dan listener eksklusif |
| `world_state.py` | Pembuatan, pemulihan, dan migrasi dunia dengan katalog yang diberikan pemanggil |
| `auth_api.py` | Batas otorisasi, validasi login, dispatcher, dan proyeksi workspace |
| `database/account_schema.py` | SQL skema akun dan migrasi lama; transaksi tetap milik pemanggil |
| `database/storage.py` | Penyimpanan dunia, observasi permintaan harian, dan antrean event |
| `domain.py`, `train.py` | Katalog, aturan label, pelatihan, dan evaluasi model |
| `supply_chain.py` | Stok vendor, pemilihan rute, dan pembagian pesanan |
| `supplier_data.py`, `supplier_training.py` | Profil pemasok, pelatihan, dan prediksi keterlambatan |
| `finance.py` | Pencatatan kas, grafik, dan pembayaran pajak |
| `web/` | Antarmuka, Three.js, dan aset 3D |
| `data/` | CSV sumber, metrik, model, dan database lokal |
| `tests/` | Tes alur penerimaan, pembayaran, dan integrasi tampilan 3D |

## Pengujian

Setelah instalasi, jalankan tes penerimaan dan koreksi faktur dari folder proyek.

```powershell
.\electronics\.venv\Scripts\python.exe -m unittest discover -s electronics/tests -v
```

Untuk menjalankan tes tampilan 3D, gunakan Node.js dari folder yang sama.

```powershell
node electronics/tests/check-3d-integration.cjs
```

Tes karakterisasi di `tests/test_refactor_contracts.py` membandingkan respons HTTP,
snapshot dunia kalender/legacy, dan skema SQLite dengan fixture sebelum refactoring.
`tests/check-renderer-contracts.cjs` membandingkan markup workspace byte demi byte.
Fixture sengaja tidak memuat password, token sesi, atau data pengguna. Jangan merekam
ulang fixture untuk menyembunyikan regresi; investigasi perbedaan terlebih dahulu.

Seluruh pemeriksaan frontend dan simulasi berulang dapat dijalankan dengan:

```powershell
Get-ChildItem electronics/tests/check-*.cjs | ForEach-Object {
    node $_.FullName
    if ($LASTEXITCODE -ne 0) { throw "Frontend check failed: $($_.Name)" }
}
.\electronics\.venv\Scripts\python.exe electronics/tests/run_simulation_qa.py --ticks 2400
```




## Akun lantai BIZ dan perusahaan

Notifikasi Direktur berupa badge jumlah usulan yang masih memerlukan keputusan/revisi, misalnya `5`. Melihat daftar tidak menghapus jumlah pengajuan. Jumlah mengikuti status aktual dan turun setelah keputusan tersimpan. Papan hanya dibuka lewat klik pengguna; tidak ada popup otomatis. Angka privat hanya dimuat melalui sesi Direktur.

L1 Toko: `toko.biz`; L2 Gudang: `gudang.biz`; L3 Keuangan: `keuangan.biz`; L4 Pengadaan: `pengadaan.biz`; L5 Negosiasi: `negosiasi.biz`; L6 Direktur: `direktur.biz`. Interior 3D dapat dilihat umum. Tombol papan membuka login khusus lantai; akun lantai lain ditolak oleh server. Akun lama `admin.biz` dinonaktifkan, dengan audit dan identitas historis tetap tersimpan.

Gunakan papan di lantai atau `/biz/floors/<floor>/` (seller, stock, finance, procurement, deal, director). Direktur juga tersedia di `/biz/direktur/`. Setiap lantai memiliki menu dan sesi sendiri. Hanya Direktur dapat memberi keputusan pengadaan; Pengadaan diisi otomatis oleh agen. Detail alokasi/rute hanya ada di Pengadaan. Direktur mendapat dokumen keputusan dan evaluasi agregat.

Empat pemasok dan tiga ekspedisi masing-masing memakai satu akun perusahaan: `admin.cloudsoft`, `admin.furniworks`, `admin.quickdeliver`, `admin.techmart`, `admin.jne`, `admin.jt-cargo`, `admin.pos-logistik`. Akun/password/ID yang sudah ada dipertahankan. Akun tidak dapat membaca data, mengunci sesi, atau mengubah status perusahaan lain.

Password demo sesuai `akun-lokal.md` dapat langsung dipakai tanpa wajib diganti; password acak wajib diganti saat login pertama. Password Direktur yang sudah diganti tetap berlaku. Dokumen lokal tidak mengikuti perubahan password dan tidak boleh diunggah. Sebelum migrasi dibuat backup `*.before-floor-accounts.bak`.

Akun `simulator` hanya untuk Pengaturan simulasi (waktu, interval, giliran manual, reset), tanpa akses ke data privat bisnis. Membuka banyak tab tidak menambah giliran. `/api/world` mengirim keadaan visual, bukan persediaan numerik aktual. Data privat memakai `GET /api/companies/biz/floors/<floor>`; keputusan memakai POST `/api/companies/biz/procurement-plans`. Control Tower tersedia melalui Analitik Pengadaan; memori agen dibatasi menurut lantai.

Pengujian antarmuka:

```powershell
node electronics/tests/check-3d-integration.cjs
node electronics/tests/check-floor-workspace.cjs
node electronics/tests/check-director-workspace.cjs
node electronics/tests/check-procurement-approval.cjs
```


## Landing page dan login tunggal

Setiap situs perusahaan hanya memiliki satu landing page publik dan satu tombol Login. Domain perusahaan hanya menerima akun perusahaan tersebut. Enam akun BIZ diarahkan ke lantai masing-masing; pemasok/ekspedisi menuju ruang kerja perusahaan sendiri. Akun simulator menggunakan kontrol simulasi pada distrik. Server menolak login, token, URL ruang kerja, serta API perusahaan lain, termasuk endpoint akses lama. Akun dan password lama dipertahankan.

Ruang kerja portal tampil langsung sebagai dashboard dengan sidebar, ringkasan, tabel, dan warna perusahaan; tidak membuka modal kedua. Papan kerja dalam distrik 3D tetap berupa dialog. Keluar atau sesi berakhir membersihkan panel privat. Portal Pengadaan menyediakan menu **Katalog & harga** yang membandingkan harga jual BIZ dengan harga katalog empat pemasok; akun pemasok hanya menerima katalog perusahaannya sendiri.

Profil BIZ dan empat pemasok menampilkan sembilan SKU aktif: tiga laptop Lenovo, tiga monitor Lenovo, dan tiga printer Epson, lengkap dengan merek, model, SKU, harga per unit, ketentuan PPN, dan detail produk. Harga BIZ mengikuti harga kasir; harga pemasok mengikuti penawaran katalog produk pada state aktif, bukan hasil negosiasi atau HPP. CPU/RAM/SSD belum ditetapkan per SKU sehingga tidak dikarang dalam profil. `product_catalogue.py` menjadi proyeksi data bersama dan `html_catalogue.py` merender kartu publik.

Bangunan dekoratif dua cangkang atap hijau di belakang CloudSoft (sisi utara distrik) mengikuti referensi bentuk yang diberikan, tanpa teks, marker, hitbox interaktif, akun, atau API Pemerintah. Fitur pengawasan lama tetap dihapus.

Halaman distrik tidak memiliki tombol Login umum. Setiap profil berisi hero, tentang perusahaan dan visi, produk/layanan, keunggulan, jejaring simulasi, FAQ, serta kontak. Tautan kembali ke distrik hanya ada satu di kanan header. Jejaring adalah hubungan dalam simulasi, bukan endorsement perusahaan nyata. Kontak lima perusahaan fiktif dapat diganti melalui `DEMO_CONTACTS` di `company_stories.py`; domain `.example` dan nomor bertanda `xx` adalah ilustrasi yang belum aktif. Ekspedisi menyediakan tautan kanal resmi. Formulir kebutuhan hanya menyusun draf lokal dan tidak mengirim atau menyimpan isinya ke server.

Kontrol skenario, kecepatan (1× / 1,3× / 2×), jeda dan satu giliran tersedia pada kartu kanan di bawah desain 3D. Aktivitas terbaru berada pada kartu kiri; pada layar kecil keduanya ditumpuk. Kendali dunia tetap memerlukan akun simulator. Lebar viewport lantai toko sama dengan lantai lain, dan papan dibuka melalui pin di dalam ruangan.

Uji tambahan login dan landing page: `node electronics/tests/check-unified-login.cjs` serta `python -m unittest discover -s electronics/tests -p test_landing_pages.py`. Model dan artefak training tidak diubah oleh pembaruan UI ini.


## Keputusan Direktur: Ya / Tidak

Detail usulan menempatkan kebutuhan, biaya, tenggat, kondisi terbaru, serta keterangan keputusan di atas dua tombol **Ya** dan **Tidak**. Rencana kedaluwarsa diganti otomatis oleh Agent Pengadaan melalui RFQ baru; tenggat lama dan audit tetap tersimpan. Pengganti memerlukan pemeriksaan Keuangan dan keputusan manusia baru. Keputusan Ya pada usulan yang masih layak menghasilkan satu PO melalui antrean aman; persetujuan lama tidak diwariskan ke pengganti. Penolakan tetap memakai jeda 18 giliran.

Perubahan kondisi setelah keputusan tetap diperiksa sebelum PO. Pembaruan otomatis dicatat sebagai `auto_refresh` pada audit SQLite. Rencana lama dipisahkan ke riwayat; usulan pengganti ditampilkan beserta referensi RFQ dan tenggat sebelumnya.

Klik booth Laptop, Monitor, atau Printer untuk melihat merek, model, foto, harga, dan status tersedia/habis setiap SKU. Klik ulang booth yang sedang terpilih tetap membuka detail. Data publik hanya memberi status ketersediaan; jumlah persediaan rinci tetap privat.

Foto katalog sembilan SKU berasal dari Lenovo PSREF dan halaman resmi Epson Indonesia. Berkas WebP disimpan di `web/assets/products/`; pemetaan foto dan rujukan ada di `product_media.py`. Foto digunakan sebagai representasi keluarga model; konfigurasi CPU/RAM/SSD tidak disimpulkan dari foto.

Daftar ID dan password demo untuk instalasi baru ada di [akun-lokal.md](akun-lokal.md).
Dokumen privat pada folder database mencatat password awal terakhir yang dibuat/reset,
bukan password pengguna setelah diganti. Akun yang sudah ada mempertahankan passwordnya.

### Pengelolaan dan pemulihan akun

Jalankan dari folder utama repositori:

```powershell
.\electronics\.venv\Scripts\python.exe electronics/manage_accounts.py list
.\electronics\.venv\Scripts\python.exe electronics/manage_accounts.py reset --username direktur.biz --mode demo
```

`list` menampilkan ID/hak akses tanpa password. `reset --all --mode demo` mengembalikan
seluruh akun aktif ke pola demo; `--mode random` menghasilkan password awal acak.
Reset mencadangkan SQLite, mencabut sesi target, mencatat audit; hanya mode random mewajibkan penggantian
password, dan mengganti baris akun pada dokumen privat agar tidak ada password ganda.
Transaksi, ID akun, dan hak akses tetap dipertahankan. Gunakan `--database PATH` sebelum
subperintah bila menargetkan SQLite lain; default mengikuti `BIZ_DATABASE_PATH`.
`init --mode demo` membuat akun yang belum ada tanpa menimpa password lama dan dapat
dijalankan sebelum model training tersedia. Mode lingkungan dibaca dari environment
proses; aplikasi tidak memuat file `.env` secara otomatis.


Label staf pada interior memakai nama peran, seperti **Agent Kasir**, **Agent Penjual**, dan **Agent Dispatch**. Klik label membuka dialog tugas divisi/perusahaan tersebut. Direktur tetap pengguna manusia. Daftar tugas bersumber dari `roomDuties` pada `web/room-jobs.js`; popup tidak menambah agen AI atau hak akses operasional.

## Kalender, permintaan harian, dan empat metode prediksi

Dunia menggunakan jam server dengan 10 menit simulasi per giliran. Pada kecepatan
1×, siang 06.00–18.00 berlangsung 10 menit nyata dan malam 18.00–06.00 berlangsung
30 detik nyata. Kecepatan 2× membagi dua durasi tersebut. BIZ Store tetap melayani
pukul 08.00–17.00. Server menyesuaikan jeda antargiliran; perubahan hari, permintaan,
dan ETA tetap memakai jam simulasi yang sama, termasuk setelah restart.

PO yang sudah disetujui tetap diperiksa ulang, kemudian dapat diterbitkan saat
kiriman lain sedang menunggu kedatangan atau perusahaan lain sedang tutup. Kasus
pemenuhan disimpan dalam antrean persisten dan dilanjutkan saat siap, sehingga
kiriman lama tidak mengunci semua rencana baru. Kebutuhan produk lain tetap dapat
disusun menjadi RFQ dan usulan baru saat kiriman pertama menunggu ETA, meskipun
belum ada persetujuan kedua. Stok, kapasitas, anggaran, dan
keputusan Direktur tetap berlaku. Truk 3D berangkat dari terminal, menjemput di vendor,
mengantar ke Gudang BIZ, membongkar, lalu kembali ke terminal dan disembunyikan.
Pergantian log aktivitas tidak mengulang perjalanan; perjalanan visual yang selesai
tidak diputar ulang setelah refresh pada sesi browser dan sesi simulasi yang sama.
Animasi merupakan ilustrasi alur, sedangkan penerimaan aktual tetap mengikuti ETA
dan pemeriksaan pada data simulasi. Beberapa kiriman pada jalur yang sama dianimasikan berurutan.
Urutan penerimaan memakai ETA aktual setelah penundaan disimulasikan. Kiriman yang
sudah tiba tidak menunggu truk lain yang terlambat, termasuk pada antrean simpanan lama;
tanggal janji awal tetap disimpan untuk evaluasi keterlambatan.

Panel SVG di pojok kanan atas peta menampilkan negosiasi, perbandingan tiga ekspedisi,
pengemasan, pengiriman, dan pemeriksaan. Peta juga memiliki lima mobil lalu lintas.
Ruang L5 menampilkan perwakilan vendor aktif dengan seragam perusahaan dan popup tugas.
API publik hanya memberikan identitas pemeran dan status visual; harga tawaran,
kuantitas internal, dan prediksi tetap berada di API privat sesuai akun. Animasi
negosiasi berhenti di luar jam kantor; pelacakan kiriman tetap dapat terlihat.

Direktur melihat status penerbitan PO/pengemasan/pengiriman/pemeriksaan faktur
beserta ETA agregat tanpa memperoleh alokasi/rute pemasok. Dunia yang dijeda
ditandai pada panel Direktur. Pelanggan datang menurut jam/hari; antrean kedaluwarsa
dan toko tutup dibedakan dari kekurangan stok. Status perusahaan offline tetap terpisah.

Empat jenis algoritme aktif: Gradient Boosting Regressor (prakiraan permintaan), Logistic Regression terpisah (terlambat/rusak), KNN (respons tawaran), SVM (prioritas pemasok). Model utama klasifikasi lama dipilih dari empat jenis tersebut per agen berdasarkan validasi, tanpa kewajiban berbeda. Perhitungan kas, stok fisik, optimasi alokasi, dan keputusan Direktur tetap mengikuti batas bisnis. CatBoost SCMS dipertahankan sebagai benchmark historis; skenario kalender menggunakan jadwal sumber sebagai acuan dan Logistic Regression untuk skor risiko.

Pelatihan baru: jalankan `.venv/Scripts/python.exe -m training.predictive` dari folder `electronics`, atau jalankan installer. CSV pembelian lama tetap melatih benchmark agen; SCMS tetap menjadi referensi profil/jadwal dan benchmark historis. Model prediktif baru memakai perilaku elektronik sintetis, dengan seed train/validasi/test berbeda dan outcome pengiriman/negosiasi yang dibangkitkan independen dari prediksi. Hasil ini bukan validasi dunia nyata. Berkas `data/predictive-metrics.json` menjelaskan sumber serta metrik, `data/synthetic-demand.csv` memuat data forecast sintetis, dan `data/predictive.joblib` menyimpan model.

Dunia baru memiliki 28 hari riwayat sintetis awal per SKU (termasuk asumsi penjualan historis terpenuhi), diberi sumber `synthetic_bootstrap`; transaksi setelahnya diberi sumber `simulation`. Ini bukan transaksi perusahaan nyata. SQLite menyimpan `daily_demand` dan `demand_events`, terpisah menurut sesi. Data harian tersedia hanya pada ruang kerja Toko, Gudang dan Pengadaan; Direktur menerima ringkasan usulan. Riwayat lama dipertahankan, tanpa mengarang transaksi lama.

Uji kalender dan prediksi: `python -m unittest discover -s electronics/tests -p test_calendar_predictions.py`. Fixture bisnis lama secara eksplisit memakai `calendar_enabled=False` untuk menjaga kontrak simpanan/putaran terdahulu; uji kalender baru menjalankan persetujuan sampai seluruh faktur dibayar tanpa lompatan waktu.

### Membaca evaluasi model

Halaman Model Agen memisahkan prediksi bisnis elektronik, benchmark peniruan aturan bisnis, dan eksperimen historis kesehatan. Latih/validasi/uji untuk klasifikasi memakai balanced accuracy yang sama; forecast memakai MAE dalam unit (lebih rendah lebih baik). Baseline klasifikasi selalu memilih kelas mayoritas dari data latih, bukan mengambil kelas mayoritas data uji. Nilai baseline bukan skor training. Celah latih–validasi adalah informasi pembanding, bukan vonis otomatis overfitting. Benchmark aturan 100% tidak membuktikan akurasi forecasting dunia nyata. Seed skenario berbeda tetap berasal dari kebijakan pembangkit yang sama.

Untuk memperbarui laporan model tersimpan tanpa mengubah bobot, jalankan `.venv/Scripts/python.exe -m training.evaluation` dari folder `electronics`. Perintah menolak laporan sumber pembelian yang checksum-nya berubah. Pelatihan berikutnya juga menyimpan skor training dan baseline secara langsung.
