#!/usr/bin/env python3
"""researchmap の公開データから個人サイトを _site/ に生成する（標準ライブラリのみ）。"""

import html
import json
import shutil
import sys
import urllib.request
from pathlib import Path

PERMALINK = "Mabuchi-Shinya"
API = f"https://api.researchmap.jp/{PERMALINK}"
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"

# researchmap にない追加リンクはここに足す
EXTRA_LINKS = [("GitHub", "https://github.com/shinya3333")]

TEXT = {
    "ja": {
        "file": "index.html", "other": ("en.html", "English", "en"),
        "about": "研究分野", "interests": "研究キーワード", "areas": "研究分野",
        "published_papers": "論文", "misc": "MISC（予稿・報告など）",
        "presentations": "講演・口頭発表等", "awards": "受賞",
        "research_projects": "共同研究・競争的資金", "career": "経歴・学歴",
        "research_experience": "経歴", "education": "学歴",
        "activities": "活動", "teaching_experience": "担当経験",
        "association_memberships": "所属学協会", "social_contribution": "社会貢献活動",
        "academic_contribution": "学術貢献活動", "others": "資格・その他",
        "present": "現在", "refereed": "査読有", "submitted": "投稿中",
        "accepted": "採録決定", "invited": "招待講演", "poster": "ポスター",
        "international": "国際", "abstract": "概要", "more": "以前の{n}件を表示",
        "updated": "最終更新", "source": "データ出典", "sep": ", ",
    },
    "en": {
        "file": "en.html", "other": ("index.html", "日本語", "ja"),
        "about": "Research", "interests": "Research Interests", "areas": "Research Areas",
        "published_papers": "Publications", "misc": "Proceedings & Reports",
        "presentations": "Presentations", "awards": "Awards",
        "research_projects": "Grants & Projects", "career": "Career & Education",
        "research_experience": "Research Experience", "education": "Education",
        "activities": "Activities", "teaching_experience": "Teaching",
        "association_memberships": "Memberships", "social_contribution": "Outreach",
        "academic_contribution": "Academic Service", "others": "Qualifications",
        "present": "Present", "refereed": "Refereed", "submitted": "Under review",
        "accepted": "Accepted", "invited": "Invited", "poster": "Poster",
        "international": "International", "abstract": "Abstract", "more": "Show {n} earlier items",
        "updated": "Last updated", "source": "Data source", "sep": ", ",
    },
}

# 題名の末尾に書かれた状態表記 → バッジ
STATUS_SUFFIXES = {"(投稿中)": "submitted", "（投稿中）": "submitted", "(accepted)": "accepted"}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "homepage-builder"})
    with urllib.request.urlopen(req, timeout=60) as res:
        return res.read()


def load():
    """プロフィールと、各区分の全件（APIの1回の件数上限を超える分も）を取得する。"""
    profile = json.loads(fetch(API))
    sections = {}
    for group in profile.get("@graph", []):
        kind, total = group["@type"], group["total_items"]
        items = group["items"]
        if len(items) < total:
            items = []
            while len(items) < total:
                page = json.loads(fetch(f"{API}/{kind}?limit=100&start={len(items) + 1}"))["items"]
                if not page:
                    sys.exit(f"{kind}: {len(items)}/{total} 件しか取得できませんでした")
                items += page
        sections[kind] = items
    if not sections:
        sys.exit("researchmap からデータを取得できませんでした")
    return profile, sections


def esc(value):
    return html.escape(str(value), quote=True)


def t(value, lang):
    """{"ja": .., "en": ..} から表示言語を選ぶ（なければもう一方）。"""
    if not isinstance(value, dict):
        return value or ""
    return value.get(lang) or value.get("ja" if lang == "en" else "en") or ""


def link(url, label):
    if not str(url).startswith(("https://", "http://")):
        return esc(label)
    return f'<a href="{esc(url)}" rel="noopener">{label if label.startswith("<") else esc(label)}</a>'


def date(value, lang):
    if not value or value == "9999":
        return TEXT[lang]["present"] if value == "9999" else ""
    return value.replace("-", ".")


def period(item, lang, start="from_date", end="to_date"):
    a, b = date(item.get(start), lang), date(item.get(end), lang)
    return f"{a} – {b}" if b and a != b else a


def names(value, lang):
    people = t(value, lang) or []
    out = []
    for p in people:
        name = p.get("name", "")
        me = name.replace(" ", "").replace("　", "").lower() in ("馬渕慎也", "shinyamabuchi", "mabuchishinya")
        out.append(f"<strong>{esc(name)}</strong>" if me else esc(name))
    return TEXT[lang]["sep"].join(out)


def split_status(title):
    for suffix, key in STATUS_SUFFIXES.items():
        if title.endswith(suffix):
            return title[: -len(suffix)].rstrip(), key
    return title, None


