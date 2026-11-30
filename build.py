#!/usr/bin/env python3
"""Szakács könyv builder.

Downloads the recipes of the Hungarian Wikibooks cookbook (hu.wikibooks.org, pages
"Szakácskönyv/...", licence CC BY-SA), converts them to the app format and writes dist/.

  python build.py                 live build (needs internet)
  python build.py --from-file F   re-parse pages saved as JSON [[title, text], ...]
  python build.py --selftest      run the parser self-test only
"""
import json, pathlib, random, re, sys, time, unicodedata, urllib.parse, urllib.request
from collections import Counter

API = "https://hu.wikibooks.org/w/api.php"
UA = "CookbookHungarian/1.1 (https://github.com/muzsielod/CookbookHungarian; contact: https://github.com/muzsielod)"
PREFIX = "Szakácskönyv/"
OUT = pathlib.Path("dist")


def nz(s):
    """ASCII-fold + lowercase, used for all keyword matching."""
    return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()


# ---------------------------------------------------------------- download
def api(params):
    """Call the Wikimedia API politely, identifying this app and respecting rate limits."""
    q = urllib.parse.urlencode(dict(params, format="json", formatversion="2", maxlag="5"))
    attempts = 7
    for attempt in range(attempts):
        retry_after = None
        try:
            req = urllib.request.Request(
                API + "?" + q,
                headers={"User-Agent": UA, "Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=60) as response:
                d = json.load(response)
                headers = response.headers
            if "error" not in d:
                return d

            error = d["error"]
            if error.get("code") not in {"maxlag", "ratelimited", "readonly"}:
                sys.exit(f"Wikimedia API error: {error}")
            retry_after = headers.get("Retry-After")
            if error.get("code") == "maxlag" and error.get("lag") is not None:
                retry_after = max(float(retry_after or 0), float(error["lag"]) + 1)
            reason = error
        except urllib.error.HTTPError as exc:
            if exc.code not in {429, 502, 503, 504}:
                sys.exit(f"Wikimedia HTTP error {exc.code}: {exc.reason}")
            retry_after = exc.headers.get("Retry-After")
            reason = f"HTTP {exc.code}: {exc.reason}"
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            reason = str(exc)

        if attempt == attempts - 1:
            break

        # Wikimedia asks clients to wait at least five seconds when Retry-After
        # is absent, and to use exponential backoff for repeated failures.
        fallback = min(300, max(5, 5 * (2 ** attempt)))
        delay = fallback
        if retry_after:
            try:
                delay = max(fallback, float(retry_after))
            except (TypeError, ValueError):
                try:
                    from email.utils import parsedate_to_datetime
                    delay = max(fallback, parsedate_to_datetime(retry_after).timestamp() - time.time())
                except (TypeError, ValueError, OverflowError):
                    delay = fallback
        delay = max(5, delay)
        print(
            f"Wikimedia API request failed ({reason}); retrying in {delay:.0f}s "
            f"({attempt + 1}/{attempts - 1})",
            file=sys.stderr,
        )
        time.sleep(delay)

    sys.exit(f"Wikimedia API request failed after {attempts} attempts: {reason}")


def fetch_pages():
    p = dict(action="query", generator="allpages", gapprefix=PREFIX, gapnamespace=0, gaplimit=50,
             prop="revisions", rvprop="content", rvslots="main")
    while True:
        d = api(p)
        for pg in d.get("query", {}).get("pages", []):
            rv = pg.get("revisions")
            if rv:
                yield pg["title"], rv[0]["slots"]["main"]["content"]
        if "continue" not in d:
            return
        p.update(d["continue"])
        time.sleep(0.5)


# ------------------------------------------------------------------ parser
def strip_templates(s):
    """Remove {{...}} (nested) and return (text, [template bodies])."""
    out, tpl, buf, depth, i = [], [], [], 0, 0
    while i < len(s):
        two = s[i:i + 2]
        if two == "{{":
            depth += 1
            i += 2
            if depth > 1:
                buf.append("{{")
        elif two == "}}" and depth:
            depth -= 1
            i += 2
            if depth:
                buf.append("}}")
            else:
                tpl.append("".join(buf))
                buf = []
        else:
            (buf if depth else out).append(s[i])
            i += 1
    return "".join(out), tpl


def clean(t):
    t = re.sub(r"\[\[(?:Fájl|Kép|File|Image|Kategória|Category):.*?\]\]", "", t, flags=re.I)
    t = re.sub(r"\[\[[^\]|]*\|([^\]]*)\]\]", r"\1", t)
    t = re.sub(r"\[\[([^\]]*)\]\]", r"\1", t)
    t = re.sub(r"\[https?://\S+\s+([^\]]*)\]|\[https?://\S+\]", lambda m: m.group(1) or "", t)
    t = re.sub(r"<br\s*/?>", " ", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"'{2,}", "", t)
    t = t.replace("&nbsp;", " ").replace("&amp;", "&").replace("|", "/").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"\s+", " ", t).strip()


LAB = {
    "ing": ["hozzavalok", "hozzavalo", "alapanyagok", "anyagok", "osszetevok", "szukseges anyagok",
            "szukseges hozzavalok"],
    "stp": ["elkeszites", "elkeszitese", "elkeszitesi mod", "elkeszites modja", "az elkeszites modja",
            "a keszites modja", "keszites", "keszitese", "eljaras", "elokeszites", "elokeszitese",
            "teendok", "az elkeszites"],
    "not": ["megjegyzes", "megjegyzesek", "tipp", "tippek", "tanacs", "javaslat", "valtozat", "valtozatok"],
    "skp": ["forras", "forrasok", "kapcsolodo", "lasd meg", "kulso hivatkozasok", "jegyzetek", "hivatkozasok"],
}


def kind(h, colon):
    """Is this text a section label (ingredients / steps / notes / skip)?"""
    h = re.sub(r"\(.*?\)", "", nz(h)).strip(" .:-*")
    h = re.sub(r"\s+\d+.*$", "", h)  # "hozzavalok 4 szemelyre"
    for k, names in LAB.items():
        for n in names:
            if h == n or (colon and h.startswith(n + " ")):
                return k
    return None


def parse_page(title, text):
    text = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref.*?</ref>|<gallery.*?</gallery>|\{\|.*?\|\}", "", text,
                  flags=re.S | re.I)
    text, tpls = strip_templates(text)
    cats = [clean(c) for c in re.findall(r"\[\[(?:Kategória|Category):([^\]|]+)", text, flags=re.I)]
    src = ""
    for t in tpls:
        if nz(t).startswith("forras"):
            src = ", ".join(x.strip() for x in t.split("|")[1:] if x.strip())
    parts = title.split("/")
    out, cur, mode, last = [], None, None, parts[-1].replace("_", " ")

    def new():
        return {"n": last, "i": [], "m": [], "z": [], "u": title, "f": clean(src), "g": cats,
                "p": " ".join(parts[1:-1])}

    def close():
        nonlocal cur
        if cur and len(cur["i"]) >= 2 and sum(map(len, cur["m"])) >= 20:
            out.append(cur)
        cur = None

    def add(m, s, inline=False):
        if m == "ing":
            for p in (re.split(r"\s*;\s*|,\s+(?![^()]*\))", s) if inline else [s]):
                p = clean(re.sub(r"^[*#:;\-–\s]+", "", p))
                if len(p) > 1:
                    cur["i"].append(p)
        elif m == "stp":
            p = clean(re.sub(r"^[*#:;\s]+|^\d+[.)]\s*", "", s))
            if p:
                cur["m"].append(p)
        elif m == "not":
            p = clean(re.sub(r"^[*#:;\s]+", "", s))
            if p:
                cur["z"].append(p)

    for raw in text.split("\n"):
        line = raw.strip()
        if not line or line.startswith("__") or re.match(r"\[\[(?:Fájl|Kép|File|Image|Kategória|Category):",
                                                          line, re.I):
            continue
        mh = re.match(r"^(={1,6})\s*(.*?)\s*\1$", line)
        if mh:
            h = clean(mh.group(2))
            k = kind(h, False)
            if k:
                if k == "ing" and cur and cur["i"] and cur["m"]:
                    close()
                if cur is None:
                    cur = new()
                mode = k
            else:
                close()
                mode = None
                if h:
                    last = h
            continue
        head, sep, rest = clean(re.sub(r"^[*#:;\s]+", "", line)).partition(":")
        k = kind(head, bool(sep)) if len(head) <= 50 else None
        if k:
            if k == "ing" and cur and cur["i"] and cur["m"]:
                close()
            if cur is None:
                cur = new()
            mode = k
            if rest.strip():
                add(mode, rest.strip(), True)
        elif cur is not None and mode in ("ing", "stp", "not"):
            add(mode, line)
    close()
    return out


