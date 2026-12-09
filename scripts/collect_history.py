"""Collect CTRI trials by walking registration serial numbers on the WHO ICTRP portal,
then search Europe PMC for a paper citing each trial ID.

Usage: python scripts/collect_history.py START_SERIAL END_SERIAL YEAR MONTH
Writes data/history/ctri_<start>_<end>.json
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


def paper(tid):
    q = urllib.parse.urlencode({"query": '"%s"' % tid, "format": "json", "pageSize": 100, "resultType": "lite"})
    raw = get(EPMC + q)
    if raw is None:
        return {"error": 1}
    hits = [r for r in json.loads(raw).get("resultList", {}).get("result", []) if r.get("source") in ("MED", "PMC")]
    years = [int(r["pubYear"]) for r in hits if r.get("pubYear")]
    return {"journal_hits": len(hits), "first_year": min(years) if years else None,
            "paper_title": (hits[0].get("title") or "")[:160] if hits else "", "pmid": hits[0].get("pmid", "") if hits else ""}


def main():
    start, end, year, month = (int(x) for x in sys.argv[1:5])
    OUT.mkdir(parents=True, exist_ok=True)
    out_file = OUT / ("ctri_%06d_%06d.json" % (start, end))
    trials, misses, t0 = {}, 0, time.time()
    for serial in range(start, end + 1):
        found = False
        cands = [(year, month)]
        for _ in range(2):
            cands.append(next_month(*cands[-1]))
        for y, m in cands:
            tid = "CTRI/%d/%02d/%06d" % (y, m, serial)
            page = get(WHO + urllib.parse.quote(tid, safe=""))
            rec = parse(page) if page else None
            if rec:
                trials[tid] = rec
                year, month, found = y, m, True
                break
        misses = 0 if found else misses + 1
        if serial % 100 == 0:
            print(serial, len(trials), "%d-%02d" % (year, month), int(time.time() - t0), "s", flush=True)
        if misses >= 60:
            print("stopping: 60 serials in a row with no record", flush=True)
            break
    with ThreadPoolExecutor(6) as ex:
        for tid, p in zip(trials, ex.map(paper, list(trials))):
            trials[tid]["paper_search"] = p
    out_file.write_text(json.dumps(trials, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    n = len(trials)
    with_paper = sum(1 for t in trials.values() if t["paper_search"].get("journal_hits"))
    print("trials", n, "with paper", with_paper, "seconds", int(time.time() - t0))


if __name__ == "__main__":
    main()
