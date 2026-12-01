"""Presentation scenarios: public instructions and explicit simulator setup."""

from agents.availability import change_availability


def spec(label, opening, description, steps, expected, *, ready=False):
    return dict(label=label, opening=opening, description=description,
                steps=steps, expected=expected, ready=ready)


CATALOG = {
    'healthy': spec('Stok banyak · kas sehat', 'healthy', 'Uji penjualan normal dengan stok dan dana tersedia.',
        'Jalankan dunia; lihat transaksi akun Toko dan laporan Keuangan.', 'Penjualan mengurangi stok dan tercatat pada laporan.'),
    'normal': spec('Hari penjualan biasa', 'normal', 'Amati kedatangan pelanggan dan restok sehari-hari.',
        'Jalankan dunia; bandingkan permintaan harian dan stok.', 'Kebutuhan stok diproses agen dan tetap memerlukan Direktur.'),
    'stock': spec('Stok kosong → restok', 'stock', 'Uji alur lengkap dari kekurangan stok hingga penerimaan.',
        'Jalankan agen; buka akun Direktur dan tinjau usulan sebelum memilih Ya.', 'PO baru terbit setelah persetujuan dan pemeriksaan akhir.'),
    'cash': spec('Stok kosong → kas ditahan', 'cash', 'Uji pengadaan ketika kas atau anggaran belum cukup.',
        'Lihat alasan penahanan di Pengadaan/Keuangan; lanjutkan penjualan.', 'Pembelian tidak melampaui dana; kebutuhan tetap tercatat.'),
    'damage': spec('Barang rusak → koreksi faktur', 'damage', 'Uji inspeksi, karantina, penahanan, dan koreksi faktur.',
        'Setujui usulan yang layak; ikuti penerimaan Gudang dan faktur Keuangan.', 'Unit rusak tidak dijual dan faktur disesuaikan sebelum dilunasi.'),
    'supply': spec('Permintaan naik → pasokan terbatas', 'supply', 'Kebutuhan 30 unit saat kapasitas pemasok utama turun.',
        'Bandingkan alokasi pemasok dan ekspedisi; tinjau total usulan di Direktur.', 'Kebutuhan dibagi sesuai kapasitas, biaya, risiko, dan tenggat.'),
    'approval_wait': spec('Direktur belum setuju → stok menunggu', 'stock', 'Rencana siap ditinjau, tetapi belum ada keputusan manusia.',
        'Biarkan usulan menunggu; jalankan beberapa giliran dan lihat permintaan gagal.', 'Tidak ada PO atau pengurangan stok pemasok sebelum persetujuan.', ready=True),
    'approval_decision': spec('Direktur Ya / Tidak → uji keputusan & PO ganda', 'stock', 'Mulai dengan usulan yang sudah lolos Keuangan.',
        'Pilih Ya atau Tidak melalui akun Direktur. Coba ulangi keputusan yang sama.', 'Usulan layak yang disetujui menghasilkan satu batch PO; keputusan ganda ditolak. Keputusan Tidak menutup usulan dengan jeda 18 giliran.', ready=True),
    'supplier_offline': spec('Pemasok termurah offline → cari alternatif', 'stock', 'Pemasok dengan harga acuan terendah ditutup pada awal sesi.',
        'Jalankan negosiasi; periksa alternatif dan biaya di akun Pengadaan.', 'Agen memakai pemasok online yang layak; tidak memesan ke pemasok offline.'),
    'carrier_offline': spec('Ekspedisi termurah offline → rute alternatif', 'stock', 'Ekspedisi dengan ongkir penawaran termurah ditutup pada awal sesi.',
        'Jalankan penawaran ekspedisi; bandingkan ongkir, kapasitas, dan ETA.', 'Ekspedisi lain dipilih jika memenuhi syarat; jika tidak, rencana ditahan.'),
    'access_control': spec('Hak akses → uji akun lintas perusahaan/lantai', 'healthy', 'Panduan pemeriksaan login dan kerahasiaan menu.',
        'Coba akun FurniWorks di QuickDeliver, atau akun Gudang membuka Keuangan; lalu gunakan akun pemilik.', 'Akses silang ditolak oleh server. Simulator tidak memberi hak akses tambahan.'),
    'closing_time': spec('Jam tutup → malam & hari berikutnya', 'healthy', 'Mulai pukul 16.50 agar pergantian jam operasional segera terlihat.',
        'Jalankan satu giliran hingga 17.00; amati staf keluar dan tulisan TUTUP. Lanjutkan ke hari berikutnya.', 'Toko berhenti menerima transaksi di luar 08.00–17.00; data harian tersimpan.'),
    'restart_recovery': spec('Restart server → pulihkan usulan & transaksi', 'stock', 'Mulai dari rencana tersimpan untuk menguji pemulihan nyata.',
        'Tinjau/setujui usulan, lalu hentikan dan jalankan server yang sama tanpa Mulai ulang skenario.', 'Akun, keputusan, PO, dan transaksi pulih dari SQLite. Reset skenario berbeda dari restart server.', ready=True),
}

EXTRA_MODES = tuple(key for key in CATALOG if key not in {'healthy', 'normal', 'stock', 'cash', 'damage', 'supply'})
MODES = ('auto', *CATALOG)


def public_catalog():
    automatic = dict(id='auto', label='Otomatis · awal acak',
        description='Setiap mulai ulang memilih satu dari seluruh skenario, termasuk skenario pengujian baru.',
        steps='Lihat skenario terpilih dan ikuti panduannya; persetujuan Direktur tetap manual.',
        expected='Pilihan acak mengubah kondisi awal, bukan hak akses atau keputusan manusia.')
    return [automatic, *[dict(id=key, **{field: value[field] for field in ('label', 'description', 'steps', 'expected')})
                          for key, value in CATALOG.items()]]


def configure(world, scenario_id):
    entry = CATALOG[scenario_id]
    world['scenario'] = dict(id=scenario_id, label=entry['label'], description=entry['description'],
                             steps=entry['steps'], expected=entry['expected'])
    if scenario_id in {'supplier_offline', 'carrier_offline'}:
        product = world['products'][0]
        vendor = min(product['vendors'], key=lambda item: (item['price'], item['name']))
        if scenario_id == 'supplier_offline':
            closed = vendor['name']
        else:
            from supply_chain import quote_routes
            routes = quote_routes(world, vendor['name'], 6, vendor['price'])
            eligible = [route for route in routes if route['online'] and route['capacity'] >= 6]
            route = min(eligible, key=lambda route: (route['fixed_freight'] + 6 * route['unit_freight'], route['carrier']))
            closed = route['carrier']
        change_availability(world, closed, False)
        world['scenario']['description'] += ' Perusahaan yang ditutup: ' + closed + '.'
    if entry['ready'] or scenario_id in {'supplier_offline', 'carrier_offline'}:
        world['case'] = dict(product=world['products'][0]['name'], quantity=0, buy=False,
                             restock=6, deadline_days=12)
        world['phase'] = 'procurement'
    if scenario_id == 'closing_time' and 'calendar' in world:
        from agents.calendar import update_status
        world['calendar']['minute'] = 16 * 60 + 50
        update_status(world)
    return world


def prepare(world, advance):
    """Advance real agents to a pending draft; never approve or create a PO."""
    entry = CATALOG.get((world.get('scenario') or {}).get('id'))
    if not entry or not entry['ready'] or world['tick'] != 0:
        return
    for _ in range(60):
        if any(draft['state'] == 'pending' for draft in world.get('procurement_drafts', {}).values()):
            break
        advance(world)
