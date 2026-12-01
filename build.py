#!/usr/bin/env python3
"""Build index.html, sitemap.xml and robots.txt for seoulart.jes-pr.com.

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
    desc = ("Seoul Art Map: %d exhibitions on view now at %d museums, galleries and nonprofit spaces in Seoul and "
            "Gyeonggi, mapped by neighborhood and updated weekly. Plan what to see on your art trip to Korea. By JESPR." % (n, len(venues)))
    title = "Seoul Art Map: What's On Now in Seoul Museums and Galleries"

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
        {"@type": "WebSite", "name": "Seoul Art Map", "url": SITE, "inLanguage": ["en", "ko"],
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
        '<meta name="twitter:card" content="summary">',
        '<meta name="last-modified" content="%s">' % updated,
        '<script type="application/ld+json">%s</script>' % json.dumps(ld, ensure_ascii=False).replace("</", "<\\/"),
    ])
    out = tpl.replace("<!--SEO_HEAD-->", head).replace("<!--STATIC_LIST-->", static_list)
    open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(out)
    open(os.path.join(ROOT, "sitemap.xml"), "w").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        "<url><loc>%s</loc><lastmod>%s</lastmod><changefreq>weekly</changefreq></url>"
        "<url><loc>%skorea/</loc><lastmod>%s</lastmod><changefreq>weekly</changefreq></url></urlset>\n" % (SITE, updated, SITE, updated))
    open(os.path.join(ROOT, "robots.txt"), "w").write("User-agent: *\nAllow: /\nSitemap: %ssitemap.xml\n" % SITE)
    print("built: %d exhibitions, %d venues, updated %s" % (n, len(venues), updated))


if __name__ == "__main__":
    main()
