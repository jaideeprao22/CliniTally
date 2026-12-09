"""Weekly refresh: re-search Europe PMC for every trial that has no paper yet.

New finds are written to data/paper_updates.json with the date they were found.
Run scripts/build_site_data.py afterwards to rebuild the website data.
"""
import csv, json, datetime, pathlib, re, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
PILOT = ROOT / "data" / "pilot"
UPDATES = ROOT / "data" / "paper_updates.json"
API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"


def epmc(query):
    url = API + urllib.parse.urlencode({"query": query, "format": "json", "pageSize": 100, "resultType": "lite"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.load(r)
        except Exception:
            time.sleep(2 + 3 * attempt)
    return None


def variants(tid):
    out = ['"%s"' % tid]
    m = re.match(r"(ChiCTR|UMIN|jRCT|TCTR|IRCT)(\w+)$", tid)
    if m:
        p, n = m.groups()
        out += ['"%s-%s"' % (p, n), '"%s %s"' % (p, n)]
        if p in ("UMIN", "jRCT"):
            out.append('"JPRN-%s%s"' % (p, n))
    return " OR ".join(out)


def pending_ids(updates):
    ids = []
    with open(PILOT / "ctri_india_jan2020.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if float(r["journal_hits"] or 0) == 0:
                ids.append(r["ctri_id"])
    with open(PILOT / "asia5_jan2020.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["pub_any"].strip().lower() != "true":
                ids.append(r["id"])
    return [i for i in ids if i not in updates]


def check(tid):
    d = epmc(variants(tid))
    if not d:
        return tid, None
    hits = [r for r in d.get("resultList", {}).get("result", []) if r.get("source") in ("MED", "PMC")]
    if not hits:
        return tid, None
    years = [int(r["pubYear"]) for r in hits if r.get("pubYear")]
    first = hits[0]
    return tid, {"found_on": datetime.date.today().isoformat(), "journal_hits": len(hits),
                 "first_year": min(years) if years else None, "paper_title": (first.get("title") or "")[:160],
                 "pmid": first.get("pmid") or "", "doi": first.get("doi") or ""}


def main():
    updates = json.loads(UPDATES.read_text(encoding="utf-8")) if UPDATES.exists() else {}
    ids = pending_ids(updates)
    new = 0
    with ThreadPoolExecutor(6) as ex:
        for tid, found in ex.map(check, ids):
            if found:
                updates[tid] = found
                new += 1
    UPDATES.write_text(json.dumps(updates, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    print("checked", len(ids), "new papers", new)


if __name__ == "__main__":
    main()
