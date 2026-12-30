"""Shared generator for the guide sites.

Each site script builds a Site with its own theme, language, labels and nav,
then calls site.page(...) per page and site.finish(). Internal links in page
bodies are written as "@/<path>/" and resolved per page depth.
"""
import html, json, os, re, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
with open(os.path.join(ROOT, 'config.json'), encoding='utf-8') as _f:
    CFG = json.load(_f)
LAUNCH = bool(CFG.get('launch'))
if LAUNCH:
    _missing = [k for k in ('operator', 'contact_email') if not CFG.get(k)]
    if _missing:
        raise SystemExit('config.json: launch is true but these are empty: ' + ', '.join(_missing))
ROBOTS = '<meta name="robots" content="index, follow, max-image-preview:large">' if LAUNCH else '<meta name="robots" content="noindex, nofollow">'

UI = {
 'ru': dict(consent='Мы используем cookie для статистики посещений. Можно отказаться, сайт продолжит работать.', accept='Принять', decline='Отказаться', cookies='Настройки cookie',
            sent='Спасибо, заявка отправлена.', failed='Не удалось отправить заявку. Попробуйте ещё раз позже.', skip='К содержанию', nf='Страница не найдена', nf_text='Возможно, адрес изменился. Начните с главной страницы.',
            draft_note='Черновик: оператор сайта и контакт для обращений будут указаны перед запуском.', operator='Оператор сайта', email='E-mail', agree='Отправляя форму, вы соглашаетесь с', policy='политикой конфиденциальности'),
 'en': dict(consent='We use cookies to measure visits. You can decline and keep using the site.', accept='Accept', decline='Decline', cookies='Cookie settings',
            sent='Thank you, your request was sent.', failed='Your request could not be sent. Please try again later.', skip='Skip to content', nf='Page not found', nf_text='The address may have changed. Start from the home page.',
            draft_note='Draft: the site operator and a contact for requests will be added before launch.', operator='Site operator', email='Email', agree='By sending this form you accept the', policy='privacy notice'),
 'fr': dict(consent='Nous utilisons des cookies pour mesurer la fréquentation. Vous pouvez refuser et continuer à utiliser le site.', accept='Accepter', decline='Refuser', cookies='Gérer les cookies',
            sent='Merci, votre demande a été envoyée.', failed='L\'envoi a échoué. Veuillez réessayer plus tard.', skip='Aller au contenu', nf='Page introuvable', nf_text='L\'adresse a peut-être changé. Repartez de la page d\'accueil.',
            draft_note='Brouillon : l\'exploitant du site et un contact seront ajoutés avant le lancement.', operator='Exploitant du site', email='E-mail', agree='En envoyant ce formulaire, vous acceptez la', policy='politique de confidentialité'),
 'he': dict(consent='אנחנו משתמשים בעוגיות למדידת ביקורים. אפשר לסרב ולהמשיך להשתמש באתר.', accept='אישור', decline='סירוב', cookies='הגדרות עוגיות',
            sent='תודה, הפנייה נשלחה.', failed='שליחת הפנייה נכשלה. נסו שוב מאוחר יותר.', skip='דילוג לתוכן', nf='העמוד לא נמצא', nf_text='ייתכן שהכתובת השתנתה. התחילו מדף הבית.',
            draft_note='טיוטה: מפעיל האתר ופרטי הקשר יתווספו לפני ההשקה.', operator='מפעיל האתר', email='אימייל', agree='בשליחת הטופס אתם מאשרים את', policy='מדיניות הפרטיות'),
}
CONTACT_PATHS = ('kontakty/', 'contact/', 'kesher/')
PRIVACY_PATHS = ('privacy/', 'pratiyut/', 'confidentialite/')


def fmt(n, sep=' '):
    return f'{n:,}'.replace(',', sep)


