"""Accessible catalogue cards; product details work without JavaScript."""
from html import escape


def rupiah_idr(value):
    return 'Rp' + f'{value:,.0f}'.replace(',', '.')


def catalogue_section(rows):
    if not rows:
        return ''
    groups = []
    drawings = {
        'Laptop': '<rect x="22" y="14" width="116" height="72" rx="6"/><path d="M12 94h136l-9 10H21Z"/><path d="m64 43 11 10-11 10m20 0h15"/>',
        'Monitor': '<rect x="18" y="12" width="124" height="75" rx="5"/><path d="M80 87v17m-25 0h50m-72-29h94"/>',
        'Printer': '<rect x="25" y="38" width="110" height="51" rx="6"/><path d="M42 38V12h76v26M42 74h76v32H42Zm66-20h10"/>',
    }
    for category in ('Laptop', 'Monitor', 'Printer'):
        cards = []
        for row in (row for row in rows if row['category'] == category):
            price = rupiah_idr(row['unit_price_idr'])
            tax = 'Termasuk PPN 11%' if row['vat_included'] else 'Belum PPN 11% & ongkir'
            fields = [('Merek',row['brand']),('Model',row['model']),('Kategori',row['category']),('SKU aplikasi',row['sku']),('Penjual',row['company']),('Harga per unit',price),('Pajak',tax),('Pengiriman','Dihitung terpisah menurut rute dan jumlah')]
            specs = ''.join(f'<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>' for label,value in fields)
            artwork = (f'<img src="{escape(row["image"])}" alt="{escape(row["display_name"])}" width="800" height="600" loading="lazy" decoding="async">'
                       if row.get('image') else f'<svg viewBox="0 0 160 120" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linejoin="round">{drawings[category]}</svg>')
            cards.append(f'''<article class="catalogue-card" data-profile-reveal><div class="catalogue-visual" aria-hidden="true"><span>{escape(row['brand'])}</span>{artwork}<small>{escape(category)}</small></div><div class="catalogue-card-body"><p class="profile-kicker">{escape(row['brand'])} / {escape(category)}</p><h3>{escape(row['model'])}</h3><p class="catalogue-price">{price}<small>/ unit</small></p><p class="catalogue-tax">{tax}</p><details class="catalogue-detail"><summary>Detail produk <span aria-hidden="true">+</span></summary><dl>{specs}</dl><p class="story-note">{'Konfigurasi CPU, RAM, SSD, dan layar belum ditetapkan per SKU di katalog aplikasi.' if category=='Laptop' else 'Spesifikasi teknis rinci mengikuti konfigurasi SKU yang disepakati.'}</p></details><a class="catalogue-photo-source" href="{escape(row.get('image_source', '#katalog'))}" target="_blank" rel="noopener noreferrer">Foto: {escape(row['brand'])} ↗</a><a class="catalogue-inquire" href="#kontak">Tanyakan produk ini ↗</a></div></article>''')
        if cards:
            groups.append(f'<details class="catalogue-group" {"open" if category=="Laptop" else ""}><summary><span>{category}</span><small>{len(cards)} model <span aria-hidden="true">↗</span></small></summary><div class="catalogue-grid">{"".join(cards)}</div></details>')
    basis = 'Harga jual BIZ' if rows[0]['vat_included'] else 'Harga penawaran katalog ' + rows[0]['company']
    return f'''<section id="katalog" class="story-section catalogue-section profile-shell" aria-labelledby="catalogue-title"><div class="catalogue-heading"><div><p class="profile-kicker">KATALOG ELEKTRONIK / {len(rows)} SKU</p><h2 id="catalogue-title">Merek jelas.<br>Harga terlihat.</h2></div><div><p>{escape(basis)}. Pilih kategori dan buka detail setiap model.</p><p class="story-note">Harga simulasi dari katalog aktif aplikasi; bukan harga pasar langsung. Harga pemasok merupakan acuan awal sebelum negosiasi. Harga kesepakatan dan stok aktual tersedia di ruang kerja pemilik akun.</p></div></div>{''.join(groups)}</section>'''
