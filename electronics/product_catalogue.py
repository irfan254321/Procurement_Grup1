"""Price projections shared by public profiles and authorized workspaces.

Only published catalogue prices appear here: no negotiated prices, inventory,
cost of goods, margins, RFQs, or other companies' private records.
"""
from functools import lru_cache

from finance import SCALE, VAT_RATE, vat
from store_catalog import make_store_catalog, sale_unit_price
from product_media import photo


@lru_cache(maxsize=1)
def default_products():
    from domain import make_catalog, read_purchases
    return make_store_catalog(make_catalog(read_purchases()))


def catalogue(products=None, company='PT. Biz Indonesia Market'):
    rows = []
    for product in default_products() if products is None else products:
        biz = company == 'PT. Biz Indonesia Market'
        offer = next((offer for offer in product.get('vendors', []) if offer['name'] == company), None)
        if not biz and not offer:
            continue
        amount = sale_unit_price(product) if biz else offer['price']
        rows.append({
            **photo(product['name']),
            'sku': product['name'], 'category': product.get('category', product['name']),
            'brand': product.get('brand', 'Belum ditetapkan'),
            'model': product.get('model', product.get('display_name', product['name'])),
            'display_name': product.get('display_name', product['name']), 'company': company,
            'unit_price_idr': round(amount * SCALE), 'vat_rate': VAT_RATE,
            'vat_included': biz, 'freight_included': False,
            'vat_idr': round((amount - product['retail']) * SCALE) if biz else round(vat(amount) * SCALE),
            'price_basis': 'Harga jual BIZ · termasuk PPN 11%' if biz else 'Harga katalog pemasok · sebelum PPN 11% dan ongkir',
        })
    return rows


def supplier_catalogue(products, companies):
    return [row for company in companies for row in catalogue(products, company)]
