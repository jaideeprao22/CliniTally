"""Collect CTRI trials by walking registration serial numbers on the WHO ICTRP portal,
then search Europe PMC for a paper citing each trial ID.

Usage: python scripts/collect_history.py START_SERIAL END_SERIAL [YEAR MONTH]
If YEAR and MONTH are left out or 0, the month of the first serial is found automatically.
Results are saved every 250 serials to data/history/ctri_<start>_<end>.json, so a run
that is stopped early keeps what it collected.
"""
import html, json, pathlib, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "history"
WHO = "https://trialsearch.who.int/Trial2.aspx?TrialID="
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
UA = {"User-Agent": "CliniTally research tracker (https://github.com/jaideeprao22/CliniTally)"}
SPAN = re.compile(r'id="(DataList\d+|DataListResults)_ctl(\d+)_(\w+)"[^>]*>(.*?)</(?:span|a)>', re.S)
HREF = re.compile(r'id="DataList3_ctl01_HyperLink12"[^>]*href="([^"]*)"')
CHUNK = 250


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
        "sponsor": main.get("Primary_sponsorLabel", ""), "title": main.get("Public_titleLabel", ""),
        "sci_title": main.get("Scientific_titleLabel", ""), "reg_date": main.get("Date_registrationLabel", ""),
        "enrol_date": main.get("Date_enrollementLabel", ""), "target": main.get("Target_sizeLabel", ""),
        "status": main.get("Recruitment_statusLabel", ""), "study_type": main.get("Study_typeLabel", ""),
        "design": main.get("Study_designLabel", "")[:90], "phase": main.get("PhaseLabel", ""),
        "prospective": main.get("Label1", ""), "refreshed": main.get("Last_updatedLabel", ""),
        "url": url.group(1) if url else "",
        "countries": vals("DataList2", "Country_Label")[:60],
        "investigator": " ".join(x for x in (sci.get("FirstnameLabel"), sci.get("LastnameLabel")) if x),
        "affiliation": sci.get("AffiliationLabel", ""),
        "conditions": [v[:200] for v in vals("DataList8", "Condition_FreeTextLabel")][:3],
        "interventions": [v[:250] for v in vals("DataList10", "Intervention_FreeTextLabel")][:3],
        "primary_outcomes": vals("DataList12", "Outcome_NameLabel")[:3],
        "funders": [v[:160] for v in vals("DataList18", "Source_NameLabel")][:3],
        "ethics": [{"s": g.get("Label2001", ""), "d": g.get("Label2002", ""), "n": g.get("Label2003", "")}
                   for g in list(lists.get("DataList5", {}).values())[:12]],
        "completion_date": res.get("lblResultDateCompleted", ""), "results_posted": res.get("lblResultsDatePosted", ""),
    }


def next_month(y, m):
    return (y + 1, 1) if m == 12 else (y, m + 1)


def lookup(serial, y, m):
    tid = "CTRI/%d/%02d/%06d" % (y, m, serial)
    page = get(WHO + urllib.parse.quote(tid, safe=""))
    rec = parse(page) if page else None
    return tid, rec


def find_month(serial):
    """Find the registration month of a serial by trying every month, newest first."""
    for probe in range(serial, serial + 5):
        y, m = time.gmtime().tm_year, 12
        while y >= 2007:
            tid, rec = lookup(probe, y, m)
            if rec:
                print("serial", probe, "is", tid, flush=True)
                return y, m
            y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return None


def paper(tid):
    q = urllib.parse.urlencode({"query": '"%s"' % tid, "format": "json", "pageSize": 100, "resultType": "lite"})
    raw = get(EPMC + q)
    if raw is None:
        return {"error": 1}
    hits = [r for r in json.loads(raw).get("resultList", {}).get("result", []) if r.get("source") in ("MED", "PMC")]
    years = [int(r["pubYear"]) for r in hits if r.get("pubYear")]
    return {"journal_hits": len(hits), "first_year": min(years) if years else None,
            "paper_title": (hits[0].get("title") or "")[:160] if hits else "", "pmid": hits[0].get("pmid", "") if hits else ""}


def save(out_file, trials):
    out_file.write_text(json.dumps(trials, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    args = [int(x) for x in sys.argv[1:]] + [0, 0]
    start, end, year, month = args[:4]
    OUT.mkdir(parents=True, exist_ok=True)
    out_file = OUT / ("ctri_%06d_%06d.json" % (start, end))
    trials = json.loads(out_file.read_text(encoding="utf-8")) if out_file.exists() else {}
    if not (year and month):
        found = find_month(start)
        if not found:
            print("could not find the month of serial", start, flush=True)
            return
        year, month = found
    misses, t0, pending = 0, time.time(), []
    for serial in range(start, end + 1):
        found = False
        cand = (year, month)
        for _ in range(3):
            tid, rec = lookup(serial, *cand)
            if rec:
                if tid not in trials:
                    trials[tid] = rec
                    pending.append(tid)
                year, month, found = cand[0], cand[1], True
                break
            cand = next_month(*cand)
        misses = 0 if found else misses + 1
        if (serial - start + 1) % CHUNK == 0 or serial == end or misses >= 60:
            with ThreadPoolExecutor(6) as ex:
                for tid, p in zip(pending, ex.map(paper, pending)):
                    trials[tid]["paper_search"] = p
            pending = []
            save(out_file, trials)
            print(serial, len(trials), "%d-%02d" % (year, month), int(time.time() - t0), "s", flush=True)
        if misses >= 60:
            print("stopping: 60 serials in a row with no record", flush=True)
            break
    n = len(trials)
    with_paper = sum(1 for t in trials.values() if t.get("paper_search", {}).get("journal_hits"))
    print("trials", n, "with paper", with_paper, "seconds", int(time.time() - t0))


if __name__ == "__main__":
    main()
