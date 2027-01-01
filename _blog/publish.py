#!/usr/bin/env python3
"""원고(_blog/posts/*.md)를 블로그 글로 발행합니다. 추가 설치 없이 python3만 있으면 됩니다.

  python3 _blog/publish.py          전체 원고를 검사하고 반영
  python3 _blog/publish.py --check  검사만 (파일을 바꾸지 않음)

하는 일: blog/<파일이름>.html 생성, 목록(blog/posts.json, blog/index.html, blog/cases.html, blog/products.html, blog/notice.html, business.html, index.html), sitemap.xml, rss.xml 갱신.
원고가 없는 기존 글은 건드리지 않습니다.
"""
from urllib.parse import quote
import hashlib
import datetime, html, json, re, sys
from email.utils import format_datetime
from pathlib import Path

import publish_en

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "_blog" / "posts"
SITE = "https://www.metas-corp.co.kr/"
DEFAULT_IMAGE = SITE + "assets/og-metas-corporation.jpg"
KST = datetime.timezone(datetime.timedelta(hours=9))
CATEGORIES = ["무역정보", "공지", "제품 정보", "수출 사례", "수입 사례"]
# 목록은 네 곳: 무역정보(blog/index.html), 수출입 사례(blog/cases.html), 취급품목 아래의 제품 정보(blog/products.html), 공지사항(blog/notice.html)
CASES, PRODUCTS, NOTICES = ("수출 사례", "수입 사례"), ("제품 정보",), ("공지",)
# 이 블로그의 중심은 메타스코퍼레이션의 무역대행이다. 관계사 공급 글(머리말에 supplier가 있는 제품 정보 글)은 메인 화면과 무역대행 글의 관련 글에 넣지 않는다
# 공급 글: 관계사 메타스인터내셔널(주)이 공급하는 제품. 머리말에 supplier: pac, coats, materials(제조사 지정 없는 그 밖의 품목) 중 하나
# metas-intl.com이 열리면 SUPPLY_SITE에 주소를 넣고 다시 실행하면 모든 공급 글에 링크가 붙습니다.
SUPPLY_NAME, SUPPLY_MAIL, SUPPLY_SITE = "메타스인터내셔널(주)", "sales@metas-intl.com", ""
SUPPLY_INTRO = "철강, 기계, 화학, 소재 등 산업 전반의 제품을 세계 유수 제조사에서 한국 시장에 공급하는 글로벌 산업재 전문기업, 관계사 <b>메타스인터내셔널(주)</b>의 제품과 관련 거래 사례를 소개합니다."
SUPPLIERS = {
    "pac": SUPPLY_INTRO + " 메타스인터내셔널(주)은 미국 Powder Alloy Corporation(PAC)의 한국 공식 수입 및 공급사입니다.",
    "coats": SUPPLY_INTRO + " 메타스인터내셔널(주)은 영국 코츠(Coats) 재봉사의 한국 정식 수입 및 공급사입니다.",
    "materials": SUPPLY_INTRO,
}
# 제품 정보 글의 품목 묶음(목록 화면의 탭). 바꾸면 assets/insight.js의 GROUPS도 같이 바꾼다
GROUPS = ["분말·특수소재", "재봉사·부자재", "가죽·신발", "배관·설비", "생활·포장재"]
REQUIRED = ["title", "excerpt", "date", "category"]
# 사진: ![설명](blog/images/폴더/파일.webp "사진 아래 글") — 연속된 줄은 나란히 배치
IMG = re.compile(r'!\[([^\]]+)\]\((blog/images/[\w./-]+)(?: "([^"]*)")?\)')
CTA_TITLE = "수입·수출 업무, 필요한 부분만 맡기실 수 있습니다"
CTA_TEXT = "품목과 예상 수량, 거래 국가를 알려주시면 담당자가 검토하여 연락드리겠습니다."


def section(category):
    """분류가 속한 메뉴 이름, 메뉴 주소, 분류 목록 주소"""
    if category in PRODUCTS:
        return "제품 정보", "products.html", "products.html"
    if category in NOTICES:
        return "공지사항", "notice.html", "notice.html"
    name, url = ("수출입 사례", "cases.html") if category in CASES else ("무역정보", "index.html")
    return name, url, f"{url}?c={category}"


