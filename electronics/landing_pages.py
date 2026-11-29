"""One public landing page per company; operational menus require sign-in."""
from html import escape
import re
from company_stories import STORIES, story_sections
from product_catalogue import catalogue
from html_catalogue import catalogue_section


def landing_page(slug, name, profile, online, web, company_names, products=None):
    group='supplier' if slug in {'cloudsoft','furniworks','quickdeliver','techmart'} else 'carrier'
    description=profile.get('description','Distributor elektronik dan kolaborasi rantai pasok BIZ District.')
    content=profile.get('body','')
    if slug == 'biz':
        story = STORIES[slug]
        content = f'''<section id="hero" class="landing-biz profile-shell"><div class="landing-biz-copy"><p class="profile-kicker">{escape(story['eyebrow'])}</p><h1>{escape(story['title']).replace(chr(10), '<br>')}</h1><p>{escape(story['intro'])}</p><a class="profile-button" href="#kontak">Rencanakan kebutuhan Anda ↗</a></div><img src="/assets/biz-warehouse.webp" width="1536" height="1024" alt="Ilustrasi operasi gudang elektronik BIZ" fetchpriority="high"></section>'''
    else:
        # Marketing links stay on this one-page profile. Private operations are
        # reached exclusively through the single header Login button.
        destinations = {
            'ringkasan': ('produk', 'Jelajahi produk kami ↗'),
            'biaya-logistik': ('kontak', 'Bicarakan kebutuhan Anda ↗'),
            'aturan': ('keunggulan', 'Kenali cara kami bekerja'),
        }
        for old, (target, label) in destinations.items():
            content = re.sub(r'<a([^>]*)href="#' + old + r'"([^>]*)>.*?</a>',
                             lambda m: f'<a{m[1]}href="#{target}"{m[2]}>{label}</a>', content, flags=re.S)
        # The first existing section remains the distinct brand hero.
        content = content.replace('<section ', '<section id="hero" ', 1)
        content = content.replace('Dashboard menampilkan', 'Ruang kerja privat menampilkan')
    content += story_sections(slug, name, company_names, catalogue_section(catalogue(products, name)))
    if not online:
        # A closure affects operations, while the public company profile remains
        # available and the owner can still log in to reopen the company.
        content = f'''<aside class="landing-status profile-shell" aria-labelledby="offline-title"><div><strong id="offline-title">Perusahaan sedang offline</strong><p id="company-status-message" role="status">Layanan operasional ditangguhkan. Profil tetap dapat dibaca.</p><small id="company-status-time">Memeriksa status perusahaan…</small></div><button type="button" id="company-status-check" class="landing-login">Periksa status ↻</button></aside>''' + content
    styles='/landing.css' if slug=='biz' else f'/{group}-profiles.css'
    return f'''<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="{escape(description)}"><title>{escape(name)} | BIZ District</title><link rel="stylesheet" href="/company-profile.css"><link rel="stylesheet" href="{styles}"><link rel="stylesheet" href="/landing.css"><link rel="stylesheet" href="/unified-login.css"><script defer src="/unified-login.js"></script><script defer src="/landing.js"></script><script defer src="/company-status.js"></script></head><body class="company-profile profile-{slug}" data-company="{escape(name)}" data-company-path="/{slug}/" data-company-offline="{'false' if online else 'true'}"><a class="profile-skip" href="#konten">Lewati ke konten</a><header class="profile-header"><div class="profile-header-inner profile-shell"><a class="profile-brand" href="/{slug}/">{escape(name)}</a><nav class="landing-nav" aria-label="Navigasi perusahaan"><button type="button" class="landing-login" data-login-open><span class="login-symbol" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="12" cy="8" r="3"/><path d="M5 20v-2a7 7 0 0 1 14 0v2"/></svg></span><span>Login</span><svg class="login-arrow" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M5 12h14m-6-6 6 6-6 6"/></svg></button><a class="landing-district" href="/">Buka distrik <span aria-hidden="true">↗</span></a></nav></div></header><main id="konten">{content}</main><footer class="profile-footer"><div class="profile-footer-inner profile-shell"><div><p class="profile-footer-name">{escape(name)}</p><p>Profil perusahaan dalam simulasi BIZ District.</p></div><span class="story-note">Elektronik · Kolaborasi · Distribusi</span></div></footer>{(web/'login-dialog.html').read_text(encoding='utf-8')}</body></html>'''
