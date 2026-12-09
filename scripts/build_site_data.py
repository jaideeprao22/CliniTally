"""Build assets/data.json for the CliniTally website from the pilot CSV files."""
import csv, json, datetime, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
PILOT = ROOT / "data" / "pilot"

REGISTRIES = {
    "CTRI": {"name": "Clinical Trials Registry - India", "country": "India"},
    "ChiCTR": {"name": "Chinese Clinical Trial Registry", "country": "China"},
    "UMIN": {"name": "UMIN Clinical Trials Registry", "country": "Japan"},
    "jRCT": {"name": "Japan Registry of Clinical Trials", "country": "Japan"},
    "TCTR": {"name": "Thai Clinical Trials Registry", "country": "Thailand"},
    "IRCT": {"name": "Iranian Registry of Clinical Trials", "country": "Iran"},
}
COUNTRY_TO_REG = {"China": "ChiCTR", "Japan (UMIN)": "UMIN", "Japan (jRCT)": "jRCT",
                  "Thailand": "TCTR", "Iran": "IRCT"}


def who_id(reg, tid):
    return "JPRN-" + tid if reg in ("UMIN", "jRCT") else tid


def num(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return 0


trials = []
with open(PILOT / "ctri_india_jan2020.csv", newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        j = num(r["journal_hits"])
        trials.append({"id": r["ctri_id"], "reg": "CTRI", "who": r["ctri_id"],
                       "paper": j > 0, "journal_hits": j, "preprint_hits": num(r["preprint_hits"]),
                       "first_year": num(r["first_year"]) or None,
                       "paper_title": r["example_title"] or ""})

with open(PILOT / "asia5_jan2020.csv", newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        reg = COUNTRY_TO_REG[r["country"]]
        j = num(r["journal_hits"])
        paper = r["pub_any"].strip().lower() == "true"
        trials.append({"id": r["id"], "reg": reg, "who": who_id(reg, r["id"]),
                       "paper": paper, "journal_hits": j, "preprint_hits": num(r["preprint_hits"]),
                       "first_year": num(r["first_year"]) or None,
                       "paper_title": r["example_title"] or ""})

regs = []
for code, meta in REGISTRIES.items():
    ts = [t for t in trials if t["reg"] == code]
    n, p = len(ts), sum(t["paper"] for t in ts)
    pre = sum(1 for t in ts if not t["paper"] and t["preprint_hits"] > 0)
    regs.append({"code": code, **meta, "n": n, "with_paper": p, "no_paper": n - p,
                 "preprint_only": pre,
                 "pct_paper": round(100 * p / n, 1) if n else None,
                 "pct_no_paper": round(100 * (n - p) / n, 1) if n else None})

n_all = len(trials)
p_all = sum(t["paper"] for t in trials)
out = {
    "generated": datetime.date.today().isoformat(),
    "cohort": "Trials registered in January 2020",
    "totals": {"n": n_all, "with_paper": p_all, "no_paper": n_all - p_all,
               "pct_no_paper": round(100 * (n_all - p_all) / n_all, 1),
               "registries": len([r for r in regs if r["n"]])},
    "registries": regs,
    "trials": trials,
}
(ROOT / "assets" / "data.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
print(n_all, p_all, [(r["code"], r["n"], r["pct_no_paper"]) for r in regs])
