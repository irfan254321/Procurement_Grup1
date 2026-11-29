"""Public, non-confidential company narratives for the eight district portals.

The network below describes simulation relationships, not real endorsements.
Public pages never load procurement, financial, or account data.
"""
from html import escape


# Editable demonstration contacts. Reserved .example domains and non-dialable
# numbers deliberately keep these fictional identities separate from real people.
DEMO_CONTACTS = {
    'biz': ('halo@bizmarket.example', '+62 8xx 0000 1001', 'Jl. Niaga Elektronik No. 1, Kota BIZ', '@bizmarket.demo'),
    'cloudsoft': ('hello@cloudsoft.example', '+62 8xx 0000 1002', 'Jl. Inovasi Digital No. 12, Kota BIZ', '@cloudsoft.demo'),
    'furniworks': ('hello@furniworks.example', '+62 8xx 0000 1003', 'Jl. Ruang Karya No. 24, Kota BIZ', '@furniworks.demo'),
    'quickdeliver': ('hello@quickdeliver.example', '+62 8xx 0000 1004', 'Jl. Lintas Niaga No. 8, Kota BIZ', '@quickdeliver.demo'),
    'techmart': ('sales@techmart.example', '+62 8xx 0000 1005', 'Jl. Teknologi Raya No. 36, Kota BIZ', '@techmart.demo'),
}

