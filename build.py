#!/usr/bin/env python3
"""Build index.html, ko/index.html, sitemap.xml and robots.txt for seoulart.jes-pr.com.

Reads template.html and data/exhibitions.json. Pre-renders the exhibition list
as plain HTML (so search engines can read it) and writes SEO metadata.
The page's script replaces the pre-rendered list with the interactive view.

Usage: python3 build.py   (run from the repository root)
Also builds korea/index.html and korea/ko/ from korea/template.html, and one page per
neighborhood in AREA_PAGES (hannam/, ko/hannam/ ...). Never edit generated files by hand.
"""
import datetime, hashlib, html, json, math, os, re, shutil, urllib.parse

SITE = "https://seoulart.jes-pr.com/"
INSTAGRAM = "https://www.instagram.com/seoulartonview/"  # set to the full profile URL once the account exists, e.g. https://www.instagram.com/seoulartonview/
ROOT = os.path.dirname(os.path.abspath(__file__))



def drop_excluded():
    """Records of venues listed in data/excluded.json are skipped, along with their pages."""
    codes = set(json.load(open(os.path.join(ROOT, "data/excluded.json"), encoding="utf-8"))["venues"])

    def out(x):
        for v in x["venue"].values():
            t = re.sub(r"\s+", "", v or "").lower()
            for i in range(len(t)):
                for j in range(i + 4, min(len(t), i + 20) + 1):
                    if hashlib.sha256(t[i:j].encode()).hexdigest()[:16] in codes:
                        return True
        return False

    paths = {k: os.path.join(ROOT, "data/%s.json" % k) for k in ("exhibitions", "archive", "blurbs")}
    d = {k: json.load(open(p, encoding="utf-8")) for k, p in paths.items()}
    vp = os.path.join(ROOT, "data/venues.json")
    v = json.load(open(vp, encoding="utf-8"))
    stay = [r for r in v["venues"] if not out({"venue": {"en": r["name"], "ko": r["ko"]}})]
    if len(stay) != len(v["venues"]):
        v["venues"] = stay
        json.dump(v, open(vp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    gone = {x["id"] for x in d["exhibitions"]["exhibitions"] if out(x)} | {k for k, a in d["archive"].items() if out(a["rec"])}
    if not gone:
        return
    d["exhibitions"]["exhibitions"] = [x for x in d["exhibitions"]["exhibitions"] if x["id"] not in gone]
    for i in gone:
        d["archive"].pop(i, None)
        d["blurbs"].pop(i, None)
        for folder in ("e", "ko/e"):
            shutil.rmtree(os.path.join(ROOT, folder, i), ignore_errors=True)
    for k, p in paths.items():
        json.dump(d[k], open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=k == "blurbs")
    print("excluded venues removed:", ", ".join(sorted(gone)))


def venue_key(x):
    return re.split(r"[,(\u00b7]", x["venue"]["en"])[0].strip()


def keep_venues(folder, indent):
    """A venue never drops off the map because its show ended: when nothing is on or announced,
    it stays as a "between shows" record. The record goes away once a show is there again."""
    p = os.path.join(ROOT, folder, "exhibitions.json")
    d = json.load(open(p, encoding="utf-8"))
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date().isoformat()
    xs, ids = d["exhibitions"], {x["id"] for x in d["exhibitions"]}
    live = {venue_key(x) for x in xs if not x.get("between") and x["end"] >= today}
    keep = [x for x in xs if not (x.get("between") and venue_key(x) in live)]
    have = live | {venue_key(x) for x in keep if x.get("between")}
    last = {}
    for x in keep:
        k = venue_key(x)
        if k not in have and (k not in last or x["end"] > last[k]["end"]):
            last[k] = x
    for k, x in last.items():
        i = x["id"].split("-")[0] + "-venue"
        while i in ids:
            i += "-b"
        ids.add(i)
        r = {"id": i, "between": True}
        r.update({f: x[f] for f in ("region", "type", "venue", "lat", "lng", "url", "appointment") if f in x})
        s, n = x.get("start"), x["end"]
        who = {}
        for L in ("en", "ko"):   # the artist, unless the title already says it or the field is only "Group exhibition"
            a, t = named(x, L), x["title"].get(L) or x["title"]["en"]
            who[L] = "" if not a or "참여" in a or a.split(",")[0].lower() in t.lower() else a
        same = s and s[:4] == n[:4]
        de = (fmt(s).rsplit(", ", 1)[0] if same else fmt(s)) + " \u2013 " + fmt(n) if s else "through " + fmt(n)
        dk = "%s\u2013%s" % (kdate(s), kdate(n)[5:] if same else kdate(n)) if s else "~" + kdate(n)
        r["note"] = {"en": "Last show: %s%s (%s)." % (who["en"] + ", " if who["en"] else "", x["title"]["en"].rstrip(","), de),
                     "ko": "직전 전시: %s<%s>(%s)" % (who["ko"] + " " if who["ko"] else "", x["title"].get("ko") or x["title"]["en"], dk)}
        keep.append(r)
    if folder == "data":   # the venue list: new venues join it, and a venue missing from the map comes back
        vp = os.path.join(ROOT, "data/venues.json")
        v = json.load(open(vp, encoding="utf-8"))
        listed = {r["name"]: r for r in v["venues"]}
        for x in keep:
            k = venue_key(x)
            if k not in listed or not listed[k]["record"]:
                r = listed.setdefault(k, {"name": k, "ko": short_venue(x, "ko"), "record": None, "sources": [x["url"]] if x.get("url") else [], "checked": None, "result": None})
                r["record"] = {f: x.get(f) for f in ("region", "type", "venue", "lat", "lng", "url")}
        on = {venue_key(x) for x in keep}
        for k, r in sorted(listed.items()):
            if k not in on and r["record"]:
                i = re.sub(r"[^a-z0-9]+", "", k.lower()) + "-venue"
                keep.append(dict({"id": i if i not in ids else i + "-b", "between": True}, **r["record"]))
                print("back on the map:", k)
        v["venues"] = sorted(listed.values(), key=lambda r: r["name"].lower())
        json.dump(v, open(vp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if keep != xs:
        d["exhibitions"] = keep
        json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=indent)
        if last:
            print(folder, "kept between shows:", ", ".join(sorted(last)))


def fix_pins():
    """Venue positions checked against real maps live in data/pins.json and win over
    whatever lat/lng a record carries. Add a venue there once its position is checked."""
    pins = json.load(open(os.path.join(ROOT, "data/pins.json"), encoding="utf-8"))
    new = set()
    for rel, ind in (("data/exhibitions.json", 1), ("korea/data/exhibitions.json", 2), ("data/routes.json", 2)):
        p = os.path.join(ROOT, rel)
        d = json.load(open(p, encoding="utf-8"))
        recs = d["exhibitions"] if "exhibitions" in d else [x for r in d["routes"] for x in r["stops"]]
        ch = False
        for x in recs:
            if x.get("lat") is None:
                continue
            hit = next((q for q in pins if q[0] in x["venue"]["en"]), None)
            if hit and (x["lat"], x["lng"]) != (hit[1], hit[2]):
                x["lat"], x["lng"] = hit[1], hit[2]
                ch = True
            elif not hit and (round(x["lat"], 3) == x["lat"] or round(x["lng"], 3) == x["lng"]):
                new.add(x["venue"]["en"])
        if ch:
            json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=ind)
    for v in sorted(new):
        print("check position (looks rounded):", v)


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
    known = {r["id"] for r in data["regions"]}
    wrong = [x["id"] for x in data["exhibitions"] if x["region"] not in known]
    if wrong:
        raise SystemExit("%s: unknown region in %s" % (folder, ", ".join(wrong)))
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
    "seocho": ("Seocho & Seoul Arts Center", "서초·예술의전당"),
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


def static_list(regions, shows, L, link=None, ep=None):
    """The exhibition list as plain HTML, so that search engines read it without scripts."""
    parts = []
    for r in sorted(regions, key=lambda r: (r["id"] == "onrequest", r[L].lower())):   # A to Z, 가나다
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
            if ep and x["id"] in ep:
                title = '<a href="%s">%s</a>' % (SITE + ("ko/" if L == "ko" else "") + "e/" + ep[x["id"]] + "/", title)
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


# ---- One page per exhibition: /e/<slug>/ and /ko/e/<slug>/. Records are kept in
# data/archive.json, so a page stays up (marked as ended) after the show leaves the map.
DAYS = {"en": ["Sundays", "Mondays", "Tuesdays", "Wednesdays", "Thursdays", "Fridays", "Saturdays"], "ko": list("일월화수목금토")}


def ep_js(ep, shows):
    return "window.EP=%s;" % js({x["id"]: ep[x["id"]] for x in shows if x["id"] in ep})


def named(x, L):
    """The artist names, or None when the field only says what kind of show it is."""
    a = (x.get("artists") or {}).get(L)
    if not a or re.search(r"exhibition|artists|artisans|architects|collection|단체전|소장품|자료전|작가 \d+명", a, re.I):
        return None
    return a


def short_venue(x, L):
    return re.split(r"[(,]", x["venue"].get(L) or x["venue"]["en"])[0].strip()


def naver_url(x, over):
    v = x["venue"].get("ko") or x["venue"]["en"]
    q = over.get(v)
    if not q:
        par = re.search(r"\(([^)]*)\)", v)
        ad = re.search(r"[가-힣]+\d*(?:로|길)(?:\d+[가-힣]*길)?\s?\d+(?:-\d+)?", par.group(1)) if par else None
        q = ad.group(0) if ad else re.sub(r"·.*$", "", re.sub(r"\s(?:특별전시실|제\s?\d|\d|스페이스 \d|야외|아우돌프|한옥|K1).*$", "", re.sub(r"\(.*$", "", v).split(",")[0])).strip()
    return "https://map.naver.com/p/search/" + urllib.parse.quote(q)


def meters(a, b):
    p = math.pi / 180
    h = math.sin((b["lat"] - a["lat"]) * p / 2) ** 2 + math.cos(a["lat"] * p) * math.cos(b["lat"] * p) * math.sin((b["lng"] - a["lng"]) * p / 2) ** 2
    return 12742000 * math.asin(math.sqrt(h))


def exhibition_pages(urls):
    path = os.path.join(ROOT, "data/archive.json")
    arc = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    seoul = json.load(open(os.path.join(ROOT, "data/exhibitions.json"), encoding="utf-8"))
    korea = json.load(open(os.path.join(ROOT, "korea/data/exhibitions.json"), encoding="utf-8"))
    updated = max(seoul.get("updated") or "", korea.get("updated") or "")
    today = datetime.date.fromisoformat(updated)
    tpl = open(os.path.join(ROOT, "template.html"), encoding="utf-8").read()
    over = json.loads(re.search(r"var NAVER = (\{.*?\});", tpl).group(1))
    root_css = re.search(r"<style>\s*(:root \{.*?)\* \{ box-sizing", tpl, re.S).group(1)
    stats = tpl[tpl.index("<script>(function(){try{var m="):tpl.index("<!--SEO_HEAD-->")]
    hours = {v["venue"]: v["closed"] for v in json.load(open(os.path.join(ROOT, "data/hours.json"), encoding="utf-8"))["venues"]}
    rn = {("seoul", r["id"]): r for r in seoul["regions"]}
    rn.update({("korea", r["id"]): r for r in korea["regions"]})

    ep, now = {}, []
    same = {}
    for m, d in (("seoul", seoul), ("korea", korea)):
        for x in d["exhibitions"]:
            if x.get("between") or not x.get("title") or not x.get("end"):
                continue
            key = (x["title"].get("ko") or x["title"]["en"], x["end"])
            if m == "korea" and key in same:   # on both maps: one page, under the Seoul record
                ep[x["id"]] = same[key]
                continue
            same[key] = ep[x["id"]] = slug = x["id"]
            old = arc.get(slug, {})
            rec = {k: v for k, v in x.items()}
            arc[slug] = {"map": m, "mod": old["mod"] if old.get("rec") == rec else updated, "rec": rec}
            if datetime.date.fromisoformat(x["end"]) >= today:
                now.append((slug, x))
    json.dump(arc, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for slug, a in arc.items():
        x, m = a["rec"], a["map"]
        alts = {"en": SITE + "e/" + slug + "/", "ko": SITE + "ko/e/" + slug + "/"}
        end = datetime.date.fromisoformat(x["end"])
        over_ = end < today
        near = []
        if x.get("lat") is not None:
            near = sorted(((meters(x, y), s, y) for s, y in now if s != slug and y.get("lat") is not None and meters(x, y) < 5000), key=lambda t: t[0])[:5]
        reg = rn.get((m, x["region"]), {"en": "Korea", "ko": "전국"})
        img = SITE + ("korea/og.png" if m == "korea" else "og.png")
        for L in ("en", "ko"):
            ko = L == "ko"
            pre = SITE + ("ko/" if ko else "")
            t = x["title"].get(L) or x["title"].get("en") or x["title"].get("ko")
            who, ve = named(x, L), short_venue(x, L)
            lead = who if who and len(who) <= 40 and who.count(",") < 2 and not re.search(r"others|\(| 외$", who) and who.lower() not in t.lower() else None
            if ko:
                title = "%s<%s> | %s, %s까지" % (lead + " " if lead else "", t, ve, kdate(x["end"]))
                dates = "%s–%s" % (kdate(x["start"]), kdate(x["end"])) if x.get("start") else "%s까지" % kdate(x["end"])
            else:
                city = "" if m == "korea" or "Seoul" in ve else ", Seoul" if x["region"] not in ("gwacheon", "southgg") else ""
                title = "%s%s at %s%s" % (lead + ": " if lead else "", t, ve, city)
                if len(title) < 55:
                    title += ", through " + fmt(x["end"])
                dates = "%s to %s" % (fmt(x["start"]), fmt(x["end"])) if x.get("start") else "Through %s" % fmt(x["end"])
            bl = (x.get("blurb") or {}).get(L) or ""
            desc = ("%s %s, %s." % (bl, ve, dates)).strip()
            ev = item_list("", [x], L, updated, img, lambda y: reg["en"] if m == "korea" else "Gyeonggi" if y["region"] in ("gwacheon", "southgg") else "Seoul")["itemListElement"][0]["item"]
            ev["url"] = alts[L]
            if x.get("url"):
                ev["sameAs"] = x["url"]
            if who and len(who) < 60 and not re.search(r"and others| 외", who):
                ev["performer"] = [{"@type": "Person", "name": n.strip()} for n in who.split(",")]
            area = pre + x["region"] + "/" if m == "seoul" and x["region"] in AREA_PAGES else pre if m == "seoul" else SITE + "korea/" + ("ko/" if ko else "")
            home = ("서울 전시 지도" if ko else "Seoul Art On View") if m == "seoul" else ("전국 국공립 미술관 지도" if ko else "Korea Public Museum Map")
            homeurl = pre if m == "seoul" else area
            graph = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": home, "item": homeurl},
                {"@type": "ListItem", "position": 2, "name": t, "item": alts[L]}]}, ev]
            rows = [("기간" if ko else "Dates", e(dates)), ("장소" if ko else "Venue", e(x["venue"].get(L) or x["venue"]["en"]) + ("" if ko or not x["venue"].get("ko") else ' <span class="k">%s</span>' % e(x["venue"]["ko"])))]
            if hours.get(x["venue"]["en"]):
                c = [DAYS[L][i] for i in hours[x["venue"]["en"]]]
                rows.append(("휴관일" if ko else "Closed", "매주 " + "·".join(c) + "요일" if ko else " and ".join(c)))
            rows.append(("권역" if ko else "Area", '<a href="%s">%s</a>' % (area, e(reg[L]))))
            btn = ""
            if x.get("lat") is not None:
                btn += '<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(naver_url(x, over)), "네이버 지도" if ko else "Naver Map")
                btn += '<a href="https://www.google.com/maps/dir/?api=1&amp;travelmode=transit&amp;destination=%s" target="_blank" rel="noopener">%s</a>' % (urllib.parse.quote(x["venue"].get(L) or x["venue"]["en"]), "구글 지도" if ko else "Google Maps")
            if x.get("url"):
                btn += '<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(x["url"]), "공식 사이트" if ko else "Official site")
            nl = "".join('<li><a href="%se/%s/">%s</a><span>%s · %s</span></li>' % (
                pre, s, ("&lt;%s&gt;" % e(y["title"].get("ko") or y["title"]["en"])) if ko else "<i>%s</i>" % e(y["title"]["en"]),
                e(short_venue(y, L)), ("%s까지" % kdate(y["end"])) if ko else "through " + fmt(y["end"])) for _, s, y in near)
            tk = x["title"].get("ko")
            h1 = "&lt;%s&gt;" % e(t) if ko else "<i>%s</i>" % e(t) + (' <span class="k">&lt;%s&gt;</span>' % e(tk) if tk and tk != t else "")
            ended = ("이 전시는 끝났습니다." if ko else "This exhibition has ended.")
            note = "%s%s" % ("일정은 바뀔 수 있으니 방문 전 확인하세요." if ko else "Dates may change. Please confirm with the venue before your visit.", "" if ko or not x.get("unofficialEn") else " English title: unofficial translation.")
            body = """<!DOCTYPE html>
<html lang="%s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
%s%s
<style>
%s* { box-sizing: border-box; }
body { margin: 0; background: var(--paper); color: var(--ink); font-family: var(--body); font-size: 16px; line-height: 1.55; }
html[lang="ko"] body { word-break: keep-all; }
a { color: inherit; text-underline-offset: 4px; text-decoration-thickness: 1px; }
.w { max-width: 720px; margin: 0 auto; padding: 0 20px; }
header.w { display: flex; justify-content: space-between; align-items: center; gap: 16px; padding-top: 22px; padding-bottom: 22px; }
header .home { font-weight: 600; font-size: 18px; text-decoration: none; }
header .lang { font-size: 14px; text-decoration: none; border: 1px solid var(--ink); border-radius: 999px; padding: 4px 14px; }
h1 { font-weight: 400; font-size: clamp(30px, 6vw, 46px); line-height: 1.15; letter-spacing: -0.01em; margin: 26px 0 10px; text-wrap: balance; overflow-wrap: anywhere; }
h1 .k { display: block; font-size: 0.5em; line-height: 1.4; letter-spacing: 0; margin-top: 8px; font-style: normal; }
.k { color: var(--muted); }
.who { font-size: 19px; margin: 0; }
.st { display: inline-block; background: #f4ff1a; color: #0d0d0f; border-radius: 999px; padding: 3px 12px; font-size: 14px; font-weight: 600; margin: 18px 0 0; }
.st:empty { display: none; }
.bl { font-size: 19px; line-height: 1.6; margin: 26px 0; }
dl { display: grid; grid-template-columns: minmax(64px, auto) 1fr; gap: 10px 24px; margin: 26px 0; padding: 18px 0; border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); }
dt { color: var(--muted); } dd { margin: 0; }
.go { display: flex; flex-wrap: wrap; gap: 10px; }
.go a { text-decoration: none; border: 1px solid var(--ink); border-radius: 999px; padding: 9px 18px; font-size: 15px; background: var(--card); }
.go a:first-child { background: var(--ink); color: var(--paper); }
h2 { font-weight: 600; font-size: 18px; margin: 44px 0 6px; }
ul { list-style: none; margin: 0; padding: 0; } li { padding: 12px 0; border-bottom: 1px solid var(--line); }
li a { text-decoration: none; font-size: 17px; } li a:hover { text-decoration: underline; } li span { display: block; color: var(--muted); font-size: 14px; }
.all { margin: 22px 0 0; }
footer.w { color: var(--muted); font-size: 13.5px; padding-top: 40px; padding-bottom: 40px; } footer p { margin: 4px 0; }
</style>
</head>
<body>
<header class="w"><a class="home" href="%s">%s</a><a class="lang" href="%s" hreflang="%s">%s</a></header>
<main class="w">
<h1>%s</h1>
%s<p class="st" id="st" data-s="%s" data-e="%s">%s</p>
%s<dl>%s</dl>
<div class="go">%s</div>
%s<p class="all"><a href="%s">%s</a></p>
</main>
<footer class="w"><p>%s</p><p>%s: <a href="mailto:info@jes-pr.com">info@jes-pr.com</a></p><p>%s</p></footer>
<script>
(function () {
  var p = document.getElementById("st"), n = new Date(), t = Date.UTC(n.getFullYear(), n.getMonth(), n.getDate());
  function d(k) { var v = p.getAttribute(k); return v ? Math.round((Date.parse(v) - t) / 864e5) : null; }
  var s = d("data-s"), e = d("data-e"), ko = document.documentElement.lang === "ko";
  p.textContent = e < 0 ? "%s" : s > 0 ? (ko ? s + "일 뒤 개막" : "Opens in " + s + (s === 1 ? " day" : " days")) : e === 0 ? (ko ? "오늘까지" : "Last day") : e <= 14 ? (ko ? e + "일 남음" : e + (e === 1 ? " day left" : " days left")) : (ko ? "전시 중" : "On view");
})();
</script>
</body>
</html>
""" % (L, stats, head(L, alts[L], alts, title, desc, home, img, updated, graph, "").replace("\n<script></script>", ""), root_css,
                homeurl, home, alts["en" if ko else "ko"], "en" if ko else "ko", "EN" if ko else "국문",
                h1, '<p class="who">%s</p>\n' % e(x["artists"][L]) if (x.get("artists") or {}).get(L) and x["artists"][L].lower() != t.lower() else "",
                x.get("start") or "", x["end"], ended if over_ else "",
                '<p class="bl">%s</p>\n' % e(bl) if bl else "",
                "".join("<dt>%s</dt><dd>%s</dd>" % r for r in rows), btn,
                "<h2>%s</h2><ul>%s</ul>\n" % ("가까운 전시" if ko else "Nearby exhibitions", nl) if nl else "",
                area, ("%s 전시 모두 보기" % e(reg[L])) if ko else "See everything on view in %s" % e(reg[L]) if m == "seoul" else "See the full map",
                note, "전시 등록·수정" if ko else "Add or update a listing", by(L, "exhibition_page"), ended)
            write(("ko/" if ko else "") + "e/" + slug + "/index.html", body)
            urls.append((alts[L], a["mod"], alts))
    return ep