def parse(path):
    m = re.match(r"---\n(.*?)\n---\n(.*)", path.read_text(encoding="utf-8"), re.S)
    if not m:
        raise ValueError("맨 위 --- 머리말이 없습니다")
    meta = {}
    for line in m.group(1).splitlines():
        if line.strip():
            k, sep, v = line.partition(":")
            if not sep:
                raise ValueError(f"머리말 형식 오류: {line}")
            meta[k.strip()] = v.strip()
    return meta, m.group(2).strip()


def inline(t):
    t = html.escape(t, quote=True)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)

    def link(m):
        ext = m.group(2).startswith("http")
        return f'<a href="{m.group(2)}"' + (' target="_blank" rel="noopener"' if ext else "") + f">{m.group(1)}</a>"
    return re.sub(r"\[([^\]]+)\]\(((?:https?://|\.\./)?[^\s):]+(?::[^\s)]*)?)\)", link, t)


def render(body):
    out, first = [], True
    for block in re.split(r"\n\s*\n", body):
        lines = [x.rstrip() for x in block.strip().splitlines()]
        if not lines:
            continue
        head = lines[0]
        if head.startswith("## "):
            if len(lines) > 1:
                raise ValueError(f"소제목 다음에 빈 줄이 필요합니다: {head}")
            out.append(f"  <h2>{inline(head[3:])}</h2>")
        elif all(x.startswith("- ") for x in lines):
            out.append("  <ul>" + "".join(f"<li>{inline(x[2:])}</li>" for x in lines) + "</ul>")
        elif all(re.match(r"\d+\. ", x) for x in lines):
            out.append("  <ol>" + "".join(f"<li>{inline(x.split('. ', 1)[1])}</li>" for x in lines) + "</ol>")
        elif all(x.startswith("|") for x in lines):
            rows = [[c.strip() for c in x.strip("|").split("|")] for x in lines]
            if len(rows) < 3 or any(len(r) != len(rows[0]) for r in rows):
                raise ValueError(f"표의 칸 수가 맞지 않습니다: {head}")
            th = "".join(f"<th>{inline(c)}</th>" for c in rows[0])
            tr = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows[2:])
            out.append(f'  <div class="table"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>')
        elif all(x.startswith("> ") for x in lines):
            out.append('  <div class="tipbox">' + inline(" ".join(x[2:] for x in lines)) + "</div>")
        elif all(IMG.fullmatch(x) for x in lines):
            figs = []
            for alt, src, cap in (IMG.fullmatch(x).groups() for x in lines):
                if not (ROOT / src).is_file():
                    raise ValueError(f"사진 파일이 없습니다: {src}")
                cap = f"<figcaption>{inline(cap)}</figcaption>" if cap else ""
                # 크기를 미리 적어 불러오는 동안에도 자리를 비워 두고, 글의 사진은 바로 불러온다(늦게 불러오면 사진이 없는 글처럼 보임)
                w, h = image_size(ROOT / src)
                size = f' width="{w}" height="{h}"' if w and h else ""
                figs.append(f'<figure><img src="{html.escape(src[5:])}" alt="{html.escape(alt)}"{size} decoding="async"/>{cap}</figure>')
            out.append(f'  <div class="photos n{min(len(figs), 3)}">' + "".join(figs) + "</div>")
        elif re.match(r"#|<|```|!\[", head):
            raise ValueError(f"지원하지 않는 서식입니다: {head}")
        else:
            cls = ' class="lead"' if first else ""
            out.append(f"  <p{cls}>" + inline(" ".join(lines)) + "</p>")
        first = False
    return "\n".join(out)