STORIES = {
    "biz": {
        "eyebrow": "DISTRIBUSI ELEKTRONIK · B2B & RETAIL",
        "title": "Perangkat yang tepat.\nRantai pasok yang terhubung.",
        "intro": "PT. Biz Indonesia Market mempertemukan kebutuhan kerja dengan laptop, monitor, dan printer melalui jaringan pemasok dan pengiriman yang terkoordinasi.",
        "about_title": "Satu kebutuhan.\nBanyak tim, satu arah.",
        "about": "BIZ adalah perusahaan distributor elektronik dalam ekosistem simulasi BIZ District. Toko, gudang, pengadaan, negosiasi, dan keuangan bekerja bersama agar kebutuhan pelanggan dapat dipenuhi dengan mempertimbangkan ketersediaan, biaya, dan waktu.",
        "vision": "Membangun distribusi elektronik yang transparan, tanggap terhadap permintaan, dan dapat dipertanggungjawabkan.",
        "promise": "Keputusan pengadaan tetap berada di tangan manusia; agen membantu menyiapkan informasi dan menjalankan proses operasional.",
        "services": [("Laptop", "Perangkat kerja untuk produktivitas harian, dengan pilihan model pada katalog toko."), ("Monitor", "Layar untuk melengkapi kebutuhan ruang kerja dan memperluas area kerja digital."), ("Printer", "Perangkat cetak untuk dokumen usaha dan kebutuhan operasional kantor.")],
        "advantages": [("Pasokan kolaboratif", "Kebutuhan dapat dibagi ke beberapa pemasok sesuai kapasitas dan tenggat."), ("Persetujuan manusia", "Usulan diperiksa Keuangan lalu menunggu keputusan Direktur sebelum PO diterbitkan."), ("Penerimaan terverifikasi", "Gudang memeriksa kondisi barang sebelum penambahan stok dan pelunasan faktur.")],
        "partners": ["cloudsoft", "furniworks", "quickdeliver", "techmart", "jne", "jt-cargo", "pos-logistik"],
        "case": ("Ketika permintaan naik dan pasokan terbatas", "Pengadaan membandingkan penawaran, membagi kebutuhan, dan menilai opsi ekspedisi. Direktur meninjau usulan sebelum dana dicadangkan."),
        "faqs": [("Produk apa yang tersedia?", "BIZ berfokus pada laptop, monitor, dan printer. Ketersediaan aktual dilihat oleh tim Toko di ruang kerjanya."), ("Apakah setiap pengadaan berjalan otomatis?", "Agen menyusun usulan secara otomatis. PO baru diterbitkan setelah persetujuan Direktur dan pemeriksaan ulang kelayakan."), ("Bagaimana bila barang diterima dalam kondisi rusak?", "Gudang memisahkan barang bermasalah. Pembayaran ditahan sampai pemeriksaan dan koreksi faktur selesai.")],
        "contact_title": "Mari susun kebutuhan\nruang kerja Anda.",
        "location": "Menara BIZ · Distrik Elektronik (lokasi virtual)",
    },
    "cloudsoft": {
        "about_title": "Keterbukaan kapasitas.\nKepastian dalam kolaborasi.",
        "about": "CloudSoft adalah pemasok elektronik dalam BIZ District. Kami mengambil peran sebagai mitra pasokan yang menyampaikan kemampuan pemenuhan secara terukur, termasuk ketika kapasitas sedang terbatas.",
        "vision": "Menjadi mitra pasokan elektronik yang adaptif terhadap perubahan kebutuhan.",
        "promise": "Jumlah yang ditawarkan mengikuti stok dan kapasitas, sehingga perencanaan memiliki dasar yang jelas.",
        "services": [("Pasokan laptop", "Pilihan perangkat kerja untuk kebutuhan restok BIZ."), ("Monitor & printer", "Melengkapi kategori elektronik untuk operasional kantor."), ("Pemenuhan bertahap", "Penawaran parsial membantu BIZ menutup kebutuhan melalui kombinasi pemasok.")],
        "advantages": [("Kapasitas terbuka", "Penawaran mempertimbangkan batas pemenuhan periode berjalan."), ("Negosiasi terukur", "Harga dan jumlah dibahas dalam batas penawaran yang berlaku."), ("Siap berkolaborasi", "Pemenuhan parsial dapat melengkapi alokasi dari pemasok lain.")],
        "partners": ["biz", "jne", "jt-cargo", "pos-logistik"],
        "case": ("Berkolaborasi saat kapasitas menurun", "CloudSoft menawarkan jumlah yang dapat dipenuhi. BIZ dapat menutup kekurangan melalui pemasok alternatif tanpa memaksakan seluruh kebutuhan pada satu vendor."),
        "contact_title": "Bicarakan kebutuhan.\nTemukan kapasitasnya.",
        "location": "Kantor CloudSoft · Distrik Elektronik (lokasi virtual)",
    },
    "furniworks": {
        "about_title": "Dipersiapkan dengan rapi.\nDikirim dengan terencana.",
        "about": "FurniWorks adalah pemasok perangkat elektronik untuk jaringan BIZ. Fokus kami dalam simulasi adalah menyiapkan pesanan dari katalog sampai siap dijemput, dengan jumlah dan dokumen yang mengikuti kesepakatan.",
        "vision": "Mendukung ruang kerja produktif melalui pemenuhan perangkat yang tertata.",
        "promise": "Kesepakatan, persiapan barang, dan serah terima menjadi satu rangkaian yang dapat ditelusuri.",
        "services": [("Perangkat kerja", "Laptop dan monitor untuk mendukung kebutuhan produktivitas."), ("Perangkat cetak", "Printer untuk melengkapi kebutuhan administrasi pelanggan BIZ."), ("Persiapan pesanan", "Pengemasan barang dan kesiapan penjemputan setelah PO diterbitkan.")],
        "advantages": [("Persiapan terkoordinasi", "Barang disiapkan mengikuti jumlah pada pesanan yang disetujui."), ("Serah terima jelas", "Penjemputan terhubung dengan ekspedisi yang dipilih BIZ."), ("Dokumen dapat dikoreksi", "Temuan saat penerimaan ditindaklanjuti melalui koreksi faktur.")],
        "partners": ["biz", "jne", "jt-cargo", "pos-logistik"],
        "case": ("Dari kesepakatan ke area penjemputan", "Pesanan yang telah disetujui dikemas dan diserahkan ke pengangkut. Pemeriksaan akhir berlangsung saat barang tiba di Gudang BIZ."),
        "contact_title": "Kebutuhan kerja Anda,\nsiap kita bicarakan.",
        "location": "Kantor FurniWorks · Distrik Elektronik (lokasi virtual)",
    },
    "quickdeliver": {
        "about_title": "Siap di vendor.\nTerhubung ke pengangkut.",
        "about": "QuickDeliver adalah pemasok elektronik, bukan perusahaan ekspedisi. Dalam BIZ District, kami menawarkan perangkat, menegosiasikan pesanan, dan menyiapkannya untuk diambil mitra pengiriman.",
        "vision": "Memperpendek jarak koordinasi antara kesepakatan dan kesiapan barang.",
        "promise": "Penawaran, pengemasan, dan penjemputan mengikuti status pesanan yang sama.",
        "services": [("Laptop & monitor", "Perangkat elektronik untuk memenuhi permintaan restok BIZ."), ("Pasokan printer", "Melengkapi kategori perangkat cetak dalam katalog elektronik."), ("Kesiapan penjemputan", "Barang disiapkan setelah PO disetujui, lalu diambil ekspedisi terpilih.")],
        "advantages": [("Peran yang jelas", "Pemasokan dilakukan QuickDeliver; pengangkutan dilakukan mitra ekspedisi."), ("Tahapan terhubung", "Status pesanan menghubungkan penawaran sampai pengemasan."), ("Pemenuhan fleksibel", "Jumlah yang ditawarkan mengikuti stok dan kapasitas tersedia.")],
        "partners": ["biz", "jne", "jt-cargo", "pos-logistik"],
        "case": ("Tiga langkah menuju penjemputan", "Permintaan diterima, jumlah disepakati, lalu barang dikemas. Armada berangkat dari terminal ekspedisi untuk menjemputnya di QuickDeliver."),
        "contact_title": "Jelaskan kebutuhan.\nKita siapkan langkahnya.",
        "location": "Kantor QuickDeliver · Distrik Elektronik (lokasi virtual)",
    },
    "techmart": {
        "about_title": "Elektronik sebagai fokus.\nKetersediaan sebagai dasar.",
        "about": "TechMart memasok laptop, monitor, dan printer ke BIZ. Katalog menjadi titik awal pemilihan perangkat, sementara keputusan pemenuhan tetap mempertimbangkan stok, kapasitas, harga, dan jadwal.",
        "vision": "Menghubungkan kebutuhan perangkat dengan pilihan pasokan yang terukur.",
        "promise": "Setiap penawaran dikaitkan dengan produk dan jumlah yang dapat dipenuhi.",
        "services": [("Komputasi portabel", "Laptop untuk berbagai kebutuhan kerja pada katalog simulasi."), ("Ruang kerja digital", "Monitor sebagai pelengkap perangkat produktivitas."), ("Dokumen & cetak", "Printer untuk kebutuhan administrasi dan operasional bisnis.")],
        "advantages": [("Fokus kategori", "Tiga kategori inti memudahkan pencocokan kebutuhan BIZ."), ("Penawaran berbasis stok", "Jumlah penawaran memperhatikan persediaan yang tersedia."), ("Penerimaan terhubung", "Barang menjadi stok BIZ setelah proses pengiriman dan pemeriksaan.")],
        "partners": ["biz", "jne", "jt-cargo", "pos-logistik"],
        "case": ("Perjalanan perangkat dari katalog ke etalase", "Perangkat dipilih melalui proses pengadaan, disetujui Direktur BIZ, lalu dikirim untuk diperiksa sebelum tersedia di toko."),
        "contact_title": "Temukan perangkat.\nRencanakan pasokannya.",
        "location": "Kantor TechMart · Distrik Elektronik (lokasi virtual)",
    },
}