def chunk_text(steps):
    if len(steps) == 1 and len(steps[0]) > 350:
        out, c = [], ""
        for s in re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÖŐÚÜŰ0-9])", steps[0]):
            if c and len(c) + len(s) > 260:
                out.append(c)
                c = s
            else:
                c = (c + " " + s).strip()
        return out + ([c] if c else [])
    return steps


# ---------------------------------------------------- automatic classification
TYPES = [
    ("egyeb", r"\bital|likor|szirup|lekvar|dzsem|savanyusag|\becet|\bszosz|martas|ontet|fuszerkever|"
              r"tartositas|befott|alaple|\bkenyer"),
    ("des", r"desszert|sutemeny|torta|\bsuti|fagylalt|puding|palacsinta|\bfank|kalacs|retes|piskota|"
            r"kompot|mousse|tiramisu|keksz|muffin|\bedes"),
    ("elo", r"eloetel|kanape|korcsolya|martogatos|izesitett vaj|szendvics|pastetom|kocsonya|salata|"
            r"toltott tojas"),
]


def rtype(title, path):
    T, P = nz(title), nz(path)
    if re.search(r"leves|halaszle", T) or re.search(r"leves|halaszle", P):
        return "leves"
    for s in (P, T):
        for t, rx in TYPES:
            if re.search(rx, s):
                return t
    return "fo"


