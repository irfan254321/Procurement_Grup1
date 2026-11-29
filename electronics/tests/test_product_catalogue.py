"""Displayed prices use active SKU values and never expose purchase internals."""
import unittest
from copy import deepcopy
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import agent
from product_catalogue import catalogue
from web_views import company_site
from finance import SCALE


class ProductCatalogueTests(unittest.TestCase):
    def test_biz_prices_match_checkout_and_have_model_and_brand(self):
        rows=catalogue(agent.CATALOG)
        self.assertEqual(len(rows),9)
        for row,product in zip(rows,agent.CATALOG):
            self.assertEqual(row['unit_price_idr'],product['retail_idr'])
            self.assertTrue(row['brand'] and row['model'])
            self.assertTrue(row['vat_included'])
            for private in ('units','cost','reference','vendors','agreed','margin'):
                self.assertNotIn(private,row)
        page=company_site('biz',products=agent.CATALOG)
        self.assertIn('Rp7.499.000',page)
        self.assertIn('IdeaPad Slim 3i 14IRH10',page)
        self.assertEqual(page.count('class="catalogue-card"'),9)

    def test_each_supplier_has_its_own_offer_prices_and_no_electronics_at_carriers(self):
        first_prices=[]
        for slug in ('cloudsoft','furniworks','quickdeliver','techmart'):
            name=agent.COMPANY_NAMES[slug]
            rows=catalogue(agent.CATALOG,name)
            self.assertEqual(len(rows),9)
            self.assertTrue(all(r['company']==name and not r['vat_included'] for r in rows))
            for row,product in zip(rows,agent.CATALOG):
                offer=next(o for o in product['vendors'] if o['name']==name)
                self.assertEqual(row['unit_price_idr'],round(offer['price']*SCALE))
            first_prices.append(rows[0]['unit_price_idr'])
            self.assertIn('Belum PPN 11% & ongkir',company_site(slug,products=agent.CATALOG))
        self.assertEqual(len(set(first_prices)),4)
        for company in ('JNE','J&T Cargo','Pos Logistik Indonesia'):
            self.assertEqual(catalogue(agent.CATALOG,company),[])

    def test_render_uses_current_product_prices_without_mutating_them(self):
        products=deepcopy(agent.CATALOG);products[0]['vendors'][0]['price']=123.4567
        before=deepcopy(products)
        name=products[0]['vendors'][0]['name'];slug=next(s for s,n in agent.COMPANY_NAMES.items() if n==name)
        page=company_site(slug,products=products)
        self.assertIn('Rp1.234.567',page)
        self.assertEqual(products,before)