def main():
    drop_excluded()
    keep_venues("data", 1)
    keep_venues("korea/data", 2)
    keep_blurbs("data", 1)
    keep_blurbs("korea/data", 2)
    urls = []
    ep = exhibition_pages(urls)

    # ---- Seoul map: / and /ko/
    fix_pins()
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
    areas = "window.AREA_PAGES=%s;" % js(list(AREA_PAGES)) + ep_js(ep, shows)
    pg = "window.PAGE=%s;" % js({L: {"title": v["title"], "sub": v["sub"]} for L, v in info.items()})
    for L, base, path in (("en", "", "index.html"), ("ko", "../", "ko/index.html")):
        v = info[L]
        script = pg + areas + ('window.DEFAULT_LANG="ko";window.DATA_BASE="../";' if L == "ko" else "")
        graph = [website, ORG, item_list("서울·경기 전시" if L == "ko" else "Exhibitions on view in Seoul and Gyeonggi", shows, L, updated, img, city)]
        write(path, page(tpl, L, head(L, alts[L], alts, v["title"], v["desc"], "Seoul Art On View", img, updated, graph, script),
                         static_list(regions, shows, L, base + ("ko/" if L == "ko" else ""), ep), "Seoul Art On View", v["sub"], by(L, "seoul_map")))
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
                       static_list(regions, items, L, None, ep), home, v["sub"], by(L, "seoul_map")))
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
        script = pg + ep_js(ep, kshows) + ('window.DEFAULT_LANG="ko";window.DATA_BASE="../";' if L == "ko" else "")
        graph = [{"@type": "WebSite", "@id": SITE + "korea/#website", "name": "Korea Public Museum Map", "alternateName": "전국 국공립 미술관 지도",
                  "url": SITE + "korea/", "inLanguage": ["en", "ko"], "publisher": {"@id": "https://jes-pr.com/#org"}}, ORG,
                 item_list(v["h1"], kshows, L, kupd, kimg, lambda x: rname.get(x["region"], "Korea"))]
        write(path, page(ktpl, L, head(L, alts[L], alts, v["title"], v["desc"], "Korea Public Museum Map by JESPR", kimg, kupd, graph, script),
                         static_list(kdata["regions"], kshows, L, None, ep), v["h1"], v["sub"], by(L, "korea_map")))
        urls.append((alts[L], kupd, alts))

    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "".join(
        '<url><loc>%s</loc><lastmod>%s</lastmod>%s</url>\n' % (u, d, "".join('<xhtml:link rel="alternate" hreflang="%s" href="%s"/>' % (k, a[k]) for k in ("en", "ko")))
        for u, d, a in urls) + "</urlset>\n")
    write("robots.txt", "User-agent: *\nAllow: /\nSitemap: %ssitemap.xml\n" % SITE)
    print("built: %d exhibitions, %d pages, updated %s" % (n, len(urls), updated))


if __name__ == "__main__":
    main()
