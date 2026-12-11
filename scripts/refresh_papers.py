"""Weekly re-check: search Europe PMC again for every trial with no paper found yet.

Covers the January 2020 pilot (data/pilot) and the full registry history (data/history).
Registry IDs are searched in groups that fit one query (about 25 IDs). A group with no
journal hit clears every trial in it at once; a group with a hit is split in half until
the trial with the paper is found.

New finds are written to data/paper_updates.json with the date they were found.
Progress is kept in data/paper_check_state.json. A run that reaches its time limit saves
where it stopped, and the next run continues from there. When the whole list has been
checked, the date is recorded as the last full check.

Run scripts/build_site_data.py afterwards to rebuild the website data.

Options (environment variables):
  CHECK_MINUTES  time limit for this run, default 300
  CHECK_WORKERS  queries sent at once, default 4
"""
import csv, datetime, json, os, pathlib, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
PILOT = ROOT / "data" / "pilot"
HISTORY = ROOT / "data" / "history"
UPDATES = ROOT / "data" / "paper_updates.json"
STATE = ROOT / "data" / "paper_check_state.json"
API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
JOURNALS = " AND (SRC:MED OR SRC:PMC)"
MAX_URL = 1300
WORKERS = int(os.environ.get("CHECK_WORKERS", "4"))
DEADLINE = time.time() + float(os.environ.get("CHECK_MINUTES", "300")) * 60
TODAY = datetime.date.today().isoformat()


class SearchFailed(Exception):
    pass


def epmc(query):
    url = API + urllib.parse.urlencode({"query": query, "format": "json", "pageSize": 100, "resultType": "lite"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                return json.load(r)
        except Exception as e:
            last = e
            time.sleep(3 + 6 * attempt)
    raise SearchFailed("%s: %s" % (query[:80], last))


# ------------------------------------------------------------------ which trials to check, and with which terms
def pilot_variants(tid):
    out = ['"%s"' % tid]
    m = re.match(r"(ChiCTR|UMIN|jRCT|TCTR|IRCT)(\w+)$", tid)
    if m:
        p, n = m.groups()
        out += ['"%s-%s"' % (p, n), '"%s %s"' % (p, n)]
        if p in ("UMIN", "jRCT"):
            out.append('"JPRN-%s%s"' % (p, n))
    return out


def history_terms(tid):
    bare = tid.replace("JPRN-", "")
    return sorted({'"%s"' % bare, '"%s"' % tid})


def pending(updates):
    """Every trial with no paper found so far, sorted by ID, with its search terms."""
    out, has_paper = {}, set()
    with open(PILOT / "ctri_india_jan2020.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if float(r["journal_hits"] or 0) == 0:
                out[r["ctri_id"]] = pilot_variants(r["ctri_id"])
            else:
                has_paper.add(r["ctri_id"])
    with open(PILOT / "asia5_jan2020.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["pub_any"].strip().lower() != "true":
                out[r["id"]] = pilot_variants(r["id"])
            else:
                has_paper.add(r["id"])
    history = {}
    for path in sorted(HISTORY.glob("*.json")):
        for tid, rec in json.loads(path.read_text(encoding="utf-8")).items():
            hits = (rec.get("paper_search") or {}).get("journal_hits")
            if hits is not None:
                history[tid] = max(hits, history.get(tid, 0))
    for tid, hits in history.items():
        if hits > 0:
            has_paper.add(tid)
        elif tid not in out:
            out[tid] = history_terms(tid)
    return sorted((tid, terms) for tid, terms in out.items() if tid not in updates and tid not in has_paper)


def url_length(terms):
    return len(API + urllib.parse.urlencode({"query": "(" + " OR ".join(terms) + ")" + JOURNALS, "format": "json",
                                             "pageSize": 100, "resultType": "lite"}))


def make_groups(items):
    groups, cur = [], []
    for item in items:
        if cur and url_length([t for _, ts in cur + [item] for t in ts]) > MAX_URL:
            groups.append(cur)
            cur = []
        cur.append(item)
    if cur:
        groups.append(cur)
    return groups


# ------------------------------------------------------------------ the search
def journal_hits(items):
    d = epmc("(" + " OR ".join(t for _, ts in items for t in ts) + ")" + JOURNALS)
    hits = [r for r in d.get("resultList", {}).get("result", []) if r.get("source") in ("MED", "PMC")]
    return d.get("hitCount", 0), hits


def check_group(items):
    """Return {trial ID: paper details} for trials in the group that now have a journal paper."""
    count, hits = journal_hits(items)
    if count == 0 or not hits:
        return {}
    if len(items) == 1:
        years = [int(r["pubYear"]) for r in hits if str(r.get("pubYear", "")).isdigit()]
        first = hits[0]
        return {items[0][0]: {"found_on": TODAY, "journal_hits": len(hits), "first_year": min(years) if years else None,
                              "paper_title": (first.get("title") or "")[:160], "pmid": first.get("pmid") or "",
                              "doi": first.get("doi") or "", "source": "weekly re-check"}}
    half = len(items) // 2
    found = check_group(items[:half])
    found.update(check_group(items[half:]))
    return found


def run_group(group):
    try:
        return group, check_group(group), None
    except SearchFailed as e:
        return group, None, str(e)


def main():
    updates = json.loads(UPDATES.read_text(encoding="utf-8")) if UPDATES.exists() else {}
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    cursor = state.get("cursor", "")
    if not cursor:
        state["cycle_started"] = TODAY
    items = [it for it in pending(updates) if it[0] > cursor]
    groups = make_groups(items)
    print("trials to check this cycle:", len(items), "in", len(groups), "queries; starting after", repr(cursor))

    started, checked, new, stopped, error = time.time(), 0, 0, None, None
    with ThreadPoolExecutor(WORKERS) as ex:
        pending_futures = []
        it = iter(groups)
        for g in it:
            if time.time() > DEADLINE:
                stopped = "time limit"
                break
            pending_futures.append(ex.submit(run_group, g))
            if len(pending_futures) >= WORKERS * 2:
                group, found, err = pending_futures.pop(0).result()
                if err:
                    error, stopped = err, "search failed"
                    break
                updates.update(found)
                new += len(found)
                checked += len(group)
                cursor = group[-1][0]
        # collect what is still running, in order, so the saved position never skips a group
        for fut in pending_futures:
            group, found, err = fut.result()
            if stopped == "search failed":
                continue
            if err:
                error, stopped = err, "search failed"
                continue
            updates.update(found)
            new += len(found)
            checked += len(group)
            cursor = group[-1][0]

    finished = stopped is None and checked == len(items)
    state["cursor"] = "" if finished else cursor
    if finished:
        state["last_full_check"] = TODAY
    run = {"date": TODAY, "trials_checked": checked, "new_papers": new, "minutes": round((time.time() - started) / 60, 1),
           "finished_cycle": finished, "stopped": stopped or "", "error": (error or "")[:200]}
    state["last_run"] = run
    state["runs"] = ([run] + state.get("runs", []))[:20]
    state["still_no_paper"] = len(pending(updates))
    UPDATES.write_text(json.dumps(updates, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(run))
    if error:
        print("stopped early:", error, file=sys.stderr)


if __name__ == "__main__":
    main()
