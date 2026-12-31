#!/usr/bin/env python3
"""Build index.html, ko/index.html, sitemap.xml and robots.txt for seoulart.jes-pr.com.

Reads template.html and data/exhibitions.json. Pre-renders the exhibition list
as plain HTML (so search engines can read it) and writes SEO metadata.
The page's script replaces the pre-rendered list with the interactive view.

Usage: python3 build.py   (run from the repository root)
Also builds korea/index.html and korea/ko/ from korea/template.html, and one page per
neighborhood in AREA_PAGES (hannam/, ko/hannam/ ...). Never edit generated files by hand.
"""
import datetime, html, json, os, re

SITE = "https://seoulart.jes-pr.com/"
INSTAGRAM = "https://www.instagram.com/seoulartonview/"  # set to the full profile URL once the account exists, e.g. https://www.instagram.com/seoulartonview/
ROOT = os.path.dirname(os.path.abspath(__file__))


def e(s):
    return html.escape(s or "", quote=True)


def fmt(d):
    if not d:
        return None
    dt = datetime.date.fromisoformat(d)
    return dt.strftime("%b. %-d, %Y").replace("May.", "May").replace("Jun.", "June").replace("Jul.", "July").replace("Sep.", "Sept.").replace("Mar.", "March").replace("Apr.", "April")


