"""Collect registered trials from the WHO ICTRP portal by walking registry ID numbers,
then search Europe PMC for a paper citing each trial ID.

Usage: python scripts/collect_history.py REGISTRY START END [YEAR MONTH]

REGISTRY  CTRI (India), CHICTR (China, 2018 onward), UMIN (Japan), KCT (Korea), TCTR (Thailand)
START END serial numbers; for TCTR they are dates written YYYYMMDD
YEAR MONTH optional starting point for CTRI (year only for CHICTR); 0 finds it automatically

Results are saved as the run goes to data/history/<registry>_<start>_<end>.json,
so a run that is stopped early keeps what it collected.
"""
import datetime, html, json, pathlib, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "history"
WHO = "https://trialsearch.who.int/Trial2.aspx?TrialID="
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
UA = {"User-Agent": "CliniTally research tracker (https://github.com/jaideeprao22/CliniTally)"}
SPAN = re.compile(r'id="(DataList\d+|DataListResults)_ctl(\d+)_(\w+)"[^>]*>(.*?)</(?:span|a)>', re.S)
HREF = re.compile(r'id="DataList3_ctl01_HyperLink12"[^>]*href="([^"]*)"')
WORKERS = 4
BLOCK = 16
SAVE_EVERY = 320
DEADLINE_S = 300 * 60
MAX_MISSES = 400


def get(url, timeout=45):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception:
            time.sleep(3 + 4 * attempt)
    return None


def clean(s, n=400):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()[:n]


def parse(page):
    lists = {}
    for lst, ctl, name, val in SPAN.findall(page):
        v = clean(val)
        if v:
            lists.setdefault(lst, {}).setdefault(ctl, {})[name] = v
    main = next(iter(lists.get("DataList3", {}).values()), {})
    if not main.get("TrialIDLabel"):
        return None
    vals = lambda lst, name: [g[name] for g in lists.get(lst, {}).values() if g.get(name)]
    contacts = list(lists.get("DataList4", {}).values())
    sci = next((c for c in contacts if "scien" in c.get("Label2000", "").lower()), contacts[0] if contacts else {})
    res = next(iter(lists.get("DataListResults", {}).values()), {})
    url = HREF.search(page)
    return {
        "sponsor": main.get("Primary_sponsorLabel", ""), "title": main.get("Public_titleLabel", "")[:200],
        "sci_title": main.get("Scientific_titleLabel", "")[:250], "reg_date": main.get("Date_registrationLabel", ""),
        "enrol_date": main.get("Date_enrollementLabel", ""), "target": main.get("Target_sizeLabel", "")[:60],
        "status": main.get("Recruitment_statusLabel", ""), "study_type": main.get("Study_typeLabel", ""),
        "design": main.get("Study_designLabel", "")[:90], "phase": main.get("PhaseLabel", ""),
        "prospective": main.get("Label1", ""), "refreshed": main.get("Last_updatedLabel", ""),
        "url": url.group(1) if url else "",
        "countries": vals("DataList2", "Country_Label")[:20],
        "investigator": " ".join(x for x in (sci.get("FirstnameLabel"), sci.get("LastnameLabel")) if x)[:80],
        "affiliation": sci.get("AffiliationLabel", "")[:120],
        "conditions": [v[:160] for v in vals("DataList8", "Condition_FreeTextLabel")][:3],
        "interventions": [v[:160] for v in vals("DataList10", "Intervention_FreeTextLabel")][:2],
        "primary_outcomes": [v[:250] for v in vals("DataList12", "Outcome_NameLabel")][:2],
        "ethics": [{"s": g.get("Label2001", ""), "d": g.get("Label2002", ""), "n": g.get("Label2003", "")[:120]}
                   for g in list(lists.get("DataList5", {}).values())[:6]],
        "completion_date": res.get("lblResultDateCompleted", ""), "results_posted": res.get("lblResultsDatePosted", ""),
        "results_available": res.get("lblResultsYesNo", ""),
    }


def fetch(who_id):
    page = get(WHO + urllib.parse.quote(who_id, safe=""))
    return parse(page) if page else None


def paper(who_id):
    bare = who_id.replace("JPRN-", "")
    terms = {'"%s"' % bare, '"%s"' % who_id}
    q = urllib.parse.urlencode({"query": " OR ".join(sorted(terms)), "format": "json", "pageSize": 100, "resultType": "lite"})
    raw = get(EPMC + q)
    if raw is None:
        return {"error": 1}
    hits = [r for r in json.loads(raw).get("resultList", {}).get("result", []) if r.get("source") in ("MED", "PMC")]
    years = [int(r["pubYear"]) for r in hits if r.get("pubYear")]
    return {"journal_hits": len(hits), "first_year": min(years) if years else None,
            "paper_title": (hits[0].get("title") or "")[:160] if hits else "", "pmid": hits[0].get("pmid", "") if hits else ""}


# ---------------------------------------------------------------- how each registry numbers its trials
def next_month(y, m):
    return (y + 1, 1) if m == 12 else (y, m + 1)