CAT = [
    ("hal", r"\bhal(?:\b|f|ak|sz|h|k)|ponty|lazac|tonhal|harcsa|csuka|sullo|pisztrang|\bbusa|hering|szardin|"
            r"szardell|makrela|tokehal|\bfogas|keszeg|\bcompo|angolna|kaviar|halaszle|\brak\b|\brakok\b|"
            r"garnela|languszta|homar|rakfarok|kagylo|tintahal|polip|kalmar|osztriga"),
    ("csirke", r"csirke|\btyuk|csibe"),
    ("szarnyas", r"\bkacsa|\bliba|libamaj|\bpulyka|galamb|gyongyos"),
    ("borju", r"borju"),
    ("marha", r"marha|\bbeef\b|rostelyos|belszin|hatszin|\bszegy|labszar"),
    ("vad", r"vaddiszno|vadhus|vadkacsa|szarvas(?!gomba)|\bnyul|\boz(?:hus|gerinc|comb)?\b|facan|fogoly|"
            r"barany|birka|\buru|kecske"),
    ("sertes", r"sertes|diszno|szalonna|kolbasz|sonka|csulok|\btarja|\bkaraj|oldalas|bacon|virsli|szalami|"
               r"hurka|\bpacal|kocsonya"),
]
NONVEG = r"\bzsir\b|disznozsir|libazsir|kacsazsir|\bhus\b|\bhusa|\bhusos|\bdarald? ?hus|\bcsont|\bspek"
GF = (r"(?:kukorica|rizs|burgonya|mandula|hajdina|csicseri|kokusz|tapioka|gesztenye|szoja|kolesz|amarant|"
      r"glutenmentes ?\w*?)\s?liszt\w*")
