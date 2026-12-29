#!/usr/bin/env python3
"""ブラウザで保存した researchmap の HTML を読み、docs/ の公開ページを更新する（通信はしない）。

使い方:
    python3 update_from_html.py --open          保存するページをブラウザで開く（保存は Ctrl+S で手動）
    python3 update_from_html.py                 保存した HTML を読んで docs/ を更新する
    python3 update_from_html.py --push          更新して、commit と push まで行う
    python3 update_from_html.py ファイル ...     読むファイルを指定する

指定がなければ、Windows の「ダウンロード」とこのフォルダの *researchmap*.html を古い順に読む。
追加と変更だけを反映し、削除はしない。
"""

import html
import re
import shutil
import subprocess
import sys
import webbrowser
from datetime import date as Date
from pathlib import Path

import build

# researchmap の見出し → 区分
HEADINGS = [
    ("論文", "published_papers"), ("MISC", "misc"), ("講演・口頭発表", "presentations"),
    ("受賞", "awards"), ("共同研究", "research_projects"), ("経歴", "research_experience"),
    ("学歴", "education"), ("担当経験", "teaching_experience"), ("所属学協会", "association_memberships"),
    ("社会貢献", "social_contribution"), ("学術貢献", "academic_contribution"), ("その他", "others"),
]
UPDATABLE = ("published_papers", "misc", "presentations", "others")  # それ以外は件数の確認のみ
LABELS = ("査読有り", "招待有り", "筆頭著者", "最終著者", "責任著者", "国際共著", "無償アクセス可")
DATE = re.compile(r"(\d{4})年(?:(\d{1,2})月)?(?:(\d{1,2})日)?")
PROFILE = f"https://researchmap.jp/{build.PERMALINK}"
PAGES = ["", "/published_papers?limit=100", "/misc?limit=100", "/presentations?limit=100", "/others?limit=100"]
ENTRY = re.compile(r'<li><div class="when">.*?</li>', re.S)
LISTING = re.compile(r'<ul class="list">.*?</ul>(?:<details class="more">.*?</ul></details>)?', re.S)


def text(fragment):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def key(title):
    """題名の照合用。空白と状態表記の違いは無視する。"""
    return re.sub(r"\s", "", build.split_status(title.strip())[0]).lower()


def iso(match):
    return "-".join([match[1]] + [f"{int(x):02}" for x in match.groups()[1:] if x])


def parse_item(li):
    """一覧の1件 → build.py の描画関数が受け取れる形。"""
    title = re.search(r'class="rm-cv-list-title"[^>]*>(.*?)</a>', li, re.S) or \
        re.search(r'class="rm-cv-list-title"[^>]*>(.*?)</', li, re.S)
    if not title:
        return None
    url = re.search(r'<a href="([^"]+)"[^>]*class="rm-cv-list-title"', li)
    author = re.search(r'class="rm-cv-list-author"[^>]*>(.*?)</div>', li, re.S)
    rest = li[author.end() if author else title.end():]
    line = " ".join(text(d) for d in re.findall(r"<div[^>]*>(.*?)</div>", rest, re.S)).strip()
    labels = [name for name in LABELS if name in line]
    for name in labels:
        line = line.replace(name, "")
    found = DATE.search(line)
    venue = line[:found.start()].strip() if found else line.strip()
    people = [{"name": n.strip()} for n in text(author[1]).split(",")] if author else []
    when = iso(found) if found else ""
    name = text(title[1])
    return {
        "paper_title": {"ja": name}, "presentation_title": {"ja": name}, "other_title": {"ja": name},
        "authors": {"ja": people}, "presenters": {"ja": people},
        "publication_name": {"ja": venue}, "event": {"ja": venue},
        "publication_date": when, "from_date": when,
        "referee": "査読有り" in labels, "invited": "招待有り" in labels,
        "see_also": [{"label": "url", "@id": html.unescape(url[1])}] if url else [],
    }


def parse(path):
    """保存したHTML → {区分: (researchmap上の件数, [項目])} と更新日。"""
    source = open(path, encoding="utf-8").read()
    found = {}
    for block in re.split(r'(?=class="pull-left rm-cv-panel-title")', source)[1:]:
        heading = text(re.match(r'[^>]*>(.*?)</h\d>', block, re.S)[1])
        kind = next((k for word, k in HEADINGS if word in heading), None)
        if not kind:
            continue
        count = re.search(r'rm-cv-header-badge"[^>]*>\s*(\d+)', block)
        rows = re.findall(r'<li class="list-group-item[^"]*">(.*?)</li>', block, re.S)
        items = [i for i in map(parse_item, rows) if i]
        found[kind] = (int(count[1]) if count else len(items), items)
    modified = re.search(r"更新日:\s*(\d{1,2})/(\d{1,2})", source)
    return found, modified and (int(modified[1]), int(modified[2]))