def candidates(reg, serial, state):
    """IDs to try for one serial number, most likely first, each with the state it implies."""
    if reg == "CTRI":
        out, ym = [], state
        for _ in range(3):
            out.append(("CTRI/%d/%02d/%06d" % (ym[0], ym[1], serial), ym))
            ym = next_month(*ym)
        return out
    if reg == "CHICTR":
        return [("ChiCTR%02d000%05d" % (yy % 100, serial), yy) for yy in (state, state + 1)]
    if reg == "UMIN":
        return [("JPRN-UMIN%09d" % serial, None)]
    if reg == "KCT":
        return [("KCT%07d" % serial, None)]
    raise SystemExit("unknown registry " + reg)


def find_state(reg, serial, year, month):
    if reg in ("UMIN", "KCT"):
        return None
    now = time.gmtime().tm_year
    if reg == "CHICTR":
        if year:
            return year
        options = list(range(2018, now + 1))
    else:
        if year and month:
            return (year, month)
        options = [(y, m) for y in range(now, 2006, -1) for m in range(12, 0, -1)]
    for probe in range(serial, serial + 5):
        ids = [candidates(reg, probe, o)[0] for o in options]
        with ThreadPoolExecutor(WORKERS) as ex:
            for (tid, st), rec in zip(ids, ex.map(fetch, [i[0] for i in ids])):
                if rec:
                    print("serial", probe, "is", tid, flush=True)
                    return st
    return None


def lookup(reg, serial, state):
    for tid, st in candidates(reg, serial, state):
        rec = fetch(tid)
        if rec:
            return serial, tid, rec, st
    return serial, None, None, None


def tctr_day(day):
    found = []
    n, misses = 1, 0
    while misses < 3 and n < 60:
        tid = "TCTR%s%03d" % (day, n)
        rec = fetch(tid)
        if rec:
            found.append((tid, rec))
            misses = 0
        else:
            misses += 1
        n += 1
    return found


class Store:
    def __init__(self, path):
        self.path = path
        self.trials = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self.pending = []

    def add(self, tid, rec):
        if tid not in self.trials:
            self.trials[tid] = rec
            self.pending.append(tid)

    def flush(self):
        with ThreadPoolExecutor(WORKERS) as ex:
            for tid, p in zip(self.pending, ex.map(paper, self.pending)):
                self.trials[tid]["paper_search"] = p
        self.pending = []
        self.path.write_text(json.dumps(self.trials, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    reg = sys.argv[1].upper()
    start, end = int(sys.argv[2]), int(sys.argv[3])
    extra = [int(x) for x in sys.argv[4:6]] + [0, 0]
    OUT.mkdir(parents=True, exist_ok=True)
    width = 8 if reg == "TCTR" else 6
    store = Store(OUT / ("%s_%0*d_%0*d.json" % (reg.lower(), width, start, width, end)))
    t0 = time.time()

    if reg == "TCTR":
        d0 = datetime.datetime.strptime(str(start), "%Y%m%d").date()
        d1 = datetime.datetime.strptime(str(end), "%Y%m%d").date()
        days = [(d0 + datetime.timedelta(n)).strftime("%Y%m%d") for n in range((d1 - d0).days + 1)]
        for i in range(0, len(days), 20):
            with ThreadPoolExecutor(WORKERS) as ex:
                for found in ex.map(tctr_day, days[i:i + 20]):
                    for tid, rec in found:
                        store.add(tid, rec)
            store.flush()
            last = days[min(i + 19, len(days) - 1)]
            print(last, len(store.trials), int(time.time() - t0), "s", flush=True)
            if time.time() - t0 > DEADLINE_S:
                print("stopping at the time limit; last day done", last, flush=True)
                break
    else:
        state = find_state(reg, start, extra[0], extra[1])
        if reg in ("CTRI", "CHICTR") and state is None:
            print("could not find where serial", start, "starts", flush=True)
            return
        misses, since_save, serial = 0, 0, start
        while serial <= end:
            block = list(range(serial, min(serial + BLOCK, end + 1)))
            with ThreadPoolExecutor(WORKERS) as ex:
                results = list(ex.map(lambda s: lookup(reg, s, state), block))
            for s, tid, rec, st in results:
                if tid:
                    store.add(tid, rec)
                    misses = 0
                    if st is not None and st > state:
                        state = st
                else:
                    misses += 1
            serial = block[-1] + 1
            since_save += len(block)
            out_of_time = time.time() - t0 > DEADLINE_S
            if since_save >= SAVE_EVERY or serial > end or misses >= MAX_MISSES or out_of_time:
                store.flush()
                since_save = 0
                print(serial - 1, len(store.trials), state, int(time.time() - t0), "s", flush=True)
            if misses >= MAX_MISSES:
                print("stopping: %d serials in a row with no record" % MAX_MISSES, flush=True)
                break
            if out_of_time:
                print("stopping at the time limit; last serial done", serial - 1, flush=True)
                break
    store.flush()
    n = len(store.trials)
    with_paper = sum(1 for t in store.trials.values() if t.get("paper_search", {}).get("journal_hits"))
    print("trials", n, "with paper", with_paper, "seconds", int(time.time() - t0))


if __name__ == "__main__":
    main()