PLANT = r"(?:kokusz|mandula|szoja|rizs|zab|mogyoro|kakao|shea|kesudio)\s?(?:tej|vaj|sajt|joghurt|tejszin)\w*"
ALG = [
    ("Glutén", r"liszt|zsemle|morzsa|kenyer|kifli|kalacs|brios|teszta|metelt|spagetti|makaroni|nokedli|"
               r"galuska|csipetke|tarhonya|kuszkusz|bulgur|\bdara\b|buzadara|\bbuza|\barpa|\brozs|\bzab|"
               r"piskota|keksz|ostya|rantas|\bsor\b|szojaszosz|pirito|bagett|tortilla|pizza|retes|lasagn|"
               r"penne|fusilli|derelye|gnocchi|seitan|panir"),
    ("Rákfélék", r"\brak\b|\brakok\b|garnela|languszta|homar|rakfarok|scampi"),
    ("Tojás", r"tojas|majonez|habcsok"),
    ("Hal", r"\bhal(?:\b|f|ak|sz|h|k)|ponty|lazac|tonhal|harcsa|csuka|sullo|pisztrang|\bbusa|hering|szardin|"
            r"szardell|makrela|tokehal|\bfogas|keszeg|\bcompo|angolna|kaviar|halaszle|halszosz"),
    ("Földimogyoró", r"foldimogyoro|arasid|mogyorovaj"),
    ("Szója", r"\bszoja|tofu|tempeh|\bmiso|edamame"),
    ("Tej", r"\btej|tejfol|tejszin|\bvaj|turo\b|\bsajt|joghurt|kefir|\biro\b|parmezan|mozzarell|gorgonzol|"
            r"emental|trappista|camembert|mascarpone|ricott|kremsajt|edami|\bfeta\b"),
    ("Diófélék", r"\bdio|\bmandula|kesudio|pekan|pisztacia|makadamia|brazil|marcipan|nugat|\bmogyoro"),
    ("Zeller", r"zeller|celer"),
    ("Mustár", r"mustar"),
    ("Szezámmag", r"szezam|tahin"),
    ("Szulfitok", r"\b(?:voros|feher|roze|szaraz|edes|habzo)?\s?bor(?:t|ral|hoz|bol|ba|ban|nak)?\b|"
                  r"mazsola|aszalt|borecet|balzsamecet|szaritott gyumolcs"),
    ("Csillagfürt", r"csillagfurt"),
    ("Puhatestűek", r"kagylo|tintahal|polip|kalmar|osztriga"),
]


def analyze(r):
    ing = nz(" | ".join(r["i"]))
    ing_c = re.sub(r"\w*(?:kocka|alaple|levesport|leveskoncentr)\w*", " ", ing)
    t = rtype(r["n"], r["p"] + " " + " ".join(r["g"]))
    hits = [(m.start(), c) for c, rx in CAT for m in [re.search(rx, ing_c)] if m]
    if not hits:
        hits = [(m.start(), c) for c, rx in CAT for m in [re.search(rx, nz(r["n"]))] if m]
    c = min(hits)[1] if hits else ("egyeb" if re.search(NONVEG, ing_c) else "vega")
    g, d = re.sub(GF, " ", ing), re.sub(PLANT, " ", ing)
    a = [n for n, rx in ALG if re.search(rx, g if n == "Glutén" else d if n == "Tej" else ing)]
    return t, c, a


# ------------------------------------------------------------------- build
def item_of(r, t, c, a):
    it = {"n": r["n"][:90], "t": t, "c": c, "a": ",".join(a), "i": "|".join(r["i"]),
          "m": "|".join(chunk_text(r["m"])), "u": r["u"]}
    if r["z"]:
        it["z"] = "|".join(r["z"])
    if r["f"]:
        it["f"] = r["f"]
    return it



