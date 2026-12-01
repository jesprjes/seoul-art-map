#!/usr/bin/env python3
"""Build index.html, ko/index.html, sitemap.xml and robots.txt for seoulart.jes-pr.com.

Reads template.html and data/exhibitions.json. Pre-renders the exhibition list
as plain HTML (so search engines can read it) and writes SEO metadata.
The page's script replaces the pre-rendered list with the interactive view.

Usage: python3 build.py   (run from the repository root)
"""
import datetime, html, json, os

SITE = "https://seoulart.jes-pr.com/"
ROOT = os.path.dirname(os.path.abspath(__file__))


def e(s):
    return html.escape(s or "", quote=True)


def fmt(d):
    if not d:
        return None
    dt = datetime.date.fromisoformat(d)
    return dt.strftime("%b. %-d, %Y").replace("May.", "May").replace("Jun.", "June").replace("Jul.", "July").replace("Sep.", "Sept.").replace("Mar.", "March").replace("Apr.", "April")


def main():
    data = json.load(open(os.path.join(ROOT, "data/exhibitions.json"), encoding="utf-8"))
    tpl = open(os.path.join(ROOT, "template.html"), encoding="utf-8").read()
    updated = data.get("updated") or datetime.date.today().isoformat()
    today = datetime.date.fromisoformat(updated)
    regions = data["regions"]
    shows = [x for x in data["exhibitions"] if x.get("end") and datetime.date.fromisoformat(x["end"]) >= today]
    shows.sort(key=lambda x: (x.get("end") or "9999"))
    venues = {x["venue"]["en"] for x in shows}

    # Pre-rendered list, grouped by region in the file's region order.
    parts = []
    for r in regions:
        items = [x for x in shows if x["region"] == r["id"]]
        if not items:
            continue
        parts.append('<div class="region-static"><h2>%s <small>%s</small></h2><ul>' % (e(r["en"]), e(r["ko"])))
        for x in items:
            t = x["title"]["en"]
            title = "<i>%s</i>" % e(t) if t else ""
            ko = x["title"].get("ko")
            if ko and ko != t:
                title += " &lt;%s&gt;" % e(ko)
            dates = ("%s to %s" % (fmt(x["start"]), fmt(x["end"]))) if x.get("start") else "Through %s" % fmt(x["end"])
            venue = e(x["venue"]["en"]) + (" (%s)" % e(x["venue"]["ko"]) if x["venue"].get("ko") else "")
            if x.get("url"):
                venue = '<a href="%s" rel="noopener">%s</a>' % (e(x["url"]), venue)
            artists = x.get("artists", {}).get("en")
            parts.append("<li><strong>%s</strong>%s<br>%s · %s</li>" % (
                title, (" · " + e(artists)) if artists and artists != t else "", venue, e(dates)))
        parts.append("</ul></div>")
    static_list = "\n".join(parts)

    n = len(shows)
    desc = ("%d exhibitions on view at %d Seoul galleries, museums and nonprofit spaces, mapped by neighborhood and "
            "updated weekly. A visitor's guide to Seoul's art scene by JESPR." % (n, len(venues)))
    title = "Seoul Art Map: Galleries, Museums & Exhibitions in Seoul"
    BY_EN = 'Operated by <a href="https://www.jes-pr.com/" target="_blank" rel="noopener">JESPR</a> (제스퍼), an international art PR agency in Seoul.'
    BY_KO = '운영: <a href="https://www.jes-pr.com/" target="_blank" rel="noopener">JESPR(제스퍼)</a>, 서울의 국제 아트 PR 에이전시'
    ABOUT_EN = ("Seoul Art Map is a free guide to current exhibitions at Seoul galleries, museums and nonprofit art spaces, with some venues in Gyeonggi. "
                "It covers the main gallery districts: Samcheong and Bukchon, Hannam and Itaewon, Dosan Park and Cheongdam, Seongsu, and Gangnam, along with museums such as MMCA, SeMA and Leeum. "
                "Listings are checked every week. For national and city museums elsewhere in Korea, see the Korea Public Museum Map. Compiled by JESPR, an art PR agency in Seoul.")
    ABOUT_KO = ("서울 아트 맵은 서울 갤러리, 미술관, 비영리 전시 공간의 현재 전시를 정리한 무료 안내 지도입니다. 경기도 일부 공간도 포함합니다. "
                "삼청·북촌, 한남·이태원, 도산공원·청담, 성수, 강남 등 주요 갤러리 지역과 국립현대미술관, 서울시립미술관, 리움 같은 미술관을 다룹니다. "
                "매주 업데이트합니다. 서울 밖 전국 국공립미술관은 전국 국공립미술관 맵에서 볼 수 있습니다. 제작: 서울의 아트 PR 에이전시 JESPR.")

    events = []
    for x in shows:
        ev = {"@type": "ExhibitionEvent", "name": x["title"]["en"] or x["title"].get("ko"),
              "endDate": x["end"],
              "location": {"@type": "Place", "name": x["venue"]["en"],
                           "address": {"@type": "PostalAddress", "addressLocality": "Seoul" if x["region"] not in ("gwacheon", "southgg") else "Gyeonggi", "addressCountry": "KR"}},
              "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode"}
        if x.get("start"):
            ev["startDate"] = x["start"]
        if x.get("lat") is not None:
            ev["location"]["geo"] = {"@type": "GeoCoordinates", "latitude": x["lat"], "longitude": x["lng"]}
        if x.get("url"):
            ev["url"] = x["url"]
        if x.get("artists", {}).get("en"):
            ev["performer"] = {"@type": "Person", "name": x["artists"]["en"]}
        events.append(ev)
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "name": "Seoul Art Map", "alternateName": ["Seoul Arts Map", "Seoul Gallery and Museum Guide"], "url": SITE, "inLanguage": ["en", "ko"],
         "publisher": {"@type": "Organization", "name": "JESPR", "url": "https://www.jes-pr.com/"}},
        {"@type": "ItemList", "name": "Exhibitions on view in Seoul and Gyeonggi", "dateModified": updated,
         "numberOfItems": n,
         "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": ev} for i, ev in enumerate(events)]}]}

    head = "\n".join([
        "<title>%s</title>" % html.escape(title, quote=False),
        '<meta name="description" content="%s">' % e(desc),
        '<link rel="canonical" href="%s">' % SITE,
        '<meta name="robots" content="index, follow">',
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="Seoul Art Map by JESPR">',
        '<meta property="og:title" content="%s">' % e(title),
        '<meta property="og:description" content="%s">' % e(desc),
        '<meta property="og:url" content="%s">' % SITE,
        '<meta property="og:image" content="%sog.png">' % SITE,
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta property="og:locale" content="en_US">',
        '<meta property="og:locale:alternate" content="ko_KR">',
        '<meta name="twitter:card" content="summary_large_image">',
        '<meta name="twitter:title" content="%s">' % e(title),
        '<meta name="twitter:description" content="%s">' % e(desc),
        '<meta name="twitter:image" content="%sog.png">' % SITE,
        '<link rel="alternate" hreflang="en" href="%s">' % SITE,
        '<link rel="alternate" hreflang="ko" href="%sko/">' % SITE,
        '<link rel="alternate" hreflang="x-default" href="%s">' % SITE,
        '<meta name="last-modified" content="%s">' % updated,
        '<script type="application/ld+json">%s</script>' % json.dumps(ld, ensure_ascii=False).replace("</", "<\\/"),
    ])
    out = tpl.replace("<!--SEO_HEAD-->", head).replace("<!--STATIC_LIST-->", static_list).replace("<!--ABOUT-->", e(ABOUT_EN)).replace("<!--BY-->", BY_EN)
    open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(out)

    # Korean page (static Korean title, description and pre-rendered list)
    def kdate(d):
        return datetime.date.fromisoformat(d).strftime("%Y.%-m.%-d")
    kparts = []
    for r in regions:
        items = [x for x in shows if x["region"] == r["id"]]
        if not items:
            continue
        kparts.append('<div class="region-static"><h2>%s</h2><ul>' % e(r["ko"]))
        for x in items:
            kt = x["title"].get("ko") or x["title"].get("en")
            title = "<strong>&lt;%s&gt;</strong>" % e(kt) if kt else ""
            ka = x.get("artists", {}).get("ko")
            venue = e(x["venue"].get("ko") or x["venue"]["en"])
            if x.get("url"):
                venue = '<a href="%s" rel="noopener">%s</a>' % (e(x["url"]), venue)
            dates = ("%s–%s" % (kdate(x["start"]), kdate(x["end"]))) if x.get("start") else "%s까지" % kdate(x["end"])
            kparts.append("<li>%s%s<br>%s · %s</li>" % (title, (" · " + e(ka)) if ka and ka != kt else "", venue, dates))
        kparts.append("</ul></div>")
    ktitle = "서울 아트 맵: 서울 갤러리·미술관 전시 지도"
    kdesc = ("서울·경기 미술관, 갤러리, 비영리 공간의 현재 전시 %d건을 권역별 지도로 정리했습니다. 매주 업데이트합니다. 서울 전시 일정을 한 곳에서 확인하세요. 제작: JESPR." % n)
    kurl = SITE + "ko/"
    kld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "name": "서울 아트 맵", "alternateName": ["Seoul Art Map", "서울 전시 지도"], "url": kurl, "inLanguage": "ko",
         "publisher": {"@type": "Organization", "name": "JESPR", "url": "https://www.jes-pr.com/"}}]}
    khead = "\n".join([
        "<title>%s</title>" % ktitle,
        '<meta name="description" content="%s">' % e(kdesc),
        '<link rel="canonical" href="%s">' % kurl,
        '<meta name="robots" content="index, follow">',
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="서울 아트 맵 by JESPR">',
        '<meta property="og:title" content="%s">' % ktitle,
        '<meta property="og:description" content="%s">' % e(kdesc),
        '<meta property="og:url" content="%s">' % kurl,
        '<meta property="og:image" content="%sog.png">' % SITE,
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta property="og:locale" content="ko_KR">',
        '<meta property="og:locale:alternate" content="en_US">',
        '<meta name="twitter:card" content="summary_large_image">',
        '<meta name="twitter:image" content="%sog.png">' % SITE,
        '<link rel="alternate" hreflang="en" href="%s">' % SITE,
        '<link rel="alternate" hreflang="ko" href="%s">' % kurl,
        '<link rel="alternate" hreflang="x-default" href="%s">' % SITE,
        '<meta name="last-modified" content="%s">' % updated,
        '<script type="application/ld+json">%s</script>' % json.dumps(kld, ensure_ascii=False).replace("</", "<\\/"),
        '<script>window.DEFAULT_LANG="ko";window.DATA_BASE="../";</script>',
    ])
    kout = tpl.replace('<html lang="en">', '<html lang="ko">', 1).replace("<!--SEO_HEAD-->", khead).replace("<!--STATIC_LIST-->", "\n".join(kparts)).replace("<!--ABOUT-->", e(ABOUT_KO)).replace("<!--BY-->", BY_KO)
    os.makedirs(os.path.join(ROOT, "ko"), exist_ok=True)
    open(os.path.join(ROOT, "ko/index.html"), "w", encoding="utf-8").write(kout)
    open(os.path.join(ROOT, "sitemap.xml"), "w").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        "<url><loc>%s</loc><lastmod>%s</lastmod><changefreq>weekly</changefreq></url>"
        "<url><loc>%sko/</loc><lastmod>%s</lastmod><changefreq>weekly</changefreq></url>"
        "<url><loc>%skorea/</loc><lastmod>%s</lastmod><changefreq>weekly</changefreq></url></urlset>\n" % (SITE, updated, SITE, updated, SITE, updated))
    open(os.path.join(ROOT, "robots.txt"), "w").write("User-agent: *\nAllow: /\nSitemap: %ssitemap.xml\n" % SITE)
    print("built: %d exhibitions, %d venues, updated %s" % (n, len(venues), updated))


if __name__ == "__main__":
    main()