def check(path, meta, body, today):
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", path.stem) or path.stem in ("index", "cases", "products", "notice"):
        raise ValueError("파일 이름은 영문 소문자·숫자·하이픈만 사용합니다")
    for k in REQUIRED:
        if not meta.get(k):
            raise ValueError(f"머리말에 {k} 항목이 없습니다")
    if meta["category"] not in CATEGORIES:
        raise ValueError(f"category는 {' / '.join(CATEGORIES)} 중 하나여야 합니다")
    if "supplier" in meta and (meta["supplier"] not in SUPPLIERS or meta["category"] != "제품 정보"):
        raise ValueError(f"supplier는 제품 정보 글에만 쓰고, {' / '.join(SUPPLIERS)} 중 하나여야 합니다")
    if (meta["category"] in PRODUCTS) != (meta.get("group") in GROUPS):
        raise ValueError(f"제품 정보 글에는 group이 있어야 합니다: {' / '.join(GROUPS)}")
    if meta.get("date_text") and not meta["date"].startswith(meta["date_text"]):
        raise ValueError("date_text는 date의 앞부분(예: 2018.04)이어야 합니다")
    d = datetime.datetime.strptime(meta["date"], "%Y.%m.%d").date()
    if d.strftime("%Y.%m.%d") != meta["date"]:
        raise ValueError("날짜는 2026.01.05 형식이어야 합니다")
    if d > today:
        raise ValueError("미래 날짜입니다")
    if "[확인" in body or "TODO" in body:
        raise ValueError("확인 표시가 본문에 남아 있습니다")
    thumb = meta.get("thumbnail", "")
    if thumb and not (ROOT / thumb).is_file():
        raise ValueError(f"썸네일 파일이 없습니다: {thumb}")
    # 모든 글에는 대표 사진과, 본문을 설명하는 사진이나 그림이 1장 이상 있어야 한다
    if not thumb:
        raise ValueError("대표 사진(thumbnail)이 없습니다")
    if not IMG.search(body):
        raise ValueError("본문에 사진이나 그림이 없습니다. 내용을 설명하는 사진이나 그림을 1장 이상 넣으세요")
    return d


def image_size(path):
    """WEBP 크기 (추가 설치 없이 읽기)"""
    b = path.read_bytes()[:30]
    if b[12:16] == b"VP8 ":
        return int.from_bytes(b[26:28], "little") & 0x3FFF, int.from_bytes(b[28:30], "little") & 0x3FFF
    if b[12:16] == b"VP8L":
        n = int.from_bytes(b[21:25], "little")
        return (n & 0x3FFF) + 1, ((n >> 14) & 0x3FFF) + 1
    if b[12:16] == b"VP8X":
        return int.from_bytes(b[24:27], "little") + 1, int.from_bytes(b[27:30], "little") + 1
    return 0, 0


def og_image(body, title):
    """본문 첫 사진이 충분히 크면 공유 이미지로, 아니면 회사 기본 이미지"""
    for m in IMG.finditer(body):
        w, h = image_size(ROOT / m.group(2))
        if min(w, h) >= 280:
            return SITE + m.group(2), w, h, m.group(1)
    return DEFAULT_IMAGE, 1200, 630, "METAS CORPORATION - 글로벌 소싱과 수출입 무역대행"


def shown_date(p):
    return p.get("dateText", p["date"])


def row(p):
    """목록 한 줄 (검색엔진이 읽는 정적 HTML, 화면에서는 insight.js가 같은 모양으로 다시 그림)"""
    e = html.escape
    src = p.get("thumbnail", "")
    pic = (f'<span class="ins-thumb"><img src="{e(src[5:])}" alt="{e(p.get("alt", ""))}" loading="lazy"/></span>' if src else
           f'<span class="ins-thumb placeholder"><span><b>METAS</b>{e(p["category"])}</span></span>')
    return (f'<li class="ins-row"><a href="{e(p["url"][5:])}">{pic}<div><div><span class="ins-cat">{e(p["category"])}</span>'
            f'<span class="ins-date">{e(shown_date(p))}</span></div><h3>{e(p["title"])}</h3><p>{e(p["excerpt"])}</p></div></a></li>')


# 모든 페이지의 상단 메뉴. 여기만 바꾸고 publish.py를 실행하면 전체 페이지에 반영된다
NAV = [("회사소개", "index.html#about"), ("취급품목", "business.html"), ("제품 정보", "blog/products.html"), ("수수료 안내", "fee.html"),
       ("무역정보", "blog/index.html"), ("수출입 사례", "blog/cases.html"), ("공지사항", "blog/notice.html")]
STATIC = ("index.html", "business.html", "fee.html", "inquiry.html", "privacy.html",
          "blog/index.html", "blog/cases.html", "blog/products.html", "blog/notice.html")