def load_regional_recipes():
    """Load reviewed Hungarian adaptations with per-recipe source and region metadata."""
    path = pathlib.Path("data/romanian_transylvanian_hu.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    recipes = data.get("recipes") if isinstance(data, dict) else None
    if not isinstance(recipes, list):
        raise SystemExit("Regional recipe file must contain a 'recipes' list")

    required = ("n", "t", "c", "i", "m", "region", "source_url", "source_title")
    out = []
    for index, recipe in enumerate(recipes, start=1):
        missing = [key for key in required if not recipe.get(key)]
        if missing:
            raise SystemExit(
                f"Regional recipe #{index} is missing: {', '.join(missing)}"
            )
        if recipe["t"] not in {"elo", "leves", "fo", "des", "egyeb"}:
            raise SystemExit(f"Regional recipe #{index} has an invalid type")
        if recipe["c"] not in {"hal", "csirke", "szarnyas", "sertes", "marha", "borju", "vad", "vega", "egyeb"}:
            raise SystemExit(f"Regional recipe #{index} has an invalid category")
        if not isinstance(recipe["i"], list) or not recipe["i"]:
            raise SystemExit(f"Regional recipe #{index} must have ingredients")
        if not isinstance(recipe["m"], list) or not recipe["m"]:
            raise SystemExit(f"Regional recipe #{index} must have preparation steps")
        if not recipe["source_url"].startswith(("https://", "http://")):
            raise SystemExit(f"Regional recipe #{index} has an invalid source URL")

        item = {
            "n": recipe["n"][:90],
            "t": recipe["t"],
            "c": recipe["c"],
            "a": recipe.get("a", ""),
            "i": "|".join(recipe["i"]),
            "m": "|".join(recipe["m"]),
            "u": "",
        }
        for key in (
            "region", "origin", "original_name", "source_url", "source_title",
            "source_credit", "source_note", "source_license", "source_license_url", "translation_status",
        ):
            if recipe.get(key):
                item[key] = recipe[key]
        out.append(item)

    return out

def build_html(items):
    tpl = pathlib.Path("template.html").read_text(encoding="utf-8")
    data = ",".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items)
    return tpl.replace("/*END*/", data.replace("</", "<\\/") + ",")


def selftest():
    p1 = ("'''Hozzávalók:'''\n* 50 dkg liszt\n* 2 db tojás\n* 3 dl tej\n'''Elkészítés:''' A lisztet a tojással "
          "és a tejjel simára keverjük. Forró serpenyőben mindkét oldalát megsütjük.\n"
          "{{Forrás|Valaki|1900}}\n[[Kategória:Desszertek]]")
    p2 = ("== Gombás lecsó ==\n'''Hozzávalók:''' 4 db paprika, 2 db paradicsom, 1 fej hagyma (nagy), 20 dkg gomba\n"
          "'''Elkészítés:''' A hagymát megdinszteljük, hozzáadjuk a többit és puhára főzzük.\n"
          "== Rántott hal ==\n=== Hozzávalók ===\n* 4 szelet ponty\n* 1 db tojás\n* morzsa\n"
          "=== Elkészítés ===\n# A halat panírozzuk.\n# Olajban kisütjük.\n[[Fájl:x.jpg|thumb|Kép [[link]]]]")
    a = parse_page("Szakácskönyv/Desszertek/Palacsinta", p1)
    b = parse_page("Szakácskönyv/Vegyes/Lecsók", p2)
    assert len(a) == 1 and a[0]["n"] == "Palacsinta" and len(a[0]["i"]) == 3, a
    assert analyze(a[0]) == ("des", "vega", ["Glutén", "Tojás", "Tej"]), analyze(a[0])
    assert a[0]["f"] == "Valaki, 1900"
    assert [r["n"] for r in b] == ["Gombás lecsó", "Rántott hal"], b
    assert len(b[0]["i"]) == 4 and b[0]["i"][2] == "1 fej hagyma (nagy)", b[0]["i"]
    assert analyze(b[1]) == ("fo", "hal", ["Glutén", "Tojás", "Hal"]), analyze(b[1])
    assert parse_page("Szakácskönyv/Tudnivalók", "Csak szöveg, nincs recept.") == []
    regional = load_regional_recipes()
    assert len(regional) >= 8, f"Expected at least 8 curated regional recipes, got {len(regional)}"
    assert any("Erdély" in x.get("region", "") for x in regional)
    assert any("Moldva" in x.get("region", "") for x in regional)
    print(f"selftest ok; {len(regional)} regional Hungarian adaptations")


