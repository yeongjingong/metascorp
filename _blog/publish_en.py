"""영문 수출 사례(_blog/posts-en/*.md)를 blog/en/ 으로 만듭니다. publish.py 실행 때 함께 실행됩니다.
파일 이름은 국문 원고와 같아야 하며, 두 글은 hreflang으로 서로 연결됩니다."""
import html, json, re

MAIL = "business@metas-corp.com"
MONTHS = "January February March April May June July August September October November December".split()


def has_en(root, stem):
    return (root / "_blog" / "posts-en" / f"{stem}.md").is_file()


def alternates(site, stem):
    ko, en = f"{site}blog/{stem}.html", f"{site}blog/en/{stem}.html"
    return (f'<link rel="alternate" hreflang="ko" href="{ko}"/>\n<link rel="alternate" hreflang="en" href="{en}"/>\n'
            f'<link rel="alternate" hreflang="x-default" href="{en}"/>')


def shell(base, head, body):
    """국문 틀의 스타일을 그대로 쓰고 글자만 영문으로"""
    styles = "\n".join(re.findall(r"<style>.*?</style>|<link href=\"\.\./assets[^>]*>|<link rel=\"stylesheet\"[^>]*>", base, re.S))
    icons = "\n".join(re.findall(r'<link rel="(?:icon|shortcut icon|apple-touch-icon)"[^>]*>', base))
    fix = lambda t: t.replace('"../assets', '"../../assets')
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
{head}
{fix(icons)}
<meta name="theme-color" content="#062338"/>
{fix(styles)}
<script defer src="../../assets/header.js?v=20270101-v1"></script>
<style>html body :where(h1,h2,h3,p,li,td,th){{word-break:normal;overflow-wrap:break-word}}
.en-list{{list-style:none;margin:28px 0 0!important;padding:0}}.en-list li{{margin:0;padding:24px 0;border-top:1px solid var(--line)}}
.en-list a{{color:var(--ink);text-decoration:none;font-weight:800;font-size:20px}}.en-list a:hover{{text-decoration:underline}}
.en-list small{{display:block;color:var(--muted);font-size:14px}}.en-list p{{margin:6px 0 0}}</style>
</head>
<body>
<header class="mh"><div class="mh-in">
<a class="mh-logo" href="index.html" aria-label="METAS CORPORATION case studies"><img src="../../assets/metas-logo-transparent.png" alt="METAS CORPORATION" width="162" height="54"/></a>
<button class="mh-btn" type="button" aria-label="Menu" aria-expanded="false" aria-controls="mhNav"><span></span><span></span><span></span></button>
<nav class="mh-nav" id="mhNav" aria-label="Main"><a href="index.html">Case studies</a><a href="{{KO}}" lang="ko" hreflang="ko">한국어</a></nav>
<a class="mh-cta" href="mailto:{MAIL}">Email us</a>
</div></header>

{body}

<footer class="ins-footer">
<div class="wrap">
<strong>METAS CORPORATION</strong>
<p>31 Sesil-ro, Haeundae-gu, Busan, Republic of Korea · Business Registration No. 353-02-00683</p>
<p><a href="mailto:{MAIL}">{MAIL}</a></p>
<p class="links"><a href="../../index.html" lang="ko">한국어 홈페이지</a><a href="../../privacy.html">Privacy policy (Korean)</a></p>
<small>© 2026 METAS CORPORATION. All rights reserved.</small>
</div>
</footer>
</body>
</html>
'''


def cta(title, text):
    e = html.escape
    return (f'  <div class="cta">\n    <h3>{e(title)}</h3>\n    <p>{e(text)}</p>\n    <a href="mailto:{MAIL}">{MAIL}</a>\n'
            '    <p class="agency">METAS CORPORATION is a trade agency in Busan, Korea. We find suppliers and handle negotiation, contracts, export clearance and shipping.</p>\n  </div>')


def build(pub):
    """반환: {경로: 내용}, [(사이트맵 주소, 수정일)]"""
    root, site, e = pub.ROOT, pub.SITE, html.escape
    base = (root / "_blog" / "template.html").read_text(encoding="utf-8")
    items, files, urls = [], {}, []
    for path in sorted((root / "_blog" / "posts-en").glob("*.md")):
        meta, body = pub.parse(path)
        if not (root / "_blog" / "posts" / path.name).is_file():
            raise ValueError(f"posts-en/{path.name}: 같은 이름의 국문 원고가 없습니다")
        y, m = meta["date"].split(".")
        items.append((meta["date"], path.stem, meta, body, f"{MONTHS[int(m) - 1]} {y}"))
    items.sort(key=lambda x: x[0], reverse=True)
    for _, stem, meta, body, when in items:
        url, title, mod = f"{site}blog/en/{stem}.html", meta["title"], meta["updated"].replace(".", "-")
        img, w, h, alt = pub.og_image(body, title)
        org = {"@type": "Organization", "name": "METAS CORPORATION", "url": site}
        ld = json.dumps({"@context": "https://schema.org", "@type": "BlogPosting", "headline": title, "description": meta["excerpt"],
                         "image": [img], "datePublished": mod, "dateModified": mod, "inLanguage": "en", "mainEntityOfPage": url,
                         "keywords": [t.strip() for t in meta["tags"].split(",")], "author": org, "publisher": org}, ensure_ascii=False).replace("<", "\\u003c")
        head = f'''<title>{e(title)} | METAS CORPORATION</title>