for slug, label, focus, vision in (
    ("jne", "JNE", "penjemputan dan pengantaran dari vendor ke Gudang BIZ", "Menghubungkan titik penjemputan dan penerimaan dengan koordinasi yang jelas."),
    ("jt-cargo", "J&T Cargo", "pemenuhan muatan kargo dan pilihan layanan pengiriman darat", "Membantu menyesuaikan kapasitas pengiriman dengan kebutuhan muatan."),
    ("pos-logistik", "Pos Logistik Indonesia", "koordinasi transportasi, muatan, dan serah terima gudang", "Menjaga kesinambungan perpindahan barang sampai titik penerimaan."),
):
    STORIES[slug] = {
        "about_title": {"jne": "Setiap titik terhubung.\nSetiap serah terima berarti.", "jt-cargo": "Muatan punya kebutuhan.\nRute punya pilihan.", "pos-logistik": "Dari ruang simpan.\nMenuju ruang usaha."}[slug],
        "about": f"Dalam BIZ District, {label} berperan sebagai mitra ekspedisi untuk {focus}. Profil ini menjelaskan peran dalam simulasi; tarif, kapasitas, dan waktu tempuh di aplikasi bukan penawaran komersial resmi.",
        "vision": vision,
        "promise": "Biaya, kapasitas, dan estimasi tiba dipertimbangkan bersama sebelum pengiriman dipilih.",
        "services": [("Penjemputan vendor", "Armada bergerak dari terminal menuju pemasok yang menyiapkan barang."), ("Angkutan darat", "Muatan mengikuti rute dan layanan yang dipilih pada pesanan."), ("Serah terima gudang", "Barang diantar ke Gudang BIZ untuk pemeriksaan kondisi dan pencatatan penerimaan.")],
        "advantages": [("Rute terencana", "Pemilihan rute mempertimbangkan jarak, biaya, dan estimasi waktu."), ("Kapasitas terukur", "Batas muatan digunakan dalam perencanaan pengiriman simulasi."), ("Pergerakan terlihat", "Alur terminal, vendor, dan gudang divisualisasikan pada distrik 3D.")],
        "partners": ["biz", "cloudsoft", "furniworks", "quickdeliver", "techmart"],
        "case": ("Terminal → vendor → Gudang BIZ", "Setelah penawaran ekspedisi dipilih dan PO disetujui, armada menuju vendor untuk mengambil barang, kemudian menyerahkannya kepada tim penerimaan BIZ."),
        "contact_title": {"jne": "Hubungkan kebutuhan\npengiriman Anda.", "jt-cargo": "Rencanakan muatan.\nTentukan langkah berikutnya.", "pos-logistik": "Mari hubungkan\nalur logistik Anda."}[slug],
        "location": f"Terminal {label} · Distrik Elektronik (lokasi virtual)",
        "official_url": {"jne": "https://www.jne.co.id/hubungi-kami", "jt-cargo": "https://www.jtcargo.id/", "pos-logistik": "https://www.poslogistics.co.id/"}[slug],
    }