def main():
    selftest()
    if "--selftest" in sys.argv:
        return
    live = "--from-file" not in sys.argv
    pages = list(fetch_pages()) if live else json.load(
        open(sys.argv[sys.argv.index("--from-file") + 1], encoding="utf-8"))
    OUT.mkdir(exist_ok=True)
    items, seen, rep, miss = [], set(), Counter(), []
    for title, text in pages:
        rep["pages"] += 1
        if re.match(r"\s*#(?:redirect|átirányítás)", text, re.I):
            rep["redirects"] += 1
            continue
        recs = parse_page(title, text)
        if not recs and "hozzáv" in text.lower():
            miss.append(title)
        for r in recs:
            key = nz(r["n"]) + "|" + nz(r["i"][0])
            if key in seen:
                rep["duplicates"] += 1
                continue
            seen.add(key)
            t, c, a = analyze(r)
            items.append(item_of(r, t, c, a))
    regional_items = load_regional_recipes()
    for item in regional_items:
        key = nz(item["n"]) + "|" + nz(item["i"].split("|")[0])
        if key in seen:
            rep["duplicates"] += 1
            continue
        seen.add(key)
        items.append(item)
    rep["regional"] = len(regional_items)
    items.sort(key=lambda x: nz(x["n"]))
    lines = [f"pages: {rep['pages']}", f"redirects: {rep['redirects']}", f"duplicates: {rep['duplicates']}",
             f"recipes: {len(items)}", f"regional recipes: {rep['regional']}",
             f"pages with a Hozzávalók marker but no recipe parsed: {len(miss)}",
             "types: " + str(Counter(x["t"] for x in items)), "categories: " + str(Counter(x["c"] for x in items)),
             "gluten-free: " + str(sum("Glutén" not in x["a"] for x in items)), "", "unparsed pages:"] + miss[:80]
    (OUT / "report.txt").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:9]))
    if live:
        marked = [(t, x) for t, x in pages if "hozzáv" in x.lower()]
        random.seed(1)
        sample = random.sample(marked, min(40, len(marked))) + [(t, x) for t, x in pages if t in miss[:20]]
        (OUT / "raw_sample.json").write_text(json.dumps(sample, ensure_ascii=False), encoding="utf-8")
        if len(items) < 50:
            sys.exit("Too few recipes parsed, check dist/report.txt and dist/raw_sample.json")
    base = "https://hu.wikibooks.org/"

    def export_recipe(x):
        recipe = {
            "cim": x["n"], "tipus": x["t"], "kategoria": x["c"],
            "allergenek": x["a"].split(",") if x["a"] else [],
            "hozzavalok": x["i"].split("|"), "elkeszites": x["m"].split("|"),
        }
        if x.get("u"):
            page = x["u"].replace(" ", "_")
            recipe["forras_url"] = base + "wiki/" + urllib.parse.quote(page)
            recipe["szerzok_url"] = base + "w/index.php?title=" + urllib.parse.quote(page) + "&action=history"
        for key in (
            "region", "origin", "original_name", "source_url", "source_title",
            "source_credit", "source_note", "source_license", "source_license_url", "translation_status",
        ):
            if x.get(key):
                recipe[key] = x[key]
        return recipe

    (OUT / "recipes.json").write_text(json.dumps({
        "forras": "Wikikönyvek, valamint történeti román és erdélyi szakácskönyvek",
        "licenc": "A licencet és a forrást receptenkként tüntetjük fel.",
        "letoltve": time.strftime("%Y-%m-%d"),
        "receptek": [export_recipe(x) for x in items]}, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "index.html").write_text(build_html(items), encoding="utf-8")
    print("written", OUT / "index.html")


if __name__ == "__main__":
    main()