def header(page, current=""):
    """page: 페이지 주소, current: 밑줄로 표시할 메뉴 주소"""
    def to(u):
        return (u[5:] if u.startswith("blog/") else "../" + u) if page.startswith("blog/") else u
    links = "".join(f'<a href="{to(u)}"{" aria-current=" + chr(34) + "page" + chr(34) if u == current else ""}>{n}</a>' for n, u in NAV)
    return ('<header class="mh"><div class="mh-in">\n'
            f'<a class="mh-logo" href="{to("index.html")}" aria-label="METAS CORPORATION 홈"><img src="{to("assets/metas-logo-transparent.png")}" alt="METAS CORPORATION" width="162" height="54"/></a>\n'
            '<button class="mh-btn" type="button" aria-label="메뉴 열기" aria-expanded="false" aria-controls="mhNav"><span></span><span></span><span></span></button>\n'
            f'<nav class="mh-nav" id="mhNav" aria-label="주요 메뉴">{links}</nav>\n'
            f'<a class="mh-cta" href="{to("inquiry.html")}">거래 문의하기</a>\n</div></header>')


def home_row(p):
    e = html.escape
    return (f'<a class="hp-row" href="{e(p["url"])}"><img src="{e(p["thumbnail"])}" alt="" width="72" height="72" loading="lazy"/>'
            f'<span><small>{e(p["category"])} · {e(shown_date(p))}</small><b>{e(p["title"])}</b></span></a>')


def groups(shown):
    """제품 정보 바로가기 줄 (첫 화면과 취급품목)"""
    mine = [p for p in shown if p["category"] in PRODUCTS]
    links = "".join(f'<a href="blog/products.html?c={quote(g)}">{g}<small>{n}</small></a>'
                    for g in GROUPS if (n := sum(p.get("group") == g for p in mine)))
    return f'<b>품목별 제품 정보</b>{links}<a class="all" href="blog/products.html">제품 정보 전체 {len(mine)}편 보기 →</a>'


def product_card(p):
    e = html.escape
    return (f'<a class="pi-card" href="{e(p["url"])}"><img src="{e(p["thumbnail"])}" alt="{e(p["alt"])}" loading="lazy"/>'
            f'<b>{e(p["title"])}</b></a>')


def related(url, posts):
    me = next(p for p in posts if p["url"] == url)
    mine = set(me.get("tags", []))
    others = [p for p in posts if p["url"] != url and not p.get("draft") and p.get("published") is not False]
    def near(p):  # 같은 품목 묶음, 겹치는 태그, 같은 분류 순. 공급 글에서 무역대행 글을 고를 때는 분류 대신 무역정보를 우선
        same = p["category"] == ("무역정보" if me.get("supply") and not p.get("supply") else me["category"])
        group = bool(me.get("group")) and p.get("group") == me["group"]
        return len(mine & set(p.get("tags", []))) * 2 + group * 4 + same
    others = [p for p in others if p["category"] not in NOTICES or me["category"] in NOTICES]
    others.sort(key=lambda p: (near(p), p["date"]), reverse=True)
    trade = [p for p in others if not p.get("supply")]
    others = [p for p in others if p.get("supply")][:1] + trade[:2] if me.get("supply") else trade
    items = "".join(f'<li><a href="{html.escape(p["url"][5:])}">{html.escape(p["title"])}</a><small>{p["category"]} · {shown_date(p)}</small></li>'
                    for p in others[:3])
    return f'  <section class="related"><h2>함께 읽으면 좋은 글</h2><ul>{items}</ul></section>'


def cta(meta):
    e = html.escape
    title, text = e(meta.get("cta_title", CTA_TITLE)), e(meta.get("cta_text", CTA_TEXT))
    if not meta.get("supplier"):
        return (f'    <h3>{title}</h3>\n    <p>{text}</p>\n    <a href="../inquiry.html">거래 문의하기</a>\n'
                f'    <p class="agency">메타스코퍼레이션은 공급처와 바이어 발굴부터 조건 협의, 계약, 통관, 물류까지 지원하는 <b>무역대행</b> 회사입니다. '
                f'<a href="../business.html">취급품목</a> · <a href="../fee.html">무역대행 수수료 안내</a></p>')
    site = f' · <a class="plain" href="{SUPPLY_SITE}" target="_blank" rel="noopener">홈페이지</a>' if SUPPLY_SITE else ""
    return (f'    <h3>{title}</h3>\n    <p>{text}</p>\n    <p class="who">제품·견적 문의: <b>{SUPPLY_NAME}</b> {SUPPLY_MAIL}{site}</p>\n'
            f'    <a href="mailto:{SUPPLY_MAIL}">이메일로 견적 문의하기</a>\n'
            f'    <p class="agency">다른 품목의 수입·수출이 필요하신가요? <b>무역대행</b>은 메타스코퍼레이션이 지원합니다. '
            f'<a href="../inquiry.html">무역대행 문의하기</a> · <a href="../fee.html">수수료 안내</a></p>')