def region(page, kind, lang):
    """公開ページの中で、その区分の一覧がある範囲。"""
    T = build.TEXT[lang]
    anchor, _, kinds, limit = next(row for row in build.LAYOUT if kind in row[2])
    start = page.index(f'<section id="{anchor}">')
    end = page.index("</section>", start)
    if len(kinds) > 1:
        start = page.index(f"<h3>{T[kind]}</h3>", start)
    match = LISTING.search(page, start, end)
    return match.start(), match.end(), build.FOLD.get(kind, limit)


def entries(page, kind, lang):
    start, end, _ = region(page, kind, lang)
    return ENTRY.findall(page[start:end])


def replace_entries(page, kind, lang, rows):
    start, end, limit = region(page, kind, lang)
    if not limit or len(rows) <= limit:
        body = f'<ul class="list">{"".join(rows)}</ul>'
    else:
        more = build.TEXT[lang]["more"].format(n=len(rows) - limit)
        body = (f'<ul class="list">{"".join(rows[:limit])}</ul><details class="more"><summary>{more}</summary>'
                f'<ul class="list">{"".join(rows[limit:])}</ul></details>')
    return page[:start] + body + page[end:]


def cell(row, name):
    match = re.search(rf'class="{name}">(.*?)</div>', row, re.S)
    return match[1] if match else ""


def title_of(row):
    return text(re.sub(r'<span class="badge">.*?</span>', "", cell(row, "title")))


def started(row):
    """一覧の日付欄。期間表記は開始側だけを返す。"""
    return text(cell(row, "when")).split(" – ")[0]


def apply(pages, kind, items):
    """追加と状態の変更を、日本語版と英語版の同じ位置に反映する。

    題名と日付が同じものは掲載済みとみなす。上書きするのは「投稿中・採録決定」の論文だけで、
    同じ題名で日付が違うものは別の項目として追加する（既存の項目は消さない）。
    """
    render = build.RENDERERS[kind][0]
    pending = {build.TEXT["ja"]["submitted"], build.TEXT["ja"]["accepted"]}
    rows = {lang: entries(page, kind, lang) for lang, page in pages.items()}
    titles = [key(title_of(r)) for r in rows["ja"]]
    claimed, rest, log = set(), [], []

    def candidate(item, condition):
        name = key(item["paper_title"]["ja"])
        return next((i for i, r in enumerate(rows["ja"])
                     if i not in claimed and titles[i] == name and condition(r)), None)

    for item in items:
        when = started(render(item, "ja"))
        index = candidate(item, lambda r: started(r) == when)
        if index is None:
            rest.append(item)
        else:
            claimed.add(index)

    additions = []
    for item in rest:
        name = item["paper_title"]["ja"]
        new = {lang: render(item, lang) for lang in pages}
        if started(new["ja"]) in pending and candidate(item, lambda r: started(r) not in pending) is not None:
            continue  # 掲載済みより前の状態（古い保存ファイル）は無視する
        index = candidate(item, lambda r: started(r) in pending)
        if index is None:
            additions.append((name, new))
            continue
        claimed.add(index)
        log.append(f"変更 [{kind}] {started(rows['ja'][index])} → {started(new['ja'])} {name}")
        for lang in pages:
            old = rows[lang][index]
            keep = "<details" in old or "doi.org" in old  # 一覧に載らない概要・DOIは残す
            rows[lang][index] = (re.sub(r'(class="when">).*?(</div>)',
                                        lambda m: m[1] + cell(new[lang], "when") + m[2], old, count=1)
                                 if keep else new[lang])

    for name, new in additions:
        when = started(new["ja"])
        index = next((i for i, r in enumerate(rows["ja"])
                      if re.match(r"\d", started(r)) and started(r) < when), len(rows["ja"]))
        for lang in pages:
            rows[lang].insert(index, new[lang])
        note = "（同じ題名の項目があります。日付の訂正なら古い方を消してください）" if key(name) in titles else ""
        log.append(f"追加 [{kind}] {when} {name}{note}")

    for lang in pages:
        pages[lang] = replace_entries(pages[lang], kind, lang, rows[lang])
    return log


def summary_data(page):
    """日本語版の一覧から、冒頭の数値とグラフの元になる値を読み戻す。"""
    T = build.TEXT["ja"]
    papers = []
    for row in entries(page, "published_papers", "ja"):
        when, badges = text(cell(row, "when")), re.findall(r'class="badge">(.*?)<', row)
        status = {T["submitted"]: " (投稿中)", T["accepted"]: " (accepted)"}.get(when, "")
        first = re.match(r"\s*<strong>(.*?)</strong>", cell(row, "meta"))
        papers.append({"paper_title": {"ja": title_of(row) + status}, "referee": T["refereed"] in badges,
                       "publication_date": "" if status else when.replace(".", "-"),
                       "authors": {"ja": [{"name": first[1] if first else ""}]}})
    talks = [{"publication_date": text(cell(r, "when")).replace(".", "-"),
              "invited": T["invited"] in r} for r in entries(page, "presentations", "ja")]
    start = page.index('<section id="awards">')
    awards = page[start:page.index("</section>", start)].count("<li>")
    return {"published_papers": papers, "presentations": talks, "awards": [{}] * awards}