def keep_blurbs(folder, indent):
    """Descriptions are kept in blurbs.json by record id, so an update that drops
    a record's "blurb" gets it back here. Lists current shows without one."""
    dp, bp = os.path.join(ROOT, folder, "exhibitions.json"), os.path.join(ROOT, folder, "blurbs.json")
    data = json.load(open(dp, encoding="utf-8"))
    store = json.load(open(bp, encoding="utf-8")) if os.path.exists(bp) else {}
    today = datetime.date.today().isoformat()
    restored, missing = [], []
    for x in data["exhibitions"]:
        if x.get("between"):
            continue
        if x.get("blurb"):
            store[x["id"]] = x["blurb"]
        elif x["id"] in store:
            x["blurb"] = store[x["id"]]
            restored.append(x["id"])
        elif x["end"] >= today:
            missing.append(x["id"])
    json.dump(store, open(bp, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
    if restored:
        json.dump(data, open(dp, "w", encoding="utf-8"), ensure_ascii=False, indent=indent)
        print(folder, "descriptions restored:", ", ".join(restored))
    if missing:
        print(folder, "shows without a description (blurb):", ", ".join(missing))


# Neighborhoods with their own page. Keep an id here even when its list gets short,
# so that a page Google knows never disappears.
AREA_PAGES = {
    "hannam": ("Hannam & Itaewon", "한남·이태원"),
    "samcheong": ("Samcheong & Bukchon", "삼청·북촌·서촌"),
    "cheongdam": ("Cheongdam & Dosan Park", "청담·도산공원"),
    "central": ("Gwanghwamun & Jung-gu", "광화문·중구"),
    "gangnam": ("Gangnam & Sinsa", "강남·신사·잠실"),
    "west": ("Yeouido & West Seoul", "여의도·서울 서부"),
    "north": ("Daehangno & Northern Seoul", "대학로·서울 북부"),
    "seongsu": ("Seongsu", "성수"),
    "yeonhui": ("Yeonhui", "연희"),
    "pyeongchang": ("Pyeongchang & Buam", "평창·부암"),
    "gwacheon": ("Gwacheon", "과천"),
    "southgg": ("Yongin, Suwon & Ansan", "용인·수원·안산"),
}
UTM = "https://jes-pr.com/?utm_source=seoulartonview&amp;utm_medium=referral&amp;utm_campaign=%s&amp;utm_content=footer"
ORG = {"@type": "Organization", "@id": "https://jes-pr.com/#org", "name": "JESPR", "alternateName": "제스퍼",
       "url": "https://jes-pr.com/", "description": "Global art PR agency based in Seoul.", "sameAs": [INSTAGRAM]}


def by(L, campaign):
    a = '<a href="%s" target="_blank" rel="noopener">jes-pr.com</a>' % (UTM % campaign)
    return ("운영: 글로벌 아트 홍보 에이전시 JESPR(제스퍼) " if L == "ko" else "Run by JESPR, a global art PR agency: ") + a


def kdate(d):
    return datetime.date.fromisoformat(d).strftime("%Y.%-m.%-d")


def static_list(regions, shows, L, link=None):
    """The exhibition list as plain HTML, so that search engines read it without scripts."""
    parts = []
    for r in regions:
        items = [x for x in shows if x["region"] == r["id"]]
        if not items:
            continue
        name = e(r[L])
        if link and r["id"] in AREA_PAGES:
            name = '<a href="%s%s/">%s</a>' % (link, r["id"], name)
        if L == "en":
            name += " <small>%s</small>" % e(r["ko"])
        parts.append('<div class="region-static"><h2>%s</h2><ul>' % name)
        for x in items:
            ten, tko = x["title"].get("en"), x["title"].get("ko")
            artists = x.get("artists", {}).get(L)
            if L == "ko":
                t = tko or ten
                title = "<strong>&lt;%s&gt;</strong>" % e(t) if t else ""
                venue = e(x["venue"].get("ko") or x["venue"]["en"])
                dates = "%s–%s" % (kdate(x["start"]), kdate(x["end"])) if x.get("start") else "%s까지" % kdate(x["end"])
            else:
                t = ten
                title = "<strong>%s%s</strong>" % ("<i>%s</i>" % e(ten) if ten else "", " &lt;%s&gt;" % e(tko) if tko and tko != ten else "")
                venue = e(x["venue"]["en"]) + (" (%s)" % e(x["venue"]["ko"]) if x["venue"].get("ko") else "")
                dates = "%s to %s" % (fmt(x["start"]), fmt(x["end"])) if x.get("start") else "Through %s" % fmt(x["end"])
            if x.get("url"):
                venue = '<a href="%s" rel="noopener">%s</a>' % (e(x["url"]), venue)
            bl = (x.get("blurb") or {}).get(L)
            parts.append("<li>%s%s<br>%s · %s%s</li>" % (
                title, " · " + e(artists) if artists and artists != t else "", venue, e(dates), "<br>" + e(bl) if bl else ""))
        parts.append("</ul></div>")
    return "\n".join(parts)


def item_list(name, shows, L, updated, image, city):
    out = []
    for i, x in enumerate(shows):
        ev = {"@type": "ExhibitionEvent", "name": x["title"].get(L) or x["title"].get("en") or x["title"].get("ko"),
              "startDate": x.get("start"), "endDate": x["end"], "eventStatus": "https://schema.org/EventScheduled",
              "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode", "image": image,
              "location": {"@type": "Place", "name": x["venue"].get(L) or x["venue"]["en"],
                           "address": {"@type": "PostalAddress", "addressLocality": city(x), "addressCountry": "KR"}}}
        if x.get("lat") is not None:
            ev["location"]["geo"] = {"@type": "GeoCoordinates", "latitude": x["lat"], "longitude": x["lng"]}
        if (x.get("blurb") or {}).get(L):
            ev["description"] = x["blurb"][L]
        if x.get("url"):
            ev["url"] = x["url"]
        out.append({"@type": "ListItem", "position": i + 1, "item": {k: v for k, v in ev.items() if v}})
    return {"@type": "ItemList", "name": name, "dateModified": updated, "numberOfItems": len(out), "itemListElement": out}


def head(L, url, alts, title, desc, site_name, image, updated, graph, script):
    return "\n".join([
        "<title>%s</title>" % html.escape(title, quote=False),
        '<meta name="description" content="%s">' % e(desc),
        '<link rel="canonical" href="%s">' % url,
        '<meta name="robots" content="index, follow, max-image-preview:large">',
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="%s">' % e(site_name),
        '<meta property="og:title" content="%s">' % e(title),
        '<meta property="og:description" content="%s">' % e(desc),
        '<meta property="og:url" content="%s">' % url,
        '<meta property="og:image" content="%s">' % image,
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta property="og:locale" content="%s">' % ("ko_KR" if L == "ko" else "en_US"),
        '<meta property="og:locale:alternate" content="%s">' % ("en_US" if L == "ko" else "ko_KR"),
        '<meta name="twitter:card" content="summary_large_image">',
        '<meta name="twitter:image" content="%s">' % image,
        '<link rel="alternate" hreflang="en" href="%s">' % alts["en"],
        '<link rel="alternate" hreflang="ko" href="%s">' % alts["ko"],
        '<link rel="alternate" hreflang="x-default" href="%s">' % alts["en"],
        '<meta name="last-modified" content="%s">' % updated,
        '<script type="application/ld+json">%s</script>' % json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("</", "<\\/"),
        "<script>%s</script>" % script,
    ])


def write(path, text):
    path = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    open(path, "w", encoding="utf-8").write(text)


def current(data, today):
    shows = [x for x in data["exhibitions"] if x.get("end") and datetime.date.fromisoformat(x["end"]) >= today]
    return sorted(shows, key=lambda x: x["end"])


def page(tpl, L, headhtml, listhtml, h1, sub, byline):
    out = tpl.replace('<html lang="en">', '<html lang="%s">' % L, 1)
    out = out.replace("<!--SEO_HEAD-->", headhtml).replace("<!--STATIC_LIST-->", listhtml).replace("<!--BY-->", byline)
    out = re.sub(r'(<h1 id="h-title">).*?(</h1>)', lambda m: m.group(1) + h1 + m.group(2), out, count=1)
    return re.sub(r'(<p id="h-sub">).*?(</p>)', lambda m: m.group(1) + sub + m.group(2), out, count=1)


def js(v):
    return json.dumps(v, ensure_ascii=False).replace("</", "<\\/")


def main():
    keep_blurbs("data", 1)
    keep_blurbs("korea/data", 2)
    urls = []

    # ---- Seoul map: / and /ko/
    data = json.load(open(os.path.join(ROOT, "data/exhibitions.json"), encoding="utf-8"))
    tpl = open(os.path.join(ROOT, "template.html"), encoding="utf-8").read()
    updated = data.get("updated") or datetime.date.today().isoformat()
    today = datetime.date.fromisoformat(updated)
    # The page stays up for a week, so the month in titles is the month of the coming days.
    m = today + datetime.timedelta(days=5)
    month, kmonth = m.strftime("%B %Y"), "%d년 %d월" % (m.year, m.month)
    regions, shows = data["regions"], current(data, today)
    n = len(shows)
    img = SITE + "og.png"

    def city(x):
        return "Gyeonggi" if x["region"] in ("gwacheon", "southgg") else "Seoul"

    alts = {"en": SITE, "ko": SITE + "ko/"}
    info = {
        "en": {"title": "Seoul Art Exhibitions Now: %s Map | Seoul Art On View" % month,
               "desc": "%d current and upcoming art exhibitions in Seoul on one map: galleries and museums in Hannam, Samcheong, Cheongdam and more, with dates, closed days and gallery routes. Free, updated weekly." % n,
               "sub": "Seoul art map: what's on now at galleries, museums and nonprofit spaces in Seoul and Gyeonggi, by neighborhood. Updated weekly."},
        "ko": {"title": "서울 전시 지도: %s 갤러리·미술관 전시 일정 | Seoul Art On View" % kmonth,
               "desc": "%s 서울에서 볼 만한 전시 %d개를 지도 한 장에 모았습니다. 한남, 삼청, 청담, 성수 등 권역별 갤러리·미술관 전시 일정과 휴관일, 관람 동선을 매주 업데이트합니다. 운영: JESPR(제스퍼)." % (kmonth, n),
               "sub": '<strong class="kname">서울 전시 지도</strong>서울·경기 갤러리, 미술관, 비영리 공간의 전시를 권역별로 정리했습니다. 매주 업데이트합니다.'}}
    website = {"@type": "WebSite", "@id": SITE + "#website", "name": "Seoul Art On View",
               "alternateName": ["서울 전시 지도", "Seoul Art Map", "Seoul exhibitions map"], "url": SITE,
               "inLanguage": ["en", "ko"], "publisher": {"@id": "https://jes-pr.com/#org"}}
    areas = "window.AREA_PAGES=%s;" % js(list(AREA_PAGES))
    pg = "window.PAGE=%s;" % js({L: {"title": v["title"], "sub": v["sub"]} for L, v in info.items()})
    for L, base, path in (("en", "", "index.html"), ("ko", "../", "ko/index.html")):
        v = info[L]
        script = pg + areas + ('window.DEFAULT_LANG="ko";window.DATA_BASE="../";' if L == "ko" else "")
        graph = [website, ORG, item_list("서울·경기 전시" if L == "ko" else "Exhibitions on view in Seoul and Gyeonggi", shows, L, updated, img, city)]
        write(path, page(tpl, L, head(L, alts[L], alts, v["title"], v["desc"], "Seoul Art On View", img, updated, graph, script),
                         static_list(regions, shows, L, base + ("ko/" if L == "ko" else "")), "Seoul Art On View", v["sub"], by(L, "seoul_map")))
        urls.append((alts[L], updated, alts))

    # ---- One page per neighborhood: the same map, opened on that area
    for rid, (en, ko) in AREA_PAGES.items():
        r = [x for x in regions if x["id"] == rid]
        items = [x for x in shows if x["region"] == rid]
        if not r:
            continue
        names = {"en": [], "ko": []}
        for L in names:
            for x in items:
                v = re.split(r"[,(]", x["venue"].get(L) or x["venue"]["en"])[0].strip()
                if v not in names[L]:
                    names[L].append(v)
        alts = {"en": SITE + rid + "/", "ko": SITE + "ko/" + rid + "/"}
        kind = "Art Exhibitions: %s Map" if rid in ("gwacheon", "southgg") else "Galleries: %s Exhibitions"
        info = {
            "en": {"h": "%s: art exhibitions now" % en,
                   "title": "%s %s" % (en, kind % month),
                   "desc": "Art exhibitions in %s, with dates and a map. On the list: %s. Updated weekly." % (en, ", ".join(names["en"][:5]) or "venues between shows"),
                   "sub": '<strong class="kname">%s: art exhibitions now</strong>%s' % (e(en), "Dates, closed days and directions for every show on our list in this area. Updated weekly.")},
            "ko": {"title": "%s 전시: %s 갤러리·미술관 일정 | 서울 전시 지도" % (ko, kmonth),
                   "desc": "%s %s 전시 일정과 지도입니다. %s 등의 전시를 매주 업데이트합니다." % (kmonth, ko, ", ".join(names["ko"][:5]) or "이 권역 공간"),
                   "sub": '<strong class="kname">%s 전시</strong>%s' % (e(ko), "이 권역에서 볼 수 있는 전시의 일정과 휴관일, 길찾기를 정리했습니다. 매주 업데이트합니다.")}}
        pg = "window.PAGE=%s;" % js({L: {"title": v["title"], "sub": v["sub"]} for L, v in info.items()})
        for L in ("en", "ko"):
            v, base = info[L], "../" if L == "en" else "../../"
            script = pg + areas + 'window.DEFAULT_REGION="%s";window.DEFAULT_LANG="%s";window.DATA_BASE="%s";' % (rid, L, base)
            crumbs = {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "서울 전시 지도" if L == "ko" else "Seoul Art On View", "item": SITE + ("ko/" if L == "ko" else "")},
                {"@type": "ListItem", "position": 2, "name": ko if L == "ko" else en, "item": alts[L]}]}
            graph = [ORG, crumbs, item_list(v["title"].split(" | ")[0], items, L, updated, img, city)]
            home = '<a href="%s" style="color:inherit;text-decoration:none">Seoul Art On View</a>' % (base + ("ko/" if L == "ko" else ""))
            write(("ko/" if L == "ko" else "") + rid + "/index.html",
                  page(tpl, L, head(L, alts[L], alts, v["title"], v["desc"], "Seoul Art On View", img, updated, graph, script),
                       static_list(regions, items, L), home, v["sub"], by(L, "seoul_map")))
            urls.append((alts[L], updated, alts))

    # ---- Korea map: /korea/ and /korea/ko/
    kdata = json.load(open(os.path.join(ROOT, "korea/data/exhibitions.json"), encoding="utf-8"))
    ktpl = open(os.path.join(ROOT, "korea/template.html"), encoding="utf-8").read()
    kupd = kdata.get("updated") or updated
    kshows = current(kdata, datetime.date.fromisoformat(kupd))
    rname = {r["id"]: r["en"] for r in kdata["regions"]}
    alts = {"en": SITE + "korea/", "ko": SITE + "korea/ko/"}
    kimg = SITE + "korea/og.png"
    info = {
        "en": {"title": "Korea Art Museum Exhibitions: %s Map of Public Museums" % month, "h1": "Korea Public Museum Map",
               "desc": "%d current and upcoming exhibitions at Korea's national, city and provincial art museums, on one map: MMCA, SeMA, Busan, Daegu, Gwangju, Jeju and more. Free, updated weekly." % len(kshows),
               "sub": "What's on now at national, city, county and provincial art museums across Korea. Updated weekly."},
        "ko": {"title": "전국 미술관 전시 일정: %s 국립·시립·도립 미술관 지도" % kmonth, "h1": "전국 국공립 미술관 지도",
               "desc": "%s 전국 국공립 미술관 전시 %d개를 지도 한 장에 모았습니다. 국립현대미술관, 서울시립미술관, 부산, 대구, 광주, 제주 등의 전시 일정을 매주 업데이트합니다." % (kmonth, len(kshows)),
               "sub": re.search(r'ko: \{.*?sub: "(.*?)"', ktpl, re.S).group(1)}}
    pg = "window.PAGE=%s;" % js({L: {"title": v["title"]} for L, v in info.items()})
    for L, path in (("en", "korea/index.html"), ("ko", "korea/ko/index.html")):
        v = info[L]
        script = pg + ('window.DEFAULT_LANG="ko";window.DATA_BASE="../";' if L == "ko" else "")
        graph = [{"@type": "WebSite", "@id": SITE + "korea/#website", "name": "Korea Public Museum Map", "alternateName": "전국 국공립 미술관 지도",
                  "url": SITE + "korea/", "inLanguage": ["en", "ko"], "publisher": {"@id": "https://jes-pr.com/#org"}}, ORG,
                 item_list(v["h1"], kshows, L, kupd, kimg, lambda x: rname.get(x["region"], "Korea"))]
        write(path, page(ktpl, L, head(L, alts[L], alts, v["title"], v["desc"], "Korea Public Museum Map by JESPR", kimg, kupd, graph, script),
                         static_list(kdata["regions"], kshows, L), v["h1"], v["sub"], by(L, "korea_map")))
        urls.append((alts[L], kupd, alts))

    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "".join(
        '<url><loc>%s</loc><lastmod>%s</lastmod>%s</url>\n' % (u, d, "".join('<xhtml:link rel="alternate" hreflang="%s" href="%s"/>' % (k, a[k]) for k in ("en", "ko")))
        for u, d, a in urls) + "</urlset>\n")
    write("robots.txt", "User-agent: *\nAllow: /\nSitemap: %ssitemap.xml\n" % SITE)
    print("built: %d exhibitions, %d pages, updated %s" % (n, len(urls), updated))


if __name__ == "__main__":
    main()
