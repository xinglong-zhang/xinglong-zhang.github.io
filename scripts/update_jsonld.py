#!/usr/bin/env python3
"""Regenerate the <script type="application/ld+json"> block of every page.

Each page gets one schema.org @graph that describes the site, the lab, the PI
and the page itself. Lists (publications, people, gallery images, resources)
are parsed from the page's own HTML, so re-run this after editing content:

    make jsonld

Only the Python standard library is used.
"""

import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://xinglong-zhang.github.io/"

SITE_ID = BASE + "#website"
LAB_ID = BASE + "#lab"
PI_ID = BASE + "#xinglong-zhang"
DEPT_ID = "https://chem.cuhk.edu.hk/#organization"
CUHK_ID = "https://www.cuhk.edu.hk/#organization"
CHEMSMART_ID = BASE + "#chemsmart"
BLOG_ID = BASE + "blog.html#blog"

PI_SAME_AS = [
    "https://chem.cuhk.edu.hk/zxl/",
    "https://orcid.org/0000-0003-1698-692X",
    "https://scholar.google.co.uk/citations?hl=en&user=3XhNj60AAAAJ",
    "https://github.com/xinglong-zhang",
    "https://twitter.com/XZhangChem",
    "https://academictree.org/chemistry/tree.php?pid=685436",
]

KNOWS_ABOUT = {
    "en": [
        "Computational chemistry",
        "Quantum chemistry",
        "Density functional theory",
        "Reaction mechanisms",
        "Organic catalysis",
        "Organometallic catalysis",
        "Asymmetric catalysis",
        "Machine learning interatomic potentials",
        "Computational chemistry workflow automation",
    ],
    "zh": [
        "计算化学",
        "量子化学",
        "密度泛函理论",
        "反应机理",
        "有机催化",
        "有机金属催化",
        "不对称催化",
        "机器学习原子间势",
        "计算化学自动化",
    ],
}

# Localised strings.
L = {
    "en": {
        "lang": "en",
        "lab": "Zhang Lab",
        "lab_alt": ["Zhang Group", "Xinglong Zhang Lab", "章兴龙课题组"],
        "lab_desc": (
            "Computational chemistry research group at the Department of "
            "Chemistry, The Chinese University of Hong Kong, studying organic "
            "and organometallic catalysis, developing automation tools and "
            "applying machine learning."
        ),
        "pi": "Xinglong Zhang",
        "pi_alt": "章兴龙",
        "pi_title": "Vice-Chancellor Assistant Professor",
        "dept": "Department of Chemistry, The Chinese University of Hong Kong",
        "cuhk": "The Chinese University of Hong Kong",
        "oxford": "University of Oxford",
        "cambridge": "University of Cambridge",
        "street": (
            "Run Run Shaw Science Building, The Chinese University of Hong Kong"
        ),
        "locality": "Shatin, New Territories",
        "region": "Hong Kong",
        "home": "Home",
        "blog": "Blog",
        "chemsmart_desc": (
            "Chemistry Simulation and Modeling Automation Toolkit for "
            "high-efficiency computational chemistry workflows."
        ),
    },
    "zh": {
        "lang": "zh-Hans",
        "lab": "章兴龙课题组",
        "lab_alt": ["Zhang Lab", "Zhang Group", "Xinglong Zhang Lab"],
        "lab_desc": (
            "香港中文大学化学系章兴龙课题组，专注于计算化学与量子化学，"
            "研究有机及有机金属催化，开发自动化工具并应用机器学习技术。"
        ),
        "pi": "章兴龙",
        "pi_alt": "Xinglong Zhang",
        "pi_title": "校长助理教授",
        "dept": "香港中文大学化学系",
        "cuhk": "香港中文大学",
        "oxford": "牛津大学",
        "cambridge": "剑桥大学",
        "street": "香港中文大学逸夫科学大楼",
        "locality": "新界沙田",
        "region": "香港",
        "home": "首页",
        "blog": "学术博客",
        "chemsmart_desc": "用于高效计算化学工作流程的化学模拟与建模自动化工具包。",
    },
}


# --------------------------------------------------------------------------
# Small HTML helpers
# --------------------------------------------------------------------------