def _text(value):
    return escape(value).replace("\n", "<br>")


def story_sections(slug, name, company_names, catalog_html=''):
    """Render accessible sections. No private simulation state is accepted here."""
    story = STORIES[slug]
    services = "".join(f'<article class="story-product" data-profile-reveal><span class="story-index">0{i}</span><h3>{_text(title)}</h3><p>{_text(copy)}</p></article>'
                       for i, (title, copy) in enumerate(story["services"], 1))
    advantages = "".join(f'<li><span class="story-index">0{i}</span><div><h3>{_text(title)}</h3><p>{_text(copy)}</p></div></li>'
                         for i, (title, copy) in enumerate(story["advantages"], 1))
    partners = "".join(f'<a href="/{partner}/"><span aria-hidden="true">↗</span>{escape(company_names[partner])}</a>' for partner in story["partners"])
    if slug in {"jne", "jt-cargo", "pos-logistik"}:
        faqs = [("Apakah tarif aplikasi merupakan tarif resmi?", "Tidak. Biaya, kapasitas, dan ETA di BIZ District merupakan parameter simulasi. Kebutuhan pengiriman nyata harus dikonfirmasi melalui kanal resmi perusahaan."), ("Dari mana armada berangkat?", "Armada berangkat dari terminal ekspedisi terpilih, mengambil barang di vendor, lalu mengantar ke Gudang BIZ."), ("Di mana status kiriman dilihat?", "Tim perusahaan masuk melalui tombol Login. Data internal hanya tersedia untuk akun perusahaan yang berwenang.")]
    else:
        faqs = story.get("faqs", [("Perangkat apa yang dipasok?", "Laptop, monitor, dan printer sesuai katalog elektronik dalam BIZ District."), ("Bagaimana pesanan diproses?", "BIZ meminta penawaran, membandingkan harga dan kapasitas, lalu menunggu persetujuan Direktur sebelum menerbitkan PO."), ("Apakah stok dan harga tampil di halaman ini?", "Merek, model, dan harga katalog tersedia di bagian Katalog & harga. Stok aktual, harga kesepakatan, dan riwayat transaksi hanya tersedia di ruang kerja setelah login.")])
    questions = "".join(f'<details><summary>{_text(q)}<span aria-hidden="true">+</span></summary><p>{_text(a)}</p></details>' for q, a in faqs)
    if story.get('official_url'):
        official = f'<a class="story-official" href="{story["official_url"]}" target="_blank" rel="noopener noreferrer">Kanal resmi {escape(name)} ↗</a><p class="story-note">Kontak, alamat fisik, dan media sosial resmi tersedia melalui situs perusahaan tersebut. Permintaan demo di bawah tidak dikirim ke perusahaan nyata.</p>'
    else:
        contacts = DEMO_CONTACTS[slug]
        rows = ''.join(f'<div><dt>{label}</dt><dd>{escape(value)}</dd></div>' for label,value in zip(('Email','WhatsApp / telepon','Alamat','Media sosial'),contacts))
        official = f'<dl class="story-contacts">{rows}</dl><p class="story-note">Kontak ilustrasi sementara · alamat fiktif · nomor dan kanal belum aktif.</p>'
    case_title, case_copy = story["case"]
    catalogue_link = '<a href="#katalog">Katalog & harga</a>' if catalog_html else ''
    return f'''
<nav class="story-jump profile-shell" aria-label="Bagian profil"><a href="#tentang">Tentang</a>{catalogue_link}<a href="#produk">Produk & layanan</a><a href="#keunggulan">Keunggulan</a><a href="#jejaring">Jejaring</a><a href="#faq">FAQ</a><a href="#kontak">Kontak ↗</a></nav>
<section id="tentang" class="story-about story-section profile-shell" aria-labelledby="story-about-title" data-profile-reveal><div><p class="profile-kicker">01 / TENTANG KAMI</p><h2 id="story-about-title">{_text(story["about_title"])}</h2></div><div class="story-about-copy"><p class="story-lead">{_text(story["about"])}</p><dl class="story-values"><div><dt>VISI</dt><dd>{_text(story["vision"])}</dd></div><div><dt>KOMITMEN</dt><dd>{_text(story["promise"])}</dd></div></dl></div></section>
<section id="produk" class="story-section story-products profile-shell" aria-labelledby="story-products-title"><div class="story-section-heading" data-profile-reveal><p class="profile-kicker">02 / PRODUK & LAYANAN</p><h2 id="story-products-title">Yang kami hadirkan<br>untuk kebutuhan Anda.</h2></div><div class="story-product-grid">{services}</div></section>
{catalog_html}
<section id="keunggulan" class="story-section story-advantages profile-shell" aria-labelledby="story-advantages-title" data-profile-reveal><div class="story-section-heading"><p class="profile-kicker">03 / CARA KAMI BEKERJA</p><h2 id="story-advantages-title">Alasan untuk<br>melangkah bersama.</h2><p>Nilai yang kami terapkan dalam ekosistem BIZ District.</p></div><ol>{advantages}</ol></section>
<section id="jejaring" class="story-section story-network profile-shell" aria-labelledby="story-network-title" data-profile-reveal><p class="profile-kicker">04 / JEJARING SIMULASI</p><h2 id="story-network-title">Terhubung dalam<br>satu ekosistem.</h2><p class="story-note">Hubungan operasional di aplikasi BIZ District; bukan pernyataan kemitraan komersial atau testimoni pelanggan nyata.</p><div class="story-partners">{partners}</div><article class="story-case"><span class="story-case-mark" aria-hidden="true">↗</span><div><p class="profile-kicker">CONTOH ALUR YANG DIDUKUNG</p><h3>{_text(case_title)}</h3><p>{_text(case_copy)}</p></div></article></section>
<section id="faq" class="story-section story-faq profile-shell" aria-labelledby="story-faq-title"><div data-profile-reveal><p class="profile-kicker">05 / PERTANYAAN UMUM</p><h2 id="story-faq-title">Sebelum kita<br>mulai.</h2></div><div class="story-questions">{questions}</div></section>
<section id="kontak" class="story-section story-contact profile-shell" aria-labelledby="story-contact-title" data-profile-reveal><div><p class="profile-kicker">06 / LANGKAH BERIKUTNYA</p><h2 id="story-contact-title">{_text(story["contact_title"])}</h2><p>{_text(story["location"])}</p>{official}</div><form class="story-inquiry" data-company-inquiry data-company-name="{escape(name)}"><fieldset data-inquiry-fields disabled><label for="inquiry-name">Nama / perusahaan Anda</label><input id="inquiry-name" name="customer" required maxlength="120" autocomplete="organization" placeholder="Nama atau perusahaan"><label for="inquiry-need">Kebutuhan Anda</label><textarea id="inquiry-need" name="need" required maxlength="2000" rows="3" placeholder="Produk atau layanan, jumlah, dan jadwal yang diharapkan"></textarea><button class="profile-button" type="submit">Susun permintaan ↗</button><p class="story-note">Draf lokal. Informasi tidak dikirim atau disimpan ke server.</p><div class="story-draft" hidden><label for="inquiry-draft">Draf permintaan</label><textarea id="inquiry-draft" readonly rows="6"></textarea><button type="button" data-copy-inquiry>Salin draf</button><p role="status" aria-live="polite" data-inquiry-status></p></div></fieldset></form></section>'''
