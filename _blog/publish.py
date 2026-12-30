#!/usr/bin/env python3
"""원고(_blog/posts/*.md)를 블로그 글로 발행합니다. 추가 설치 없이 python3만 있으면 됩니다.

  python3 _blog/publish.py          전체 원고를 검사하고 반영
  python3 _blog/publish.py --check  검사만 (파일을 바꾸지 않음)

하는 일: blog/<파일이름>.html 생성, blog/posts.json 목록 갱신, sitemap.xml 갱신.
원고가 없는 기존 글은 건드리지 않습니다.
"""
import datetime, html, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "_blog" / "posts"
SITE = "https://www.metas-corp.co.kr/"
CATEGORIES = ["공지", "수출 사례", "수입 사례", "제품 정보", "무역 정보"]
REQUIRED = ["title", "excerpt", "date", "category"]
# 사진: ![설명](blog/images/폴더/파일.webp "사진 아래 글") — 연속된 줄은 나란히 배치
IMG = re.compile(r'!\[([^\]]+)\]\((blog/images/[\w./-]+)(?: "([^"]*)")?\)')
CTA_TITLE = "수입·수출 업무, 필요한 부분만 맡기실 수 있습니다"
CTA_TEXT = "품목과 예상 수량, 거래 국가를 알려주시면 담당자가 검토하여 연락드리겠습니다."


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
                figs.append(f'<figure><img src="{html.escape(src[5:])}" alt="{html.escape(alt)}" loading="lazy" decoding="async"/>{cap}</figure>')
            out.append(f'  <div class="photos n{min(len(figs), 3)}">' + "".join(figs) + "</div>")
        elif re.match(r"#|<|```|!\[", head):
            raise ValueError(f"지원하지 않는 서식입니다: {head}")
        else:
            cls = ' class="lead"' if first else ""
            out.append(f"  <p{cls}>" + inline(" ".join(lines)) + "</p>")
        first = False
    return "\n".join(out)


def check(path, meta, body, today):
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", path.stem) or path.stem == "index":
        raise ValueError("파일 이름은 영문 소문자·숫자·하이픈만 사용합니다")
    for k in REQUIRED:
        if not meta.get(k):
            raise ValueError(f"머리말에 {k} 항목이 없습니다")
    if meta["category"] not in CATEGORIES:
        raise ValueError(f"category는 {' / '.join(CATEGORIES)} 중 하나여야 합니다")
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
    return d


def main():
    dry = "--check" in sys.argv[1:]
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date()
    template = (ROOT / "_blog" / "template.html").read_text(encoding="utf-8")
    index_path, map_path = ROOT / "blog" / "posts.json", ROOT / "sitemap.xml"
    posts = json.loads(index_path.read_text(encoding="utf-8"))
    sitemap = map_path.read_text(encoding="utf-8")
    by_url = {p["url"]: p for p in posts}
    writes, errors, live = {}, [], []

    for path in sorted(SRC.glob("*.md")):
        try:
            meta, body = parse(path)
            if meta.get("draft") == "true":
                print(f"보류  {path.name} (draft)")
                continue
            day = check(path, meta, body, today)
            url = f"blog/{path.stem}.html"
            if url not in by_url and (ROOT / url).exists():
                raise ValueError(f"{url} 파일이 이미 있습니다. 다른 이름을 쓰세요")
            title = meta["title"]
            if any(p["title"] == title and p["url"] != url for p in posts):
                raise ValueError("같은 제목의 글이 이미 있습니다")
            ld = json.dumps({"@context": "https://schema.org", "@type": "BlogPosting", "headline": title,
                             "description": meta["excerpt"], "datePublished": day.isoformat(), "inLanguage": "ko",
                             "mainEntityOfPage": SITE + url,
                             "author": {"@type": "Organization", "name": "METAS CORPORATION", "url": SITE},
                             "publisher": {"@type": "Organization", "name": "METAS CORPORATION"}},
                            ensure_ascii=False).replace("<", "\\u003c")
            values = {"TITLE": html.escape(title), "EXCERPT": html.escape(meta["excerpt"]), "SLUG": path.stem,
                      "DATE": meta["date"], "CATEGORY": meta["category"], "BODY": render(body),
                      "CTA_TITLE": html.escape(meta.get("cta_title", CTA_TITLE)),
                      "CTA_TEXT": html.escape(meta.get("cta_text", CTA_TEXT)), "JSONLD": ld}
            writes[ROOT / url] = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], template)
        except (ValueError, KeyError) as e:
            errors.append(f"{path.name}: {e}")
            continue
        entry = {"title": title, "excerpt": meta["excerpt"], "url": url, "thumbnail": meta.get("thumbnail", ""),
                 "date": meta["date"], "category": meta["category"], "alt": meta.get("alt", title)}
        if meta.get("featured") == "true":
            entry["featured"] = True
        if url in by_url:
            by_url[url].clear()
            by_url[url].update(entry)
        else:
            posts.append(entry)
            by_url[url] = entry
        node = (f"  <url><loc>{SITE}{url}</loc><lastmod>{day.isoformat()}</lastmod>"
                "<changefreq>monthly</changefreq><priority>0.7</priority></url>\n")
        sitemap = re.sub(rf"  <url><loc>{re.escape(SITE + url)}</loc>.*?</url>\n", "", sitemap)
        sitemap = sitemap.replace("</urlset>", node + "</urlset>")
        live.append(f"{url}  ({meta['date']} · {meta['category']}) {title}")

    if errors:
        print("발행 중단 — 아래 문제를 고친 뒤 다시 실행하세요.\n" + "\n".join("  " + e for e in errors))
        return 1
    if live:
        newest = max(p["date"] for p in posts).replace(".", "-")
        sitemap = re.sub(rf"(<loc>{re.escape(SITE)}blog/</loc><lastmod>)[^<]*", rf"\g<1>{newest}", sitemap)
        posts.sort(key=lambda p: p["date"], reverse=True)
        writes[index_path] = json.dumps(posts, ensure_ascii=False, indent=2) + "\n"
        writes[map_path] = sitemap
    if not dry:
        for p, text in writes.items():
            p.write_text(text, encoding="utf-8")
    print(("검사 통과" if dry else "반영 완료") + f" — {len(live)}편")
    print("\n".join("  " + x for x in live))
    return 0


if __name__ == "__main__":
    sys.exit(main())