def text(fragment):
    """Strip tags, unescape entities and collapse whitespace."""
    fragment = re.sub(r"<br\s*/?>", " ", fragment)
    fragment = re.sub(r"<[^>]+>", "", fragment)
    return " ".join(html.unescape(fragment).split())


def strip_emoji(s):
    return re.sub(r"[\U0001F1E6-\U0001F1FF\U0001F300-\U0001FAFF]", "", s).strip()


def meta(src, name):
    m = re.search(
        r'<meta\s+name="%s"\s+content="([^"]*)"' % re.escape(name), src, re.S
    )
    return " ".join(html.unescape(m.group(1)).split()) if m else None


def title(src):
    m = re.search(r"<title>(.*?)</title>", src, re.S)
    return text(m.group(1)) if m else None


def canonical(src, rel):
    m = re.search(r'rel="canonical"\s+href="([^"]+)"', src)
    return m.group(1) if m else BASE + rel


def absolute(href, rel):
    """Resolve an href found in page `rel` to an absolute URL."""
    if re.match(r"https?://", href):
        return href
    parts = rel.split("/")[:-1]
    for seg in href.split("/"):
        if seg == "..":
            parts = parts[:-1]
        elif seg not in ("", "."):
            parts.append(seg)
    return BASE + "/".join(parts)


def git_date(rel, first=False):
    out = subprocess.run(
        ["git", "-C", str(ROOT), "log", "--format=%cs", "--", rel],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    if not out:
        return None
    return out[-1] if first else out[0]


def no_comments(src):
    return re.sub(r"<!--.*?-->", "", src, flags=re.S)


# --------------------------------------------------------------------------
# Shared entities
# --------------------------------------------------------------------------


def address(t):
    return {
        "@type": "PostalAddress",
        "streetAddress": t["street"],
        "addressLocality": t["locality"],
        "addressRegion": t["region"],
        "addressCountry": "HK",
    }


def shared_nodes(t):
    return [
        {
            "@type": "WebSite",
            "@id": SITE_ID,
            "url": BASE,
            "name": t["lab"],
            "alternateName": t["lab_alt"],
            "inLanguage": ["en", "zh-Hans"],
            "publisher": {"@id": LAB_ID},
        },
        {
            "@type": "CollegeOrUniversity",
            "@id": CUHK_ID,
            "name": t["cuhk"],
            "alternateName": "CUHK",
            "url": "https://www.cuhk.edu.hk/",
            "sameAs": [
                "https://en.wikipedia.org/wiki/Chinese_University_of_Hong_Kong"
            ],
        },
        {
            "@type": "Organization",
            "@id": DEPT_ID,
            "name": t["dept"],
            "url": "https://chem.cuhk.edu.hk/",
            "parentOrganization": {"@id": CUHK_ID},
        },
        {
            "@type": "ResearchOrganization",
            "@id": LAB_ID,
            "name": t["lab"],
            "alternateName": t["lab_alt"],
            "description": t["lab_desc"],
            "url": BASE,
            "logo": BASE + "images/logo/zhang_lab.png",
            "image": BASE + "images/group.jpg",
            "address": address(t),
            "parentOrganization": {"@id": DEPT_ID},
            "founder": {"@id": PI_ID},
            "knowsAbout": KNOWS_ABOUT["zh" if t["lang"] != "en" else "en"],
        },
        {
            "@type": "Person",
            "@id": PI_ID,
            "name": t["pi"],
            "alternateName": t["pi_alt"],
            "givenName": "Xinglong",
            "familyName": "Zhang",
            "honorificPrefix": "Dr.",
            "jobTitle": t["pi_title"],
            "image": BASE + "images/people/xinglong.jpg",
            "url": BASE + ("about.html" if t["lang"] == "en" else "zh/about.html"),
            "worksFor": {"@id": DEPT_ID},
            "affiliation": [{"@id": LAB_ID}, {"@id": CUHK_ID}],
            "alumniOf": [
                {
                    "@type": "CollegeOrUniversity",
                    "name": t["oxford"],
                    "url": "https://www.ox.ac.uk/",
                },
                {
                    "@type": "CollegeOrUniversity",
                    "name": t["cambridge"],
                    "url": "https://www.cam.ac.uk/",
                },
            ],
            "knowsAbout": KNOWS_ABOUT["zh" if t["lang"] != "en" else "en"],
            "sameAs": PI_SAME_AS,
        },
    ]


def chemsmart_node(t):
    return {
        "@type": "SoftwareSourceCode",
        "@id": CHEMSMART_ID,
        "name": "CHEMSMART",
        "description": t["chemsmart_desc"],
        "codeRepository": "https://github.com/xinglong-zhang/chemsmart",
        "url": "https://chemsmart.readthedocs.io/en/latest/",
        "programmingLanguage": "Python",
        "author": {"@id": PI_ID},
        "publisher": {"@id": LAB_ID},
        "sameAs": ["https://doi.org/10.48550/arXiv.2508.20042"],
    }


def breadcrumb(page_url, name, t, lang, parent=None):
    home = BASE if lang == "en" else BASE + "zh/index.html"
    items = [(t["home"], home)]
    if parent:
        items.append(parent)
    items.append((name, page_url))
    return {
        "@type": "BreadcrumbList",
        "@id": page_url + "#breadcrumb",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": n, "item": u}
            for i, (n, u) in enumerate(items, 1)
        ],
    }