<meta name="description" content="{e(meta["excerpt"])}"/>
<link rel="canonical" href="{url}"/>
{alternates(site, stem)}
<meta property="og:locale" content="en_US"/>
<meta property="og:type" content="article"/>
<meta property="og:site_name" content="METAS CORPORATION"/>
<meta property="og:title" content="{e(title)}"/>
<meta property="og:description" content="{e(meta["excerpt"])}"/>
<meta property="og:url" content="{url}"/>
<meta property="og:image" content="{img}"/>
<meta property="og:image:width" content="{w}"/>
<meta property="og:image:height" content="{h}"/>
<meta property="og:image:alt" content="{e(alt)}"/>
<meta name="twitter:card" content="summary_large_image"/>
<script type="application/ld+json">{ld}</script>'''
        more = "".join(f'<li><a href="{s}.html">{e(x["title"])}</a><small>{e(x["label"])} · {wh}</small></li>' for _, s, x, _, wh in items if s != stem)
        main = f'''<article class="wrap">
  <nav class="crumb" aria-label="Breadcrumb"><a href="index.html">Case studies</a> › {e(meta["label"])}</nav>
  <div class="meta">{when} · {e(meta["label"])}</div>
  <h1>{e(title)}</h1>

{pub.render(body).replace('src="images/', 'src="../images/')}

{cta(meta["cta_title"], meta["cta_text"])}
  <section class="related"><h2>More export cases</h2><ul>{more}</ul></section>
</article>'''
        files[root / "blog" / "en" / f"{stem}.html"] = shell(base, head, main).replace("{KO}", f"../{stem}.html")
        urls.append((f"blog/en/{stem}.html", mod))
    if items:
        desc = "Export cases handled by METAS CORPORATION, a trade agency in Busan, Korea."
        head = f'''<title>Export Case Studies from Korea | METAS CORPORATION</title>
<meta name="description" content="{desc}"/>
<link rel="canonical" href="{site}blog/en/"/>
<meta property="og:title" content="Export Case Studies from Korea | METAS CORPORATION"/>
<meta property="og:description" content="{desc}"/>
<meta property="og:image" content="{pub.DEFAULT_IMAGE}"/>'''
        rows = "".join(f'<li><small>{e(x["label"])} · {wh}</small><a href="{s}.html">{e(x["title"])}</a><p>{e(x["excerpt"])}</p></li>' for _, s, x, _, wh in items)
        main = f'''<article class="wrap">
  <h1>Export case studies from Korea</h1>
  <p class="lead">METAS CORPORATION works with Korean manufacturers and overseas buyers, from finding a supplier to inspection, export clearance and shipping. These are orders we have handled.</p>
  <ul class="en-list">{rows}</ul>
{cta("Looking for a supplier in Korea?", "Send us your drawing or specification, quantity and destination. We will check what can be made and how it can be shipped.")}
</article>'''
        files[root / "blog" / "en" / "index.html"] = shell(base, head, main).replace("{KO}", "../index.html")
        urls.append(("blog/en/", max(u[1] for u in urls)))
    return files, urls