def item_url(item):
    links = item.get("see_also") or []
    for wanted in ("doi", "url"):
        for entry in links:
            if entry.get("label") == wanted:
                return entry.get("@id", "")
    return ""


def entry(when, title, lines=(), badges=(), extra=""):
    tags = "".join(f' <span class="badge">{esc(b)}</span>' for b in badges)
    body = "".join(f"<div class=\"meta\">{line}</div>" for line in lines if line)
    return (f'<li><div class="when">{esc(when)}</div><div class="what">'
            f'<div class="title">{title}{tags}</div>{body}{extra}</div></li>')


def paper(item, lang):
    T = TEXT[lang]
    title, status = split_status(t(item.get("paper_title"), lang))
    badges = [T["refereed"]] if item.get("referee") else []
    venue = esc(t(item.get("publication_name"), lang))
    vol = item.get("volume")
    if vol:
        venue += f" {esc(vol)}" + (f"({esc(item['number'])})" if item.get("number") else "")
    first, last = item.get("starting_page"), item.get("ending_page")
    if first and first != "n/a":
        venue += f", {esc(first)}" + (f"–{esc(last)}" if last else "")
    doi = (item.get("identifiers") or {}).get("doi")
    if doi:
        venue += f' · {link("https://doi.org/" + doi[0], "DOI")}'
    desc = t(item.get("description"), lang)
    extra = f'<details class="abstract"><summary>{T["abstract"]}</summary><p>{esc(desc)}</p></details>' if desc else ""
    url = item_url(item)
    return entry(T[status] if status else date(item.get("publication_date"), lang),
                 link(url, title), [names(item.get("authors"), lang), f"<em>{venue}</em>"], badges, extra)


def presentation(item, lang):
    T = TEXT[lang]
    badges = []
    if item.get("invited"):
        badges.append(T["invited"])
    if item.get("presentation_type") == "poster_presentation":
        badges.append(T["poster"])
    if item.get("is_international_presentation"):
        badges.append(T["international"])
    venue = [esc(t(item.get("event"), lang)), esc(t(item.get("location"), lang))]
    return entry(date(item.get("publication_date"), lang),
                 link(item_url(item), t(item.get("presentation_title"), lang)),
                 [names(item.get("presenters"), lang), " · ".join(v for v in venue if v)], badges)


def award(item, lang):
    detail = t(item.get("award_title"), lang)
    return entry(date(item.get("award_date"), lang),
                 link(item_url(item), t(item.get("award_name"), lang)),
                 [esc(detail), esc(t(item.get("association"), lang))])


def project(item, lang):
    org = [t(item.get("offer_organization"), lang), t(item.get("system_name"), lang)]
    return entry(period(item, lang), esc(t(item.get("research_project_title"), lang)),
                 [" · ".join(esc(o) for o in org if o)])


def experience(item, lang):
    note = t(item.get("note"), lang)
    title = t(item.get("affiliation"), lang)
    if note.startswith("http"):
        return entry(period(item, lang), link(note, title))
    lines = [" ".join(esc(t(item.get(k), lang)) for k in ("department", "course") if item.get(k)), esc(note)]
    return entry(period(item, lang), esc(title), lines)


def simple(title_key, sub_key=None):
    def render(item, lang):
        when = (period(item, lang, "from_event_date", "to_event_date")
                if "from_event_date" in item else period(item, lang))
        sub = esc(t(item.get(sub_key), lang)) if sub_key else ""
        return entry(when, link(item_url(item), t(item.get(title_key), lang)), [sub])
    return render


def qualification(item, lang):
    # 取得日だけを出す（researchmap 上の「現在」は資格には付けない）
    return entry(date(item.get("from_date"), lang), link(item_url(item), t(item.get("other_title"), lang)))


RENDERERS = {
    "published_papers": (paper, "publication_date"),
    "presentations": (presentation, "publication_date"),
    "misc": (paper, "publication_date"),
    "awards": (award, "award_date"),
    "research_projects": (project, "from_date"),
    "research_experience": (experience, "from_date"),
    "education": (experience, "from_date"),
    "teaching_experience": (simple("subject_name", "institution_name"), "from_date"),
    "association_memberships": (simple("academic_society_name"), "from_date"),
    "social_contribution": (simple("social_contribution_title", "promoter"), "from_event_date"),
    "academic_contribution": (simple("academic_contribution_title", "promoter"), "from_event_date"),
    "others": (qualification, "from_date"),
}

# ページ内の並び順。(アンカー, 見出し, [区分...], 最初に見せる件数)
LAYOUT = [
    ("publications", "published_papers", ["published_papers"], None),
    ("presentations", "presentations", ["presentations"], 8),
    ("misc", "misc", ["misc"], 5),
    ("awards", "awards", ["awards"], None),
    ("projects", "research_projects", ["research_projects"], None),
    ("career", "career", ["research_experience", "education"], None),
    ("activities", "activities", ["teaching_experience", "social_contribution", "academic_contribution",
                                  "association_memberships", "others"], None),
]


