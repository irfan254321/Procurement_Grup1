"""Public company pages contain one sign-in and no operational navigation."""
import unittest
from html.parser import HTMLParser
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web_views import COMPANY_NAMES, company_site

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__();self.ids=[];self.login_buttons=0;self.ops=[];self.links=[];self.headings=0
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if 'id' in attrs:self.ids.append(attrs['id'])
        if tag=='button' and 'data-login-open' in attrs:self.login_buttons+=1
        if 'data-company-view' in attrs:self.ops.append(attrs)
        if tag=='a':self.links.append(attrs.get('href',''))
        if tag=='h1':self.headings+=1

class LandingTests(unittest.TestCase):
    def test_every_company_has_one_login_and_no_private_sections(self):
        for slug in COMPANY_NAMES:
            for online in (True,False):
                with self.subTest(slug=slug,online=online):
                    page=company_site(slug,online=online)
                    parser=PageParser();parser.feed(page)
                    self.assertEqual(parser.login_buttons,1)
                    self.assertEqual(len(parser.ids),len(set(parser.ids)))
                    self.assertFalse(parser.ops)
                    self.assertIn('site-login',parser.ids)
                    self.assertNotIn('company-panel',parser.ids)
                    self.assertNotIn('biz-finance',parser.ids)
                    self.assertIn('/unified-login.js',page)
                    self.assertEqual(parser.headings,1)
                    self.assertEqual(parser.links.count('/'),1)
                    for section in ('hero','tentang','produk','keunggulan','jejaring','faq','kontak'):
                        self.assertIn(section,parser.ids)
                    for link in parser.links:
                        if link.startswith('#'):
                            self.assertIn(link[1:],parser.ids,link)
                    self.assertNotIn('href="#login"',page)
                    self.assertIn('bukan pernyataan kemitraan komersial',page)
                    self.assertIn('Informasi tidak dikirim atau disimpan ke server',page)

    def test_district_has_no_general_login_button(self):
        page=(Path(__file__).resolve().parents[1]/'web'/'index.html').read_text(encoding='utf-8')
        parser=PageParser();parser.feed(page)
        self.assertEqual(parser.login_buttons,0)

    def test_named_domain_keeps_login_on_same_origin(self):
        page=company_site('jne',named_domain=True)
        self.assertIn('href="http://www.jne-bizdistrik.com/"',page)
        self.assertIn('href="http://www.bizdistrik.com/"',page)
        self.assertNotIn('href="/biz/"',page)
        self.assertIn('http://www.toweragent.com/',page)
