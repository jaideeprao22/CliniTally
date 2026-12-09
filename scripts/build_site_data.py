"""Build assets/data.json for the CliniTally website from the pilot data files."""
import csv, json, datetime, pathlib, re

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

# ---- Trial details from each WHO ICTRP record (sponsor, title, status ...) ----
META_FILE = PILOT / "who_metadata_jan2020.json"
meta = json.loads(META_FILE.read_text(encoding="utf-8")) if META_FILE.exists() else {}

EMPTY = {"NIL", "NA", "N A", "NONE", "NOT APPLICABLE", "NOT APPLICABLE", "PUBLIC TITLE", "TEMPORARILY NOT SURE",
         "NO", "NOTHING", "SELF", "NOT STATED"}

# Spelling variants of one organisation, merged under one name.
ALIASES = [
    (r"\bAIIMS\b|ALL INDIA INSTITUTE MEDICAL SCIENCES", "All India Institute of Medical Sciences (AIIMS, all campuses)"),
    (r"\bPGIMER\b|^POSTGRADUATE INSTITUTE MEDICAL EDUCATION", "PGIMER Chandigarh"),
    (r"JIPMER|JAWAHARLAL INSTITUTE POSTGRADUATE", "JIPMER Puducherry"),
    (r"MOHAK BARIATRIC", "Mohak Bariatric and Robotics Centre"),
    (r"\bPARUL\b", "Parul University (incl. Parul Institute of Ayurved)"),
    (r"^(?!.*MELAKA).*(MANIPAL|KASTURBA)", "Manipal Academy of Higher Education (incl. Kasturba Medical College)"),
    (r"TATA MEMORIAL", "Tata Memorial Centre"),
    (r"^CHRISTIAN MEDICAL COLLEGE$|^CMC VELLORE", "Christian Medical College, Vellore"),
    (r"CH ?BRAHM PRAKASH AYURVED", "Ch. Brahm Prakash Ayurved Charak Sansthan"),
    (r"CHINESE PLA GENERAL HOSPITA", "Chinese PLA General Hospital"),
]
INDUSTRY = re.compile(r"\b(PVT|PRIVATE LIMITED|LTD|LIMITED|INC|LLC|LLP|CORP|CORPORATION|COMPANY|CO|K ?K|GK|PHARMA\w*|LABORATORIES|BIOTECH\w*|THERAPEUTICS|GMBH|HEALTHCARE|DAIRY|"
                      r"ASTRAZENECA|BRISTOL|CIPLA|LUNDBECK|ABBVIE|PFIZER|NOVARTIS|ROCHE|SANOFI|BAYER|MSD|MERCK|LILLY|TAKEDA|DAIICHI|ASTELLAS|OTSUKA|EISAI|CHUGAI|"
                      r"JANSSEN|GSK|GLAXO\w*|BOEHRINGER|NOVO NORDISK|AMGEN|ZYDUS|CADILA|LUPIN|GLENMARK|REDDY|BIOCON|ABBOTT)\b")
ACADEMIC = re.compile(r"(UNIVERSITY|UNIVERCITY|COLLEGE|COLLAGE|INSTITUTE|INSTITUE|INTITUTE|HOSPITAL|HOSPITA|AIIMS|MEDICAL|SCHOOL|CENTRE|CENTER|ACADEMY|FACULTY|CLINIC|"
                      r"INSTITUTION|RESEARCH|PGIMER|JIPMER|COUNCIL|MINISTRY|GOVERNMENT|GOVT|DEPARTMENT|FOUNDATION|ICMR|NATIONAL|SANSTHAN|TRUST|SOCIETY|ASSOCIATION|BUREAU|COMMISSION)")
PERSON = re.compile(r"^(DR|PROF|MR|MRS|MS)\b|SELF FUND|SELF-FUND|SELF FINANC|INDIVIDUAL|^PRINCIPAL INVESTIGATOR")


def sponsor_key(s):
    k = s.upper()
    k = re.sub(r"[^A-Z0-9 ]", " ", k)
    k = re.sub(r"\b(THE|AND|OF)\b", " ", k)
    return re.sub(r"\s+", " ", k).strip()