def listing(kind, items, lang, limit):
    render, key = RENDERERS[kind]
    ordered = sorted(items, key=lambda i: i.get(key) or "", reverse=True)
    rows = [render(i, lang) for i in ordered]
    if not limit or len(rows) <= limit:
        return f'<ul class="list">{"".join(rows)}</ul>'
    more = TEXT[lang]["more"].format(n=len(rows) - limit)
    return (f'<ul class="list">{"".join(rows[:limit])}</ul><details class="more"><summary>{more}</summary>'
            f'<ul class="list">{"".join(rows[limit:])}</ul></details>')


def page(profile, sections, lang, avatar):
    T = TEXT[lang]
    name = lambda l: (f'{profile["family_name"][l]} {profile["given_name"][l]}' if l == "ja"
                      else f'{profile["given_name"][l]} {profile["family_name"][l]}')
    main_name, sub_name = name(lang), name("en" if lang == "ja" else "ja")
    affiliation = "<br>".join(
        esc(" ".join(x for x in (t(a.get("affiliation"), lang), t(a.get("section"), lang)) if x))
        for a in profile.get("affiliations", []))

    links = [("researchmap", f"https://researchmap.jp/{PERMALINK}?lang={lang}")]
    labels = {"orcid": "ORCID", "j_global": "J-GLOBAL"}
    links += [(labels.get(s["label"], s["label"]), s["@id"]) for s in profile.get("see_also", [])]
    links += [(t(w.get("work_title"), lang), item_url(w)) for w in sections.get("works", [])]
    links += EXTRA_LINKS
    link_html = "".join(f"<li>{link(url, label)}</li>" for label, url in links if url)

    blocks, nav = [], []
    interests = sections.get("research_interests", [])
    areas = sections.get("research_areas", [])
    if interests or areas:
        chips = "".join(f'<li>{esc(t(i.get("keyword"), lang))}</li>' for i in interests)
        area = "".join(f'<li>{esc(t(a.get("discipline"), lang))} / {esc(t(a.get("research_field"), lang))}</li>'
                       for a in areas)
        nav.append(("research", T["about"]))
        blocks.append(f'<section id="research"><h2>{T["about"]}</h2><h3>{T["interests"]}</h3>'
                      f'<ul class="chips">{chips}</ul><h3>{T["areas"]}</h3><ul class="plain">{area}</ul></section>')

    for anchor, heading, kinds, limit in LAYOUT:
        present = [k for k in kinds if sections.get(k)]
        if not present:
            continue
        body = "".join((f"<h3>{T[k]}</h3>" if len(kinds) > 1 else "") + listing(k, sections[k], lang, limit)
                       for k in present)
        nav.append((anchor, T[heading]))
        blocks.append(f'<section id="{anchor}"><h2>{T[heading]}</h2>{body}</section>')

    modified = max([profile.get("rm:modified", "")] +
                   [i.get("rm:modified", "") for items in sections.values() for i in items])[:10]
    other_file, other_label, other_lang = T["other"]
    photo = f'<img class="avatar" src="{avatar}" alt="{esc(main_name)}" width="144">' if avatar else ""
    nav_html = "".join(f'<a href="#{a}">{esc(label)}</a>' for a, label in nav)
    description = " ".join([main_name, t(profile.get("affiliations", [{}])[0].get("affiliation"), lang)])

    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(main_name)} | {esc(sub_name)}</title>
<meta name="description" content="{esc(description)}">
<link rel="stylesheet" href="style.css">
</head>
<body>
<nav><div class="wrap">{nav_html}<a class="lang" href="{other_file}" lang="{other_lang}">{other_label}</a></div></nav>
<header class="wrap">
{photo}
<div>
<h1>{esc(main_name)}</h1>
<p class="sub">{esc(sub_name)}</p>
<p>{affiliation}</p>
<ul class="links">{link_html}</ul>
</div>
</header>
<main class="wrap">
{"".join(blocks)}
</main>
<footer class="wrap">{T["updated"]}: {esc(modified)} · {T["source"]}: {link(f"https://researchmap.jp/{PERMALINK}", "researchmap")}</footer>
</body>
</html>
"""


def main():
    profile, sections = load()
    OUT.mkdir(exist_ok=True)
    shutil.copy(ROOT / "style.css", OUT / "style.css")

    avatar = ""
    if profile.get("image"):
        try:
            (OUT / "avatar.png").write_bytes(fetch(profile["image"]))
            avatar = "avatar.png"
        except OSError as err:
            print(f"写真を取得できませんでした: {err}", file=sys.stderr)

    for lang in TEXT:
        (OUT / TEXT[lang]["file"]).write_text(page(profile, sections, lang, avatar), encoding="utf-8")
    print({k: len(v) for k, v in sections.items()})


if __name__ == "__main__":
    main()