def fill(text, content, name):
    new, n = re.subn(r"<!--POSTS-->.*?<!--/POSTS-->", lambda m: f"<!--POSTS-->{content}<!--/POSTS-->", text, flags=re.S)
    if n != 1:
        raise SystemExit(f"{name}에 POSTS 표시가 없습니다")
    return new


# 수입·수출 진행 절차. 첫 화면의 회사소개와 거래 문의 페이지에 같은 내용이 들어간다
PROCESS = {
    "import": ("IMPORT PROCESS", "수입 진행 절차", "해외 공급처 발굴부터 국내 통관·납품까지 전 과정을 관리합니다.", [
        ("수입 상담 접수", "품목, 규격, 수량, 원산지, 희망 일정 등 기본 조건을 확인합니다."),
        ("공급처 발굴 · 조건 검토", "해외 제조사와 공급처를 조사하고 가격, 품질, 거래 조건을 비교합니다."),
        ("견적 · 계약 협의", "제품 가격, 국제 운송, 통관 비용과 거래 조건을 포함한 실행안을 제안합니다."),
        ("생산 · 샘플 · 품질 검수", "생산 일정과 샘플을 확인하고 필요한 경우 출하 전 품질 검수를 진행합니다."),
        ("국제 운송 · 수입 통관", "선적 일정, 국제 운송, 수입 신고와 국내 통관 절차를 일괄 관리합니다."),
        ("국내 납품 · 사후관리", "지정 장소까지 납품하고 클레임, 재주문, 공급 일정 관리를 지원합니다.")]),
    "export": ("EXPORT PROCESS", "수출 진행 절차", "해외시장 진출 방향을 충분히 논의해 정한 뒤, 그 방향에 맞춰 수출을 진행합니다.", [
        ("수출 상담 접수", "제품 정보, 목표 국가, 수출 경험과 수출 목표를 확인합니다."),
        ("진출 방향 논의", "목표 시장을 조사하고, 유통사와 현지 세일즈 에이전트를 통해 시장을 넓힐지, 실사용 고객사를 개발해 진출할지 충분히 논의해 정합니다."),
        ("방향별 바이어 발굴", "정한 방향에 따라 유통사와 현지 세일즈 에이전트를 찾거나, 제품을 실제로 쓰는 고객사에 직접 연락하고 제안합니다."),
        ("거래 제안 · 협상", "가격, 최소주문수량, 결제 조건, 인코텀즈와 계약 조건을 협의합니다."),
        ("수출 통관 · 국제 운송", "수출 서류, 통관, 선적과 현지 도착까지 국제 물류를 관리합니다."),
        ("현지 납품 · 사후관리", "납품 후 클레임과 재주문에 대응하고, 개발한 거래처를 꾸준히 관리해 정기 거래로 이어 갑니다.")]),
}


def process_home():
    return "".join(f'<section class="pr" id="{k}Process" aria-labelledby="{k}ProcessHome"><div class="pr-head"><h3 id="{k}ProcessHome">{t}</h3><p>{d}</p></div><ol>'
                   + "".join(f"<li><span>{i:02d}</span><strong>{a}</strong><p>{b}</p></li>" for i, (a, b) in enumerate(steps, 1))
                   + "</ol></section>" for k, (_, t, d, steps) in PROCESS.items())


def process_inquiry():
    return "".join(f'<section aria-labelledby="{k}ProcessTitle" class="process-panel {k}-process"><div class="process-panel-head"><span class="process-kicker">{en}</span>'
                   f'<h3 id="{k}ProcessTitle">{t}</h3><p>{d}</p></div><ol class="process-steps">'
                   + "".join(f"<li><span>{i:02d}</span><div><strong>{a}</strong><p>{b}</p></div></li>" for i, (a, b) in enumerate(steps, 1))
                   + "</ol></section>" for k, (en, t, d, steps) in PROCESS.items())