# --------------------------------------------------------------------------
# Page-specific parsers
# --------------------------------------------------------------------------

DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"'<>?#]+")


def doi_from(href):
    m = DOI_RE.search(href)
    if m:
        return m.group(0).rstrip(".")
    m = re.search(r"nature\.com/articles/(s\d[\w.-]+)", href)
    if m:
        return "10.1038/" + m.group(1)
    return None


def split_authors(fragment):
    fragment = re.sub(r"<sup>.*?</sup>", "", fragment, flags=re.S)
    names = []
    # Names are ";"-separated; a few are typed with "," between names.
    parts = re.split(r";|(?<=\.),\s+(?=[A-Z][\w'-]+,)", text(fragment))
    for part in parts:
        name = re.sub(r"[*†‡§∇#]", "", part).strip(" ,.")
        name = re.sub(r"\s+In$", "", name)
        if not name:
            continue
        if not name.endswith("."):
            name += "."
        names.append(name)
    return names


def author_refs(names):
    return [
        {"@id": PI_ID} if n == "Zhang, X." else {"@type": "Person", "name": n}
        for n in names
    ]


def section(src, starts, ends):
    """Text between the first marker in `starts` and the first in `ends`."""
    s = min((src.find(m) for m in starts if m in src), default=-1)
    if s < 0:
        return ""
    e = min((src.find(m, s) for m in ends if src.find(m, s) > 0), default=len(src))
    return src[s:e]