def refresh_highlights(pages):
    data = summary_data(pages["ja"])
    for lang, page in pages.items():
        start = page.index('<section id="highlights">')
        end = page.index("</section>", start)
        heading = build.TEXT[lang]["highlights"]
        block = (f'<section id="highlights"><h2>{heading}</h2><ul class="stats">{build.stats(data, lang)}</ul>'
                 f'{build.chart(data, lang, Date.today())}')
        pages[lang] = page[:start] + block + page[end:]


def own_page(path):
    """自分の researchmap ページを保存したものか（ブラウザが先頭付近に保存元URLを書く）。"""
    with open(path, encoding="utf-8", errors="replace") as f:
        head = f.read(2000)
    return bool(re.search(rf"saved from url=\(\d+\){re.escape(PROFILE)}(?![\w-])", head))


def saved_pages():
    found = list(build.ROOT.glob("*researchmap*.html"))
    found += Path("/mnt/c/Users").glob("*/Downloads/*researchmap*.html")
    found += (Path.home() / "Downloads").glob("*researchmap*.html")
    return [str(p) for p in sorted(found, key=lambda p: p.stat().st_mtime) if own_page(p)]


def open_pages():
    """保存してほしいページをブラウザで開く（内容の取得はしない）。"""
    for page in PAGES:
        url = PROFILE + page
        if shutil.which("powershell.exe"):  # WSL では Windows のブラウザを使う
            subprocess.run(["powershell.exe", "-NoProfile", "-Command", f"Start-Process '{url}'"])
        else:
            webbrowser.open(url)
        print("開きました:", url)
    print("各タブで Ctrl+S →「Webページ、HTMLのみ」で「ダウンロード」に保存してから、"
          "python3 update_from_html.py --push を実行してください")


def git(*args):
    return subprocess.run(["git", "-C", str(build.ROOT), *args], check=True)


def publish():
    changed = subprocess.run(["git", "-C", str(build.ROOT), "diff", "--quiet", "HEAD", "--", "docs"]).returncode
    if not changed:
        print("公開ページに変更がないので、pushしません")
        return
    git("commit", "-q", "-m", f"researchmap の保存ページから更新 ({Date.today().isoformat()})", "--", "docs")
    git("push")
    print("pushしました。数分で公開ページに反映されます")


def main():
    options = {a for a in sys.argv[1:] if a.startswith("--")}
    if options - {"--open", "--push"}:
        sys.exit(__doc__)
    if "--open" in options:
        return open_pages()
    if "--push" in options:
        git("pull", "--ff-only", "-q")  # GitHub の画面で追加した分を先に取り込む
    paths = [a for a in sys.argv[1:] if not a.startswith("--")] or saved_pages()
    if not paths:
        sys.exit("保存したHTMLがありません（--open でページを開けます）")
    files = {lang: build.OUT / build.TEXT[lang]["file"] for lang in build.TEXT}
    pages = {lang: f.read_text(encoding="utf-8") for lang, f in files.items()}
    log, totals, dates = [], {}, []
    for path in paths:
        found, modified = parse(path)
        broken = [k for k, (total, items) in found.items() if k in UPDATABLE and total and not items]
        if not found or broken:
            sys.exit(f"{path}: 一覧を読み取れませんでした {broken}。researchmap の画面構成が変わった可能性があります"
                     "（何も書き換えていません）")
        if modified:
            dates.append(modified)
        for kind, (total, items) in found.items():
            totals[kind] = total
            if kind in UPDATABLE:
                log += apply(pages, kind, items)
    refresh_highlights(pages)

    if dates:
        month, day = max(dates)
        today = Date.today()
        stamp = Date(today.year if (month, day) <= (today.month, today.day) else today.year - 1, month, day)
        for lang, page in pages.items():
            label = build.TEXT[lang]["updated"]
            pages[lang] = re.sub(rf"({label}: )(\d{{4}}-\d\d-\d\d)",
                                 lambda m: m[1] + max(m[2], stamp.isoformat()), page)
    for lang, f in files.items():
        f.write_text(pages[lang], encoding="utf-8")

    print("\n".join(log) or "追加・変更はありません")
    for kind, total in totals.items():
        if kind == "awards":
            count = summary_data(pages["ja"])["awards"].__len__()
        else:
            count = len(entries(pages["ja"], kind, "ja"))
        if count != total:
            print(f"件数が合いません [{kind}] 公開ページ {count} 件 / researchmap {total} 件"
                  f"（その区分のページを保存してください）")
    if "--push" in options:
        publish()


if __name__ == "__main__":
    main()