def mark(text, key, content, name):
    new, n = re.subn(rf"<!--{key}-->.*?<!--/{key}-->", lambda m: f"<!--{key}-->{content}<!--/{key}-->", text, flags=re.S)
    if n != 1:
        raise SystemExit(f"{name}에 {key} 표시가 없습니다")
    return new


def main():
    dry = "--check" in sys.argv[1:]
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date()
    template = (ROOT / "_blog" / "template.html").read_text(encoding="utf-8")
    index_path, map_path = ROOT / "blog" / "posts.json", ROOT / "sitemap.xml"
    posts = json.loads(index_path.read_text(encoding="utf-8"))
    sitemap = map_path.read_text(encoding="utf-8")
    # 원고와 글 파일을 모두 지운 글은 목록과 사이트맵에서도 뺀다
    gone = [p["url"] for p in posts if not (ROOT / p["url"]).is_file() and not (SRC / (Path(p["url"]).stem + ".md")).is_file()]
    posts = [p for p in posts if p["url"] not in gone]
    for u in gone:
        sitemap = re.sub(r"\s*<url>(?:(?!</url>).)*?" + re.escape(u) + r"(?:(?!</url>).)*</url>", "", sitemap, flags=re.S)
        print(f"삭제된 글을 목록에서 뺌  {u}")
    by_url = {p["url"]: p for p in posts}
    pages, writes, errors, live = {}, {}, [], []

    for path in sorted(SRC.glob("*.md")):
        try:
            meta, body = parse(path)
            if meta.get("draft") == "true":
                print(f"보류  {path.name} (draft)")
                continue
            day = check(path, meta, body, today)
            upd = datetime.datetime.strptime(meta.get("updated", meta["date"]), "%Y.%m.%d").date()
            # 사례 글의 date는 거래 시기다. 홈페이지에 처음 올린 날이 다르면 published에 적고, 검색엔진에는 그 날짜를 알린다
            first = datetime.datetime.strptime(meta.get("published", meta["date"]), "%Y.%m.%d").date()
            if not day <= first <= upd <= today:
                raise ValueError("date, published, updated 순서가 맞지 않거나 미래 날짜입니다")
            url, title = f"blog/{path.stem}.html", meta["title"]
            if url not in by_url and (ROOT / url).exists():
                raise ValueError(f"{url} 파일이 이미 있습니다. 다른 이름을 쓰세요")
            if any(p["title"] == title and p["url"] != url for p in posts):
                raise ValueError("같은 제목의 글이 이미 있습니다")
            for ref in re.findall(r"\]\(([\w-]+\.html)\)", body):
                if not (SRC / (ref[:-5] + ".md")).is_file() and not (ROOT / "blog" / ref).is_file():
                    raise ValueError(f"연결한 글이 없습니다: {ref}")
            tags = [t.strip() for t in meta.get("tags", "").split(",") if t.strip()]
            img, w, h, img_alt = og_image(body, title)
            sec, sec_url, cat_url = section(meta["category"])
            org = {"@type": "Organization", "name": "METAS CORPORATION", "url": SITE,
                   "logo": {"@type": "ImageObject", "url": SITE + "assets/icon-512.png"}}
            ld = json.dumps({"@context": "https://schema.org", "@graph": [
                {"@type": "BlogPosting", "headline": title, "description": meta["excerpt"], "image": [img],
                 "datePublished": first.isoformat(), "dateModified": upd.isoformat(), "inLanguage": "ko",
                 "articleSection": meta["category"], "keywords": tags, "mainEntityOfPage": SITE + url,
                 "author": org, "publisher": org},
                {"@type": "BreadcrumbList", "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "홈", "item": SITE},
                    {"@type": "ListItem", "position": 2, "name": sec, "item": SITE + {"index.html": "blog/", "cases.html": "blog/cases.html", "notice.html": "blog/notice.html", "products.html": "blog/products.html"}[sec_url]},
                    {"@type": "ListItem", "position": 3, "name": title, "item": SITE + url}]}]},
                ensure_ascii=False).replace("<", "\\u003c")
            kind = "image/webp" if img.endswith(".webp") else "image/jpeg"
            og = "\n".join(f'<meta property="og:image{k}" content="{html.escape(str(v))}"/>' for k, v in
                           [("", img), (":secure_url", img), (":type", kind), (":width", w), (":height", h), (":alt", img_alt)])
            pages[url] = {"TITLE": html.escape(title), "EXCERPT": html.escape(meta["excerpt"]), "SLUG": path.stem,
                          "DATE": meta.get("date_text", meta["date"]), "ISO": first.isoformat(), "ISOMOD": upd.isoformat(),
                          "CATEGORY": meta["category"], "SECTION": sec, "SECURL": sec_url, "CATURL": cat_url, "HEADER": header(url, "blog/" + sec_url), "CRUMB": "" if cat_url == sec_url or meta["category"] == sec else f' › <a href="{cat_url}">{meta["category"]}</a>', "BODY": render(body), "OGIMAGE": og, "IMAGE": html.escape(img),
                          "TAGS": '  <ul class="tags" aria-label="관련 키워드">' + "".join(f"<li>#{html.escape(t)}</li>" for t in tags) + "</ul>" if tags else "",
                          "SUPPLY": f'  <p class="supply">{SUPPLIERS[meta["supplier"]]}</p>\n' if meta.get("supplier") else "",
                          "CTA": cta(meta), "JSONLD": ld,
                          "ALTLANG": "\n" + publish_en.alternates(SITE, path.stem) if publish_en.has_en(ROOT, path.stem) else "",
                          "ENLINK": f' · <a href="en/{path.stem}.html" lang="en" hreflang="en">English</a>' if publish_en.has_en(ROOT, path.stem) else ""}
        except (ValueError, KeyError) as e:
            errors.append(f"{path.name}: {e}")
            continue
        entry = {"title": title, "excerpt": meta["excerpt"], "url": url, "thumbnail": meta.get("thumbnail", ""),
                 "date": meta["date"], "category": meta["category"], "alt": meta.get("alt", title), "tags": tags}
        if meta.get("supplier"):
            entry["supply"] = True
        if meta.get("group"):
            entry["group"] = meta["group"]
        if meta.get("date_text"):  # 날짜를 월까지만 아는 글: 화면에는 이 글자를 보여 준다
            entry["dateText"] = meta["date_text"]
        if meta.get("quiet") == "true":  # 시장 노출을 줄여야 하는 글: 취급품목 페이지의 카드에 넣지 않는다
            entry["quiet"] = True
        if meta.get("featured") == "true":
            entry["featured"] = True
        if url in by_url:
            by_url[url].clear()
            by_url[url].update(entry)
        else:
            posts.append(entry)
            by_url[url] = entry
        node = (f"  <url><loc>{SITE}{url}</loc><lastmod>{upd.isoformat()}</lastmod>"
                "<changefreq>monthly</changefreq><priority>0.7</priority></url>\n")
        sitemap = re.sub(rf"  <url><loc>{re.escape(SITE + url)}</loc>.*?</url>\n", "", sitemap)
        sitemap = sitemap.replace("</urlset>", node + "</urlset>")
        live.append((upd, url, f"{url}  ({meta['date']} · {meta['category']}) {title}"))

    if errors:
        print("발행 중단 — 아래 문제를 고친 뒤 다시 실행하세요.\n" + "\n".join("  " + e for e in errors))
        return 1
    if live:
        posts.sort(key=lambda p: (p["date"], p["category"] == "공지", bool(p.get("featured"))), reverse=True)  # 같은 날이면 공지를, 공지 중에서는 featured를 먼저
        for url, v in pages.items():
            v["RELATED"] = related(url, posts)
            writes[ROOT / url] = re.sub(r"\{\{(\w+)\}\}", lambda m: v[m.group(1)], template)
        newest = max(u for u, _, _ in live).isoformat()
        for loc in ("", "blog/", "blog/cases.html", "blog/products.html", "blog/notice.html"):
            sitemap = re.sub(rf"(<loc>{re.escape(SITE + loc)}</loc><lastmod>)[^<]*", rf"\g<1>{newest}", sitemap)
        shown = [p for p in posts if not p.get("draft") and p.get("published") is not False]
        for name, text in (("blog/index.html", "\n" + "\n".join(row(p) for p in shown if p["category"] not in CASES + PRODUCTS + NOTICES) + "\n"),
                           ("blog/products.html", "\n" + "\n".join(row(p) for p in shown if p["category"] in PRODUCTS) + "\n"),
                           ("blog/notice.html", "\n" + "\n".join(row(p) for p in shown if p["category"] in NOTICES) + "\n"),
                           ("business.html", "".join(product_card(p) for p in [p for p in shown if p["category"] in PRODUCTS and not p.get("quiet")][:4])),
                           ("blog/cases.html", "\n" + "\n".join(row(p) for p in shown if p["category"] in CASES) + "\n")):
            writes[ROOT / name] = fill((ROOT / name).read_text(encoding="utf-8"), text, name)
        # 첫 화면 위쪽의 공지사항 두 줄(가장 최근 공지)
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        lines = "".join(f'<li><a href="{html.escape(p["url"])}">{html.escape(p["title"])}</a><time>{shown_date(p)}</time></li>' for p in [p for p in shown if p["category"] in NOTICES][:2])
        home, n = re.subn(r"<!--NOTICE-->.*?<!--/NOTICE-->", lambda m: f"<!--NOTICE-->{lines}<!--/NOTICE-->", home, flags=re.S)
        if n != 1:
            raise SystemExit("index.html에 NOTICE 표시가 없습니다")
        # 첫 화면 글 목록 세 칸(공급 글은 빼고 최근 3편씩)과 제품 정보 바로가기
        for key, cats in (("INFO", ("무역정보",)), ("CASES", CASES), ("PRODUCTS", PRODUCTS)):
            picks = "".join(home_row(p) for p in [p for p in shown if p["category"] in cats and not p.get("supply")][:3])
            home = mark(home, key, picks, "index.html")
        home = mark(home, "PROCESS", process_home(), "index.html")
        writes[ROOT / "index.html"] = mark(home, "GROUPS", groups(shown), "index.html")
        writes[ROOT / "inquiry.html"] = mark((ROOT / "inquiry.html").read_text(encoding="utf-8"), "PROCESS", process_inquiry(), "inquiry.html")
        writes[ROOT / "business.html"] = mark(writes[ROOT / "business.html"], "GROUPS", groups(shown), "business.html")
        for name in STATIC:
            text = writes.get(ROOT / name) or (ROOT / name).read_text(encoding="utf-8")
            text, n = re.subn(r"<header[ >].*?</header>", lambda m: header(name, name), text, count=1, flags=re.S)
            if n != 1:
                raise SystemExit(f"{name}에 header가 없습니다")
            writes[ROOT / name] = text
        items = "".join(
            f"<item><title>{html.escape(p['title'])}</title><link>{SITE}{p['url']}</link><guid>{SITE}{p['url']}</guid>"
            f"<category>{p['category']}</category><description>{html.escape(p['excerpt'])}</description>"
            f"<pubDate>{format_datetime(datetime.datetime.strptime(p['date'], '%Y.%m.%d').replace(hour=9, tzinfo=KST))}</pubDate></item>\n"
            for p in shown[:50])
        writes[ROOT / "rss.xml"] = ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>메타스코퍼레이션 무역정보·수출입 사례</title>'
                                    f"<link>{SITE}blog/</link><description>수출입 사례, 제품 정보, 무역 실무 정보</description><language>ko</language>\n{items}</channel></rss>\n")
        en_files, en_urls = publish_en.build(sys.modules[__name__])
        for p in en_files:
            p.parent.mkdir(exist_ok=True)
        writes.update(en_files)
        for loc, mod in en_urls:
            sitemap = re.sub(rf"  <url><loc>{re.escape(SITE + loc)}</loc>.*?</url>\n", "", sitemap)
            sitemap = sitemap.replace("</urlset>", f"  <url><loc>{SITE}{loc}</loc><lastmod>{mod}</lastmod><changefreq>monthly</changefreq><priority>0.7</priority></url>\n</urlset>")
        writes[index_path] = json.dumps(posts, ensure_ascii=False, indent=2) + "\n"
        writes[map_path] = sitemap
    if not dry:
        for p, text in writes.items():
            if p.suffix == ".html":
                # 내용이 바뀌면 값도 바뀐다. header.js가 비교해 브라우저에 저장된 예전 화면을 새로 불러온다
                text = text.replace('<header class="mh">', f'<header class="mh" data-build="{hashlib.sha1(text.encode()).hexdigest()[:10]}">', 1)
            p.write_text(text, encoding="utf-8")
    print(("검사 통과" if dry else "반영 완료") + f" — {len(live)}편")
    print("\n".join("  " + x for _, _, x in live))
    return 0


if __name__ == "__main__":
    sys.exit(main())