def parse_entry(block, rel):
    """Return (href, title, authors, venue, year, tail) for one <li>."""
    a = re.search(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a\s*>', block, re.S)
    if not a:
        return None
    rest = block[a.end() :]
    # The citation is the line between the title's <br> and the next <br>.
    parts = re.split(r"<br\s*/?>", rest)
    line = next((p for p in parts[1:] if text(p)), parts[0])
    venue = re.search(r"<i>(.*?)</i>", line, re.S)
    year = re.search(r"<b>\s*(\d{4})\s*</b>", line) or re.search(
        r"arXiv\s+(\d{4})", text(line)
    )
    if venue:
        stop = venue.start()
    else:
        # Preprints have no italic venue: authors end at "arXiv <year>".
        m = re.search(r"\barXiv\b", line)
        stop = m.start() if m else len(line)
    authors = split_authors(line[:stop])
    return (
        absolute(a.group(1), rel),
        text(a.group(2)),
        authors,
        text(venue.group(1)) if venue else None,
        year.group(1) if year else None,
        text(line[venue.end() :]) if venue else "",
    )


def publications(src, rel):
    src = no_comments(src)
    items = []
    groups = [
        ("preprint", ["<u>Preprint:", "<u>预印本"], ["<u>Refereed Papers:", "<u>同行评审论文:"]),
        ("article", ["<u>Refereed Papers:", "<u>同行评审论文:"], ["<u>Book Chapters:", "<u>书籍章节:"]),
        ("chapter", ["<u>Book Chapters:", "<u>书籍章节:"], ["<u>Theses:", "<u>论文:"]),
        ("thesis", ["<u>Theses:", "<u>论文:"], ['id="table"', "</body>"]),
    ]
    for kind, starts, ends in groups:
        for m in re.finditer(r"<li>(.*?)</li>", section(src, starts, ends), re.S):
            entry = parse_entry(m.group(1), rel)
            if not entry:
                continue
            href, name, authors, venue, year, tail = entry
            doi = doi_from(href)
            node = {"headline": name, "name": name}
            if doi:
                node["url"] = "https://doi.org/" + doi
                node["identifier"] = {
                    "@type": "PropertyValue",
                    "propertyID": "DOI",
                    "value": doi,
                }
                if node["url"] != href:
                    node["sameAs"] = href
            else:
                node["url"] = href
            if authors:
                node["author"] = author_refs(authors)
            if year:
                node["datePublished"] = year
            if kind == "article" and venue:
                node["@type"] = "ScholarlyArticle"
                node["isPartOf"] = {"@type": "Periodical", "name": venue}
            elif kind == "preprint":
                node["@type"] = "ScholarlyArticle"
                node["publisher"] = {"@type": "Organization", "name": "arXiv"}
            elif kind == "chapter":
                node["@type"] = "Chapter"
                if venue:
                    node["isPartOf"] = {"@type": "Book", "name": venue}
            elif kind == "thesis":
                node["@type"] = "Thesis"
                if venue:
                    node["inSupportOf"] = venue
                uni = re.match(r",?\s*([^.]+)\.", tail)
                if uni:
                    node["sourceOrganization"] = {
                        "@type": "CollegeOrUniversity",
                        "name": uni.group(1).strip(),
                    }
            else:
                node["@type"] = "ScholarlyArticle"
            items.append({"@type": node.pop("@type"), **node})
    return items


def people(src, rel):
    src = no_comments(src)
    team = section(src, ["<strong>Team</strong>", "<strong>团队</strong>"], ["<h1"])
    members, photo = [], None
    for td in re.findall(r"<td>(.*?)</td>", team, re.S):
        h3 = re.search(r"<h3[^>]*>(.*?)</h3>", td, re.S)
        img = re.search(r'<img[^>]*src="([^"]+)"', td)
        if not h3:
            # Photos sit in the cell before the member's details.
            photo = img.group(1) if img else photo
            continue
        name = strip_emoji(text(re.sub(r"<span.*?</span>", "", h3.group(1), flags=re.S)))
        person = {"@type": "Person", "name": name}
        h4 = re.search(r"<h4[^>]*>(.*?)</h4>", td, re.S)
        if h4:
            role = re.split(r"<br\s*/?>", h4.group(1))[0]
            person["jobTitle"] = text(role)
        src_img = img.group(1) if img else photo
        if src_img:
            person["image"] = absolute(src_img, rel)
        photo = None
        site = re.search(r'<a\s[^>]*href="([^"]+)"[^>]*>\s*(Personal Website|个人网站|个人主页)', td)
        if site:
            person["url"] = site.group(1)
        person["memberOf"] = {"@id": LAB_ID}
        members.append(person)
    return members


def gallery_images(src, rel):
    body = no_comments(src).split('id="content"', 1)[-1].split('id="table"', 1)[0]
    imgs = []
    for tag in re.findall(r"<img\b[^>]*>", body, re.S):
        s = re.search(r'src="([^"]+)"', tag)
        a = re.search(r'alt="([^"]*)"', tag)
        if not s or "/logo/" in s.group(1):
            continue
        node = {"@type": "ImageObject", "contentUrl": absolute(s.group(1), rel)}
        if a and a.group(1).strip():
            node["caption"] = " ".join(html.unescape(a.group(1)).split())
        imgs.append(node)
    return imgs


def pdf_links(src, rel):
    body = no_comments(src).split('id="content"', 1)[-1].split('id="table"', 1)[0]
    docs, seen = [], set()
    for href, label in re.findall(
        r'<a\s[^>]*href="([^"]+\.pdf)"[^>]*>(.*?)</a\s*>', body, re.S
    ):
        url = absolute(href, rel)
        if url in seen:
            continue
        seen.add(url)
        name = text(label) or Path(href).stem.replace("_", " ")
        docs.append(
            {
                "@type": "DigitalDocument",
                "name": name,
                "url": url,
                "encodingFormat": "application/pdf",
                "author": {"@id": LAB_ID},
            }
        )
    return docs


def blog_posts(src, rel):
    posts = []
    for href, label in re.findall(
        r'<a\s[^>]*href="([^"]*blogs/[^"]+\.html)"[^>]*>(.*?)</a\s*>', src, re.S
    ):
        url = absolute(href, rel)
        if any(p["@id"] == url + "#article" for p in posts):
            continue
        posts.append({"@type": "BlogPosting", "@id": url + "#article", "headline": text(label), "url": url})
    return posts


# --------------------------------------------------------------------------
# Page builders
# --------------------------------------------------------------------------

PAGE_TYPES = {
    "index.html": "WebPage",
    "about.html": "ProfilePage",
    "people.html": "AboutPage",
    "research.html": "WebPage",
    "publications.html": "CollectionPage",
    "teaching.html": "WebPage",
    "gallery.html": "ImageGallery",
    "resources.html": "CollectionPage",
    "openings.html": "WebPage",
    "blog.html": "CollectionPage",
    "poster.html": "WebPage",
}


def build(rel, src):
    lang = "zh" if rel.startswith("zh/") else "en"
    t = L[lang]
    page = rel.split("/")[-1]
    url = canonical(src, rel)
    name = title(src)
    desc = meta(src, "description")

    graph = shared_nodes(t)
    is_post = rel.startswith("blogs/")
    webpage = {
        "@type": "WebPage" if is_post else PAGE_TYPES.get(page, "WebPage"),
        "@id": url + "#webpage",
        "url": url,
        "name": name,
        "inLanguage": t["lang"],
        "isPartOf": {"@id": SITE_ID},
        "publisher": {"@id": LAB_ID},
    }
    if desc:
        webpage["description"] = desc
    if page == "index.html" and not is_post:
        webpage["about"] = {"@id": LAB_ID}
        webpage["mainEntity"] = {"@id": LAB_ID}
    else:
        webpage["breadcrumb"] = {"@id": url + "#breadcrumb"}

    extra = []

    if is_post:
        m = re.search(r"<h1[^>]*>(.*?)</h1>", src, re.S)
        headline = text(m.group(1)) if m else name
        after_h1 = src[m.end() :] if m else src
        paras = (text(p) for p in re.findall(r"<p>(.*?)</p>", after_h1, re.S))
        first_p = next((p for p in paras if len(p) > 40), None)
        webpage["name"] = headline
        post = {
            "@type": "BlogPosting",
            "@id": url + "#article",
            "headline": headline,
            "url": url,
            "mainEntityOfPage": {"@id": url + "#webpage"},
            "isPartOf": {"@id": BLOG_ID},
            "inLanguage": t["lang"],
            "author": {"@id": PI_ID},
            "publisher": {"@id": LAB_ID},
            "datePublished": git_date(rel, first=True),
        }
        if first_p:
            summary = first_p
            post["description"] = summary if len(summary) < 300 else summary[:297].rsplit(" ", 1)[0] + "…"
        webpage["mainEntity"] = {"@id": url + "#article"}
        extra.append(post)
        extra.append(breadcrumb(url, headline, t, lang, (t["blog"], BASE + "blog.html")))
    elif page != "index.html":
        crumb = name.split("|")[0].strip()
        extra.append(breadcrumb(url, crumb, t, lang))

    if page == "about.html":
        webpage["mainEntity"] = {"@id": PI_ID}
        webpage["about"] = {"@id": PI_ID}
    elif page == "people.html":
        members = people(src, rel)
        webpage["about"] = {"@id": LAB_ID}
        webpage["mainEntity"] = {"@id": LAB_ID}
        extra.append(
            {"@id": LAB_ID, "member": [{"@id": PI_ID}] + members}
        )
    elif page == "research.html":
        webpage["about"] = {"@id": LAB_ID}
        webpage["mentions"] = {"@id": CHEMSMART_ID}
        extra.append(chemsmart_node(t))
    elif page == "publications.html":
        pubs = publications(src, rel)
        webpage["about"] = {"@id": PI_ID}
        webpage["mainEntity"] = {
            "@type": "ItemList",
            "numberOfItems": len(pubs),
            "itemListOrder": "https://schema.org/ItemListOrderDescending",
            "itemListElement": [
                {"@type": "ListItem", "position": i, "item": p}
                for i, p in enumerate(pubs, 1)
            ],
        }
    elif page == "teaching.html":
        webpage["about"] = {"@id": PI_ID}
    elif page == "gallery.html":
        webpage["about"] = {"@id": LAB_ID}
        webpage["image"] = gallery_images(src, rel)
    elif page == "resources.html":
        webpage["about"] = {"@id": LAB_ID}
        webpage["hasPart"] = pdf_links(src, rel)
    elif page == "openings.html":
        webpage["about"] = {"@id": LAB_ID}
        if lang == "en":
            webpage["mainEntity"] = {"@id": url + "#postdoc"}
            extra.append(
                {
                    "@type": "JobPosting",
                    "@id": url + "#postdoc",
                    "title": "Postdoctoral Researcher in Computational Chemistry and Machine Learning",
                    "description": (
                        "<p>Zhang Lab at The Chinese University of Hong Kong "
                        "seeks one postdoctoral researcher in computational "
                        "chemistry/machine learning to lead and support "
                        "projects in computational catalysis, machine learning "
                        "and software development, work with experimental "
                        "collaborators and help mentor students. A PhD in "
                        "chemistry (or engineering/computer science) and "
                        "experience with computational chemistry and Python "
                        "programming are required; machine learning experience "
                        "is a plus. The initial contract is for up to one "
                        "year, renewable subject to performance and mutual "
                        "agreement.</p>"
                    ),
                    "datePosted": "2027-01-02",
                    "employmentType": "FULL_TIME",
                    "hiringOrganization": {
                        "@type": "Organization",
                        "name": "The Chinese University of Hong Kong",
                        "sameAs": "https://www.cuhk.edu.hk/",
                        "logo": BASE + "images/logo/cuhk.png",
                    },
                    "jobLocation": {"@type": "Place", "address": address(t)},
                    "directApply": False,
                    "url": url,
                }
            )
    elif page == "blog.html":
        posts = blog_posts(src, rel)
        webpage["mainEntity"] = {"@id": BLOG_ID}
        extra.append(
            {
                "@type": "Blog",
                "@id": BLOG_ID,
                "name": name.split("|")[0].strip(),
                "url": BASE + "blog.html",
                "author": {"@id": PI_ID},
                "publisher": {"@id": LAB_ID},
                "blogPost": posts,
            }
        )
    elif page == "poster.html":
        webpage["about"] = {"@id": CHEMSMART_ID}
        webpage["primaryImageOfPage"] = {
            "@type": "ImageObject",
            "contentUrl": BASE + "resources/chemsmart_poster.png",
            "caption": "CHEMSMART poster",
        }
        extra.append(chemsmart_node(t))

    return {"@context": "https://schema.org", "@graph": graph + [webpage] + extra}


def render(data):
    body = json.dumps(data, ensure_ascii=False, indent=2).replace("</", "<\\/")
    body = "\n".join("      " + line for line in body.splitlines())
    return '<script type="application/ld+json">\n' + body + "\n    </script>"


BLOCK_RE = re.compile(r'<script type="application/ld\+json">.*?</script>', re.S)


def main(paths):
    files = paths or subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "*.html"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    for rel in files:
        path = ROOT / rel
        src = path.read_text(encoding="utf-8")
        block = render(build(rel, src))
        if BLOCK_RE.search(src):
            new = BLOCK_RE.sub(lambda _: block, src, count=1)
        else:
            new = src.replace("</head>", "  " + block + "\n  </head>", 1)
        if new != src:
            path.write_text(new, encoding="utf-8")
            print("updated", rel)


if __name__ == "__main__":
    main(sys.argv[1:])