def clean_sponsor(s):
    s = re.sub(r"\s+", " ", (s or "")).strip().strip(" .,;:")
    s = re.sub(r"^the ", "", s, flags=re.I)
    if not s or sponsor_key(s) in EMPTY:
        return ""
    k = sponsor_key(s)
    for pat, name in ALIASES:
        if re.search(pat, k):
            return name
    return s


def sponsor_type(s):
    u = s.upper()
    if not u:
        return "Not stated"
    if PERSON.search(u):
        return "Individual / self-funded"
    if INDUSTRY.search(sponsor_key(u)):
        return "Industry"
    if ACADEMIC.search(u):
        return "Academic / hospital / government"
    return "Other or unclear (often a named investigator)"


display_name = {}
for t in trials:
    m = meta.get(t["who"], {})
    sp = clean_sponsor(m.get("Primary sponsor", ""))
    t["sponsor"] = sp
    t["sponsor_key"] = sponsor_key(sp) if sp else ""
    t["sponsor_type"] = sponsor_type(sp)
    t["title"] = (m.get("Public title") or "").strip()
    t["status"] = (m.get("Recruitment status") or "").strip()
    t["study_type"] = (m.get("Study type") or "").strip()
    t["phase"] = (m.get("Phase") or "").strip()
    t["reg_date"] = (m.get("Date of registration") or "").strip()
    t["enrol_date"] = (m.get("Date of first enrolment") or "").strip()
    t["target"] = (m.get("Target size") or "").strip()
    if sp:
        names = display_name.setdefault(t["sponsor_key"], {})
        names[sp] = names.get(sp, 0) + 1

sponsors = {}
for t in trials:
    k = t["sponsor_key"]
    if not k:
        continue
    name = max(display_name[k].items(), key=lambda kv: (kv[1], kv[0]))[0]
    t["sponsor"] = name
    s = sponsors.setdefault(k, {"key": k, "name": name, "type": t["sponsor_type"], "regs": set(),
                                "n": 0, "with_paper": 0})
    s["n"] += 1
    s["with_paper"] += int(t["paper"])
    s["regs"].add(t["reg"])
sponsor_list = []
for s in sponsors.values():
    s["regs"] = sorted(s["regs"])
    s["no_paper"] = s["n"] - s["with_paper"]
    s["pct_no_paper"] = round(100 * s["no_paper"] / s["n"], 1)
    sponsor_list.append(s)
sponsor_list.sort(key=lambda s: (-s["n"], -s["no_paper"], s["name"]))

types = {}
for t in trials:
    ty = types.setdefault(t["sponsor_type"], {"type": t["sponsor_type"], "n": 0, "with_paper": 0})
    ty["n"] += 1
    ty["with_paper"] += int(t["paper"])
type_list = []
for ty in types.values():
    ty["no_paper"] = ty["n"] - ty["with_paper"]
    ty["pct_no_paper"] = round(100 * ty["no_paper"] / ty["n"], 1)
    type_list.append(ty)
type_list.sort(key=lambda x: -x["n"])

regs = []
for code, info in REGISTRIES.items():
    ts = [t for t in trials if t["reg"] == code]
    n, p = len(ts), sum(t["paper"] for t in ts)
    pre = sum(1 for t in ts if not t["paper"] and t["preprint_hits"] > 0)
    regs.append({"code": code, **info, "n": n, "with_paper": p, "no_paper": n - p,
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
               "registries": len([r for r in regs if r["n"]]),
               "sponsors": len(sponsor_list),
               "with_sponsor": sum(1 for t in trials if t["sponsor"])},
    "registries": regs,
    "sponsors": sponsor_list,
    "sponsor_types": type_list,
    "trials": trials,
}
(ROOT / "assets" / "data.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
print(n_all, p_all, len(sponsor_list), out["totals"]["with_sponsor"])
print([(t["type"], t["n"], t["pct_no_paper"]) for t in type_list])
print([(s["name"], s["n"], s["pct_no_paper"]) for s in sponsor_list[:15]])