class Site:
    def __init__(self, *, domain, lang, out, theme_css, fonts_href, logo, nav, labels,
                 footer_cols, footer_blurb, name, dir='ltr', updated='', date_iso='2026-12-30', sources=None, articles=()):
        self.domain, self.lang, self.dir, self.out, self.name = domain, lang, dir, out, name
        self.U = UI[lang]
        paths = [t for _, items in footer_cols for t, _ in items]
        self.contact = next(t for t in paths if t in CONTACT_PATHS)
        self.privacy = next(t for t in paths if t in PRIVACY_PATHS)
        self.theme_css, self.fonts_href, self.logo, self.nav = theme_css, fonts_href, logo, nav
        self.L, self.footer_cols, self.footer_blurb = labels, footer_cols, footer_blurb
        self.updated, self.date_iso, self.SRC = updated, date_iso, sources or {}
        self.articles = set(articles)  # only these pages end with the sources list
        if os.path.isdir(out):
            shutil.rmtree(out)
        os.makedirs(os.path.join(out, 'assets'))
        self.pages = []

    # ---------- helpers usable in bodies ----------
    def a(self, target, text, cls=''):
        c = f' class="{cls}"' if cls else ''
        return f'<a{c} href="@/{target}">{text}</a>'

    def related(self, items):
        return '<div class="related">' + ''.join(self.a(t, n) for t, n in items) + '</div>'

    def cta(self, content, title, text, button):
        return (f'<section class="band" style="padding-top:0"><div class="wrap"><div class="cta"><div><h2>{title}</h2><p>{text}</p></div>'
                f'<a class="btn" data-cta="{content}" href="@/{self.contact}">{button}</a></div></div></section>')

    def identity(self):
        """Who runs the site. Filled from config.json; launch is blocked while it is empty."""
        if not (CFG.get('operator') and CFG.get('contact_email')):
            return f'<div class="note">{self.U["draft_note"]}</div>'
        addr = f'<br>{html.escape(CFG["address"])}' if CFG.get('address') else ''
        mail = html.escape(CFG['contact_email'])
        return (f'<p><b>{self.U["operator"]}:</b> {html.escape(CFG["operator"])}{addr}<br>'
                f'<b>{self.U["email"]}:</b> <a href="mailto:{mail}">{mail}</a></p>')

    def facts(self, items, three=False):
        cls = 'facts three band' if three else 'facts band'
        inner = ''.join(f'<div class="fact"><b>{b}</b><span>{s}</span><small>{m}</small></div>' for b, s, m in items)
        return f'<section class="{cls}" aria-label="{self.L["facts_label"]}"><div class="wrap">{inner}</div></section>'

    def rows(self, items, mx, highlight=None):
        """items: (name, sub, value, label, link_target_or_None)"""
        out = []
        for name, sub, v, label, target in items:
            cls = 'row hl' if highlight and name == highlight else 'row'
            inner = (f'<div class="nm"><b>{name}</b><span>{sub}</span></div>'
                     f'<div class="bar" aria-hidden="true"><i data-w="{min(v / mx * 100, 100):.1f}"></i></div><div class="v">{label}</div>')
            out.append(f'<a class="{cls}" href="@/{target}">{inner}</a>' if target else f'<div class="{cls}">{inner}</div>')
        return '<div class="rows">' + ''.join(out) + '</div>'

    def lead_form(self, fields_html):
        # keep what visitors type out of Yandex session recordings
        fields_html = re.sub(r'<(input|textarea)(?![^>]*class=)', r'<\1 class="ym-disable-keys ym-hide-content"', fields_html)
        return (f'<form data-lead action="/api/lead" method="post">{fields_html}'
                '<label class="hp" aria-hidden="true">Website<input name="website" tabindex="-1" autocomplete="off"></label>'
                f'<p class="sub">{self.U["agree"]} {self.a(self.privacy, self.U["policy"])}.</p><button class="btn" type="submit">{self.L["submit"]}</button>'
                f'<div class="ok" role="status" data-sent="{self.U["sent"]}" data-failed="{html.escape(self.U["failed"])}"></div></form>')

    def sources(self, keys):
        items = ''.join(f'<li><a href="{self.SRC[k][1]}">{self.SRC[k][0]}</a></li>' for k in keys)
        return (f'<section class="band" style="padding-top:0"><div class="wrap"><h2 style="font-size:20px">{self.L["sources"]}</h2>'
                f'<ul class="sources">{items}</ul><p class="sub">{self.L["sources_note"]}</p></div></section>')

    # ---------- tracking and head ----------
    def head_tags(self, path):
        out = ''
        if not path:
            for key, name in (('google_verification', 'google-site-verification'), ('yandex_verification', 'yandex-verification'), ('bing_verification', 'msvalidate.01')):
                if CFG.get(key):
                    out += f'\n<meta name="{name}" content="{html.escape(CFG[key])}">'
        gtm = CFG.get('gtm_id')
        if gtm:
            section = path.split('/')[0] or 'home'
            out += f"""
<script>
window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}
gtag('consent','default',{{ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied',analytics_storage:'denied',wait_for_update:500}});
try{{if(localStorage.getItem('consent')==='granted')gtag('consent','update',{{ad_storage:'granted',ad_user_data:'granted',ad_personalization:'granted',analytics_storage:'granted'}})}}catch(e){{}}
dataLayer.push({{page_type:'{section}',language:'{self.lang}'}});
(function(w,d,s,l,i){{w[l]=w[l]||[];w[l].push({{'gtm.start':new Date().getTime(),event:'gtm.js'}});var f=d.getElementsByTagName(s)[0],j=d.createElement(s);j.async=true;j.src='https://www.googletagmanager.com/gtm.js?id='+i;f.parentNode.insertBefore(j,f)}})(window,document,'script','dataLayer','{gtm}');
</script>"""
        return out

    def body_top(self):
        return '' if LAUNCH else f'<div class="draft">{self.L["draft"]}</div>\n'

    def cookie_link(self):
        return f'<p><button type="button" class="linkbtn" data-cookies>{self.U["cookies"]}</button></p>' if CFG.get('gtm_id') else ''

    def consent_bar(self):
        if not CFG.get('gtm_id'):
            return ''
        return (f'<div class="consent" role="region" aria-label="Cookies" hidden><p>{self.U["consent"]}</p>'
                f'<div><button type="button" class="btn" data-consent="granted">{self.U["accept"]}</button>'
                f'<button type="button" class="btn ghost" data-consent="denied">{self.U["decline"]}</button></div></div>')

    # ---------- page ----------
    def page(self, path, title, desc, crumbs, body, h1=None, lede=None, srcs=None, head_extra=''):
        depth = path.count('/')
        up = '../' * depth
        Lk = lambda t: (up + t) or './'
        nav = ''.join(
            f'<a href="{Lk(t)}"' + (' aria-current="page"' if (t == path or (t and path.startswith(t))) and (t or not path) else '') + f'>{n}</a>'
            for t, n in self.nav)
        crumb_html = ''
        ld_items = [{'@type': 'ListItem', 'position': 1, 'name': self.L['home'], 'item': self.domain + '/'}]
        if crumbs:
            parts = [f'<a href="{Lk("")}">{self.L["home"]}</a>']
            for i, (t, n) in enumerate(crumbs):
                ld_items.append({'@type': 'ListItem', 'position': i + 2, 'name': n, 'item': f'{self.domain}/{t}'})
                parts.append(f'<a href="{Lk(t)}">{n}</a>' if t != path else f'<span aria-current="page">{n}</span>')
            crumb_html = f'<nav class="crumbs" aria-label="{self.L["crumbs"]}">' + ' / '.join(parts) + '</nav>'
        ld = json.dumps([
            {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': ld_items},
            {'@context': 'https://schema.org', '@type': 'Article', 'headline': h1 or title, 'inLanguage': self.lang,
             'dateModified': self.date_iso, 'mainEntityOfPage': f'{self.domain}/{path}', 'image': self.domain + '/assets/og.png',
             'author': {'@id': self.domain + '/#organization'}, 'publisher': {'@id': self.domain + '/#organization'}},
            {'@context': 'https://schema.org', '@type': 'Organization', '@id': self.domain + '/#organization', 'name': self.name,
             'url': self.domain + '/', 'logo': self.domain + '/assets/icon.png', **({'email': CFG['contact_email']} if CFG.get('contact_email') else {})}
        ] + ([] if path else [{'@context': 'https://schema.org', '@type': 'WebSite', '@id': self.domain + '/#website', 'name': self.name,
             'url': self.domain + '/', 'inLanguage': self.lang, 'publisher': {'@id': self.domain + '/#organization'}}]), ensure_ascii=False)
        if not crumbs:
            ld = json.dumps(json.loads(ld)[1:], ensure_ascii=False)
        head_band = ''
        if h1:
            head_band = (f'<section class="band pagehead"><div class="wrap">{crumb_html}<h1>{h1}</h1>'
                         + (f'<p class="lede">{lede}</p>' if lede else '')
                         + f'<p class="updated">{self.L["updated"]}: {self.updated}</p></div></section>')
        cols = ''.join(f'<div><p><b>{t}</b></p><ul>' + ''.join(f'<li><a href="{Lk(x)}">{n}</a></li>' for x, n in items) + '</ul></div>'
                       for t, items in self.footer_cols)
        doc = f'''<!DOCTYPE html>
<html lang="{self.lang}" dir="{self.dir}">
<head>
<meta charset="utf-8">
{ROBOTS}
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{self.domain}/{path}">
<meta property="og:type" content="{'article' if path else 'website'}">
<meta property="og:site_name" content="{self.name}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{self.domain}/{path}">
<meta property="og:image" content="{self.domain}/assets/og.png">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" href="{up}assets/icon.png">{self.head_tags(path)}
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="{self.fonts_href}" rel="stylesheet">
<link rel="stylesheet" href="{up}assets/site.css">
<script type="application/ld+json">{ld}</script>{head_extra}
</head>
<body>
{self.body_top()}<a class="skip" href="#main">{self.U["skip"]}</a>
<header class="top"><div class="wrap"><a class="logo" href="{Lk("")}">{self.logo}</a><nav class="scroll" aria-label="{self.L["nav"]}">{nav}</nav></div></header>
<main id="main">
{head_band}
{body}
{self.sources(srcs) if srcs and path in self.articles else ''}
</main>
<footer class="band"><div class="wrap"><div class="cols">
<div><p>{self.footer_blurb}</p><p>{self.L["disclaimer"]}</p>{self.cookie_link()}</div>
{cols}
</div></div></footer>
{self.consent_bar()}
<script src="{up}assets/site.js" defer></script>
</body>
</html>
'''.replace('<!--CRUMBS-->', crumb_html).replace('href="@/"', f'href="{up or "./"}"').replace('@/', up)
        dest = os.path.join(self.out, path, 'index.html')
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, 'w', encoding='utf-8') as f:
            f.write(doc)
        self.pages.append(path)

    def finish(self):
        with open(os.path.join(HERE, 'base.css'), encoding='utf-8') as f:
            base = f.read()
        with open(os.path.join(self.out, 'assets', 'site.css'), 'w', encoding='utf-8') as f:
            f.write(self.theme_css.strip() + '\n' + base)
        shutil.copy(os.path.join(HERE, 'site.js'), os.path.join(self.out, 'assets', 'site.js'))
        static = os.path.join(ROOT, 'static')
        if os.path.isdir(static):
            for f in os.listdir(static):
                shutil.copy(os.path.join(static, f), os.path.join(self.out, 'assets', f))
        rootfiles = os.path.join(ROOT, 'root')  # copied as they are to the site root (search engine verification files)
        if os.path.isdir(rootfiles):
            shutil.copytree(rootfiles, self.out, dirs_exist_ok=True)
        urls = ''.join(f'<url><loc>{self.domain}/{p}</loc><lastmod>{self.date_iso}</lastmod></url>\n' for p in self.pages)
        with open(os.path.join(self.out, 'sitemap.xml'), 'w', encoding='utf-8') as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + '</urlset>\n')
        # drafts stay crawlable so that crawlers can read the noindex tag
        with open(os.path.join(self.out, 'robots.txt'), 'w', encoding='utf-8') as f:
            f.write(f'User-agent: *\nDisallow: /api/\n\nSitemap: {self.domain}/sitemap.xml\n')
        with open(os.path.join(self.out, '404.html'), 'w', encoding='utf-8') as f:
            f.write(f'<!DOCTYPE html><html lang="{self.lang}" dir="{self.dir}"><head><meta charset="utf-8"><meta name="robots" content="noindex">'
                    f'<meta name="viewport" content="width=device-width, initial-scale=1"><title>{self.U["nf"]}</title><link rel="stylesheet" href="/assets/site.css"></head>'
                    f'<body><main class="band"><div class="wrap"><h1>{self.U["nf"]}</h1><p>{self.U["nf_text"]}</p><a class="btn" href="/">{self.L["home"]}</a></div></main></body></html>')
        print(self.domain, 'pages:', len(self.pages), 'LAUNCH' if LAUNCH else 'draft (noindex)')
