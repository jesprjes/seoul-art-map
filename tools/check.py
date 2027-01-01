#!/usr/bin/env python3
"""Upkeep helper for the Seoul map. Run from the repository root.

  python3 tools/check.py due [N]              the next N venues to check (default 45), most urgent first
  python3 tools/check.py done NAME RESULT     record a check; RESULT is show, none or unreachable
  python3 tools/check.py source NAME URL      put a working program page first in a venue's sources
  python3 tools/check.py audit                test the data and the built pages; exit code 1 on errors
"""
import datetime, json, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date()
T = today.isoformat()


def load(p): return json.load(open(os.path.join(ROOT, p), encoding="utf-8"))
def save(p, d): json.dump(d, open(os.path.join(ROOT, p), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
def key(x): return re.split(r"[,(\u00b7]", x["venue"]["en"])[0].strip()
def days(s): return (datetime.date.fromisoformat(s) - today).days


def state():
    shows = {}
    for x in load("data/exhibitions.json")["exhibitions"]:
        if not x.get("between") and x["end"] >= T:
            shows.setdefault(key(x), []).append(x)
    return shows


def due(n):
    shows, rows = state(), []
    for v in load("data/venues.json")["venues"]:
        age = (today - datetime.date.fromisoformat(v["checked"])).days if v["checked"] else 999
        if age < 4:      # already done in this week's round
            continue
        last = max((x["end"] for x in shows.get(v["name"], [])), default=None)
        left = days(last) if last else None
        if not v["record"]: why, rank = "not on the map yet: confirm its address", 0
        elif last is None: why, rank = "nothing on", 1
        elif left <= 14: why, rank = "last show ends in %d days" % left, 2
        else: why, rank = "on until " + last, 3
        if rank == 3 and age < 25:   # a long show needs only a monthly look
            continue
        rows.append((rank if age < 21 else min(rank, 1), -age, v["name"], v, why))
    rows.sort(key=lambda r: r[:3])
    print("%d venues due, showing %d" % (len(rows), min(n, len(rows))))
    print("Search for each venue first and open only links that the search returned; opening an address from this list directly can stop the run to ask for permission.")
    for _, _, name, v, why in rows[:n]:
        print("- %s / %s | %s | last check %s %s | %s" % (name, v["ko"], why, v["checked"] or "never", v["result"] or "", " ".join(v["sources"]) or "no page known"))


def find(d, name):
    hit = [v for v in d["venues"] if name.lower() in (v["name"].lower(), v["ko"].lower())]
    if not hit:
        raise SystemExit("no such venue: " + name)
    return hit[0]


def audit():
    err, warn = [], []
    for folder in ("data", "korea/data"):
        d = load(folder + "/exhibitions.json")
        regions, ids, seen = {r["id"] for r in d["regions"]}, set(), {}
        for x in d["exhibitions"]:
            i = folder + ":" + x.get("id", "?")
            if x["id"] in ids: err.append(i + " duplicate id")
            ids.add(x["id"])
            if x["region"] not in regions: err.append(i + " unknown region")
            if not (x["venue"].get("en") and x["venue"].get("ko")): err.append(i + " venue name missing in one language")
            if "\u2014" in json.dumps(x, ensure_ascii=False): err.append(i + " has an em dash")
            if "flag" in x: err.append(i + " has a flag field")
            if x.get("lat") is not None and not (33 < x["lat"] < 39 and 124 < x["lng"] < 132): err.append(i + " position is not in Korea")
            if x.get("between"): continue
            try:
                e = datetime.date.fromisoformat(x["end"])
                if x.get("start") and datetime.date.fromisoformat(x["start"]) > e: err.append(i + " ends before it starts")
            except Exception:
                err.append(i + " bad date"); continue
            if not x["title"].get("en") or not x["title"].get("ko"): err.append(i + " title missing in one language")
            t = (key(x), x["title"]["en"].lower())
            if t in seen and x["end"] >= T: err.append(i + " same show as " + seen[t])
            seen[t] = x["id"]
            if x["end"] >= T and not x.get("blurb"): warn.append(i + " no description")
            if x["end"] >= T and folder == "data" and not x.get("url"): warn.append(i + " no link")
    shows = {key(x) for x in load("data/exhibitions.json")["exhibitions"]}
    for v in load("data/venues.json")["venues"]:
        if v["record"] and v["name"] not in shows: err.append(v["name"] + " is on the venue list but not on the map")
        if v["record"] and (not v["checked"] or (today - datetime.date.fromisoformat(v["checked"])).days > 35): warn.append(v["name"] + " not checked for over a month")
    # Venues never leave the map or the venue list, and the out-of-scope list never changes, unless the owner asked for it.
    if os.environ.get("OWNER_APPROVED") != "1":
        def before(p): return json.loads(subprocess.check_output(["git", "-C", ROOT, "show", "origin/main:" + p]))
        for p in ("data/exhibitions.json", "korea/data/exhibitions.json"):
            now = {key(x) for x in load(p)["exhibitions"]}
            for k in sorted({key(x) for x in before(p)["exhibitions"]} - now): err.append(k + " was removed from " + p + ": put it back")
        for k in sorted({v["name"] for v in before("data/venues.json")["venues"]} - {v["name"] for v in load("data/venues.json")["venues"]}): err.append(k + " was removed from data/venues.json: put it back")
        if before("data/excluded.json") != load("data/excluded.json"): err.append("data/excluded.json was changed: restore it")
    upd = load("data/exhibitions.json")["updated"]
    for p in ("index.html", "ko/index.html", "korea/index.html", "korea/ko/index.html", "sitemap.xml"):
        if not os.path.exists(os.path.join(ROOT, p)): err.append(p + " missing")
    if upd not in open(os.path.join(ROOT, "index.html"), encoding="utf-8").read(): err.append("index.html is older than the data: run build.py")
    print("errors: %d" % len(err)); [print("  E", x) for x in err]
    print("warnings: %d" % len(warn)); [print("  W", x) for x in warn[:60]]
    sys.exit(1 if err else 0)


a = sys.argv[1:] or ["audit"]
if a[0] == "due": due(int(a[1]) if len(a) > 1 else 45)
elif a[0] == "done":
    if a[2] not in ("show", "none", "unreachable"): raise SystemExit("RESULT must be show, none or unreachable")
    d = load("data/venues.json"); v = find(d, a[1]); v["checked"], v["result"] = T, a[2]; save("data/venues.json", d)
elif a[0] == "source":
    d = load("data/venues.json"); v = find(d, a[1]); v["sources"] = ([a[2]] + [u for u in v["sources"] if u != a[2]])[:3]; save("data/venues.json", d)
else: audit()
