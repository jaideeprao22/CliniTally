"""Build the CliniTally website data (assets/data.json) and the static API (api/) from the data files."""
import csv, json, datetime, pathlib, re, statistics

ROOT = pathlib.Path(__file__).resolve().parent.parent
PILOT = ROOT / "data" / "pilot"
TODAY = datetime.date.today()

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


def load_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def fix_text(s):
    """Repair common broken characters in the registry copy."""
    s = (s or "").replace("â??", "-").replace("â?¤", "<=").replace("â?¥", ">=").replace("Â", "")
    return re.sub(r"\s+", " ", s).strip()


# ------------------------------------------------------------------ trials and paper search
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
        trials.append({"id": r["id"], "reg": reg, "who": who_id(reg, r["id"]),
                       "paper": r["pub_any"].strip().lower() == "true", "journal_hits": j,
                       "preprint_hits": num(r["preprint_hits"]),
                       "first_year": num(r["first_year"]) or None,
                       "paper_title": r["example_title"] or ""})

# Papers found by later weekly refreshes, and corrections sent in by readers.
updates = load_json(ROOT / "data" / "paper_updates.json", {})
corrections = {}
corr_file = ROOT / "data" / "corrections.csv"
if corr_file.exists():
    with open(corr_file, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("trial_id") and r.get("verified_on"):
                corrections[r["trial_id"].strip()] = r
title_matches = load_json(PILOT / "title_matches.json", {})

# ------------------------------------------------------------------ registry record details
meta = load_json(PILOT / "who_metadata_jan2020.json", {})
full = {}
for part in sorted(PILOT.glob("who_full_*.json")):
    full.update(json.loads(part.read_text(encoding="utf-8")))
# Thai registry records were re-read with corrected IDs; they replace the earlier empty entries.
for tid, rec in load_json(PILOT / "who_tctr_jan2020.json", {}).items():
    meta[tid] = rec.get("meta", {})
    full[tid] = rec.get("full", {})


def sample_size(raw):
    raw = (raw or "").strip()
    if re.fullmatch(r"\d+", raw):
        return int(raw) or None
    parts = [int(x) for x in re.findall(r"[:：]\s*(\d+)", raw)]
    return sum(parts) or None

EMPTY = {"NIL", "NA", "N A", "NONE", "NOT APPLICABLE", "PUBLIC TITLE", "TEMPORARILY NOT SURE",
         "NO", "NOTHING", "SELF", "NOT STATED"}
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


def name_key(s):
    k = re.sub(r"[^A-Z0-9 ]", " ", s.upper())
    k = re.sub(r"\b(THE|AND|OF)\b", " ", k)
    return re.sub(r"\s+", " ", k).strip()


def clean_sponsor(s):
    s = fix_text(s).strip(" .,;:")
    s = re.sub(r"^the ", "", s, flags=re.I)
    if not s or name_key(s) in EMPTY:
        return ""
    k = name_key(s)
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
    if INDUSTRY.search(name_key(u)):
        return "Industry"
    if ACADEMIC.search(u):
        return "Academic / hospital / government"
    return "Other or unclear (often a named investigator)"


def parse_date(s):
    s = (s or "").strip()
    m = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", s)
        if not m:
            return None
        d, mo, y = map(int, m.groups())
    try:
        dt = datetime.date(y, mo, d)
    except ValueError:
        return None
    return dt if 1991 <= dt.year <= TODAY.year + 6 else None  # 1990-01-01 is a registry placeholder for a missing date


def add_months(dt, months):
    y = dt.year + (dt.month - 1 + months) // 12
    m = (dt.month - 1 + months) % 12 + 1
    return datetime.date(y, m, min(dt.day, 28))


CONDITION_TAGS = [
    ("Cancer", r"cancer|carcinoma|tumou?r|neoplasm|lymphoma|leuk(a)?emia|oncolog|malignan|myeloma|sarcoma|glioma"),
    ("Heart and circulation", r"cardi|heart|hypertens|coronary|stroke|vascular|myocard|atrial|blood pressure|angina"),
    ("Diabetes and metabolism", r"diabet|obes|metabolic|thyroid|insulin|bariatric|lipid|cholesterol|prameha|madhumeha"),
    ("Infection", r"infect|covid|coronavirus|sars-cov|tubercul|\bhiv\b|sepsis|malaria|dengue|hepatitis|pneumonia|vaccin|antibiotic|fever|\bflu\b|influenza"),
    ("Mental health and brain", r"depress|anxiety|schizo|psych|dementia|alzheimer|parkinson|epilep|autism|cognit|neuro|insomnia|sleep|migraine|headache|stress"),
    ("Pain, anaesthesia and surgery", r"anesth|anaesth|analges|postoperative|post-operative|surgery|surgical|nerve block|\bpain\b|intubat|laparoscop"),
    ("Dental and oral", r"dental|tooth|teeth|periodont|gingiv|\boral\b|caries|orthodont|endodont|mouthwash"),
    ("Bone, joint and muscle", r"arthritis|osteo|fracture|\bknee\b|\bspine|muscul|physiother|rehabilitat|\bjoint\b|shoulder"),
    ("Pregnancy, birth and child health", r"pregnan|obstet|cesarean|caesarean|labou?r\b|neonat|newborn|infant|child|paediatric|pediatric|breastfeed|matern"),
    ("Breathing and lungs", r"asthma|copd|respirat|\blung|pulmon|bronch|ventilat"),
    ("Digestive and liver", r"gastr|\bliver|hepat|bowel|colitis|intestin|pancrea|\bcolon|constipation|diarrh|gallbladder|cholecyst"),
    ("Kidney and urinary", r"kidney|\brenal|\burin|dialysis|prostat|\bbladder"),
    ("Skin", r"\bskin\b|dermat|psoriasis|eczema|vitiligo|acne|wound|ulcer\b|\bhair"),
    ("Eye, ear, nose and throat", r"\beye|ophthal|retina|glaucoma|cataract|myopia|\bvision|hearing|nasal|sinus|tonsil"),
    ("Nutrition and public health", r"nutrition|an(a)?emia|vitamin|community|awareness|knowledge|survey|prevalence"),
]
TRADITIONAL = re.compile(r"ayurved|siddha|unani|homoeopath|homeopath|\byoga|acupunct|moxibust|herbal|traditional chinese|kampo|decoction|taila|churna|choorna|kashaya|ghrita|basti|panchakarma|naturopath", re.I)
GENERIC_EC = {"INSTITUTIONAL", "INSTITUTION", "INSTITUTE", "ETHICS", "ETHICAL", "ETHIC", "COMMITTEE", "COMMITEE", "IEC", "IRB",
              "HUMAN", "RESEARCH", "REVIEW", "BOARD", "INDEPENDENT", "FOR", "ON", "CLINICAL", "STUDIES", "BIOMEDICAL",
              "HEALTH", "IHEC", "SUB", "SCIENTIFIC", "ACADEMIC", "PG", "THESIS", "DISSERTATION"}


def clean_condition(c):
    c = fix_text(c)
    c = re.sub(r"Health Condition \d+:\s*", "; ", c)
    c = re.sub(r"\b[A-Z]\d{2}(\.\d+)?(-[A-Z]\d{2})?-?\s*", "", c)
    return [x.strip(" ;-") for x in c.split(";") if len(x.strip(" ;-")) > 3 and not re.fullmatch(r"[A-Z]?\d+(\.\d+)?", x.strip(" ;-"))]


def ethics_name(raw, fallback):
    s = fix_text(raw)
    s = re.sub(r"\b\d{6}\b", "", s)
    head = s.split(",")[0].strip(" .-")[:90]
    words = [w for w in name_key(head).split() if w not in GENERIC_EC]
    if len(words) < 2:
        return ("Ethics committee, " + fallback) if fallback else ""
    return head


for t in trials:
    m = meta.get(t["who"], {})
    fr = full.get(t["who"], {})
    sp = clean_sponsor(m.get("Primary sponsor", ""))
    t["sponsor"] = sp
    t["sponsor_key"] = name_key(sp) if sp else ""
    t["sponsor_type"] = sponsor_type(sp)
    t["title"] = fix_text(m.get("Public title"))
    t["sci_title"] = fix_text(fr.get("st"))
    t["status"] = fix_text(m.get("Recruitment status"))
    t["study_type"] = fix_text(m.get("Study type"))
    t["phase"] = fix_text(m.get("Phase"))
    t["design"] = fix_text(fr.get("sd")).split(" Method of")[0]
    t["reg_date"] = (m.get("Date of registration") or "").strip()
    t["enrol_date"] = (m.get("Date of first enrolment") or "").strip()
    t["target"] = sample_size(fr.get("ts"))
    t["investigator"] = fix_text(fr.get("inv"))
    t["affiliation"] = fix_text(fr.get("aff"))
    t["place"] = fix_text(fr.get("loc"))
    t["countries"] = fr.get("co", [])
    t["conditions"] = [c for raw in fr.get("cn", []) for c in clean_condition(raw)][:4]
    t["interventions"] = [fix_text(x) for x in fr.get("iv", [])]
    t["primary_outcomes"] = [fix_text(x) for x in fr.get("po", [])]
    t["funders"] = [fix_text(x) for x in fr.get("fs", [])]
    t["source_url"] = fr.get("url", "")
    t["refreshed"] = fr.get("lr", "")
    t["registry_results"] = bool(fr.get("ru") or fr.get("rd") or fr.get("fp") or fr.get("rx"))
    t["results_url"] = fr.get("ru", "")
    t["completion_date"] = fr.get("dc", "")

    # paper found later, or reported by a reader
    up = updates.get(t["id"])
    if up and not t["paper"]:
        t.update({"paper": True, "journal_hits": up.get("journal_hits", 1), "first_year": up.get("first_year"),
                  "paper_title": up.get("paper_title", ""), "found_on": up.get("found_on", "")})
    co = corrections.get(t["id"])
    if co:
        t["correction"] = {"kind": co.get("kind", ""), "link": co.get("link", ""), "verified_on": co.get("verified_on", "")}
        if "paper" in co.get("kind", "").lower():
            t["paper"] = True
    tm = title_matches.get(t["id"])
    if tm and not t["paper"] and (tm.get("author_match") or tm.get("sim", 0) >= 0.85):
        t["possible"] = tm

    # registration timing
    reg_dt, enrol_dt = parse_date(t["reg_date"]), parse_date(t["enrol_date"])
    t["late_days"] = (reg_dt - enrol_dt).days if reg_dt and enrol_dt else None
    t["late"] = bool(t["late_days"] and t["late_days"] > 0)

    # reporting due date: 24 months after completion; if no completion date, 36 months after first enrolment
    comp_dt = parse_date(t["completion_date"])
    if comp_dt:
        due, basis = add_months(comp_dt, 24), "24 months after the recorded completion date"
    elif enrol_dt or reg_dt:
        due, basis = add_months(max(d for d in (enrol_dt, reg_dt) if d), 36), "36 months after the later of first enrolment and registration (no completion date recorded)"
    else:
        due, basis = None, ""
    t["due_date"] = due.isoformat() if due else ""
    t["due_basis"] = basis
    reported = t["paper"] or t["registry_results"]
    t["overdue_days"] = (TODAY - due).days if (due and not reported and due < TODAY) else 0

    # condition tags
    text = " ".join([t["title"], t["sci_title"], " ".join(t["conditions"])]).lower()
    tags = [name for name, pat in CONDITION_TAGS if re.search(pat, text)]
    t["tags"] = tags or ["Other"]
    t["traditional"] = bool(TRADITIONAL.search(" ".join([text, " ".join(t["interventions"])])))

    # ethics committees that approved
    ecs = []
    for e in fr.get("ec", []):
        if re.match(r"(approved|yes)", (e.get("s") or "").strip(), re.I) and not re.match(r"not", (e.get("s") or "").strip(), re.I):
            nm = ethics_name(e.get("n", ""), t["affiliation"] or t["sponsor"]) if t["reg"] == "CTRI" else ""
            if nm:
                ecs.append({"name": nm, "key": name_key(nm), "date": e.get("d", "")})
    seen, uniq = set(), []
    for e in ecs:
        if e["key"] not in seen:
            seen.add(e["key"])
            uniq.append(e)
    t["ethics"] = uniq[:12]
    t["ethics_recorded"] = bool(fr.get("ec"))


def rate(items):
    n = len(items)
    p = sum(1 for t in items if t["paper"])
    return {"n": n, "with_paper": p, "no_paper": n - p, "pct_no_paper": round(100 * (n - p) / n, 1) if n else None}


def participants(items):
    return sum(t["target"] for t in items if t["target"] and not t["paper"] and not t["registry_results"])


# ------------------------------------------------------------------ sponsors
display = {}
for t in trials:
    if t["sponsor"]:
        d = display.setdefault(t["sponsor_key"], {})
        d[t["sponsor"]] = d.get(t["sponsor"], 0) + 1
groups = {}
for t in trials:
    k = t["sponsor_key"]
    if not k:
        continue
    t["sponsor"] = max(display[k].items(), key=lambda kv: (kv[1], kv[0]))[0]
    groups.setdefault(k, []).append(t)
sponsor_list = []
for k, ts in groups.items():
    s = {"key": k, "name": ts[0]["sponsor"], "type": ts[0]["sponsor_type"], "regs": sorted({t["reg"] for t in ts})}
    s.update(rate(ts))
    s["late"] = sum(1 for t in ts if t["late"])
    s["overdue"] = sum(1 for t in ts if t["overdue_days"] > 0)
    s["participants_unreported"] = participants(ts)
    sponsor_list.append(s)
sponsor_list.sort(key=lambda s: (-s["n"], -s["no_paper"], s["name"]))
peers = sorted([s for s in sponsor_list if s["n"] >= 3], key=lambda s: (s["pct_no_paper"], -s["n"]))
for i, s in enumerate(peers):
    s["rank"], s["rank_of"] = i + 1, len(peers)

type_list = []
for ty in sorted({t["sponsor_type"] for t in trials}):
    row = {"type": ty}
    row.update(rate([t for t in trials if t["sponsor_type"] == ty]))
    type_list.append(row)
type_list.sort(key=lambda x: -x["n"])

# ------------------------------------------------------------------ registries, quality score, late registration
QUALITY_ITEMS = [
    ("Sponsor named", lambda t: bool(t["sponsor"])),
    ("Sample size stated", lambda t: bool(t["target"])),
    ("Health condition stated", lambda t: bool(t["conditions"])),
    ("Primary outcome stated", lambda t: bool(t["primary_outcomes"])),
    ("Scientific contact named", lambda t: bool(t["investigator"])),
    ("Ethics review recorded", lambda t: t["ethics_recorded"]),
    ("Registered before first enrolment", lambda t: t["late_days"] is not None and t["late_days"] <= 0),
    ("Completion date recorded", lambda t: bool(t["completion_date"])),
    ("Record refreshed since 2024", lambda t: bool(re.search(r"20(2[4-9]|3\d)", t["refreshed"]))),
]
regs = []
for code, info in REGISTRIES.items():
    ts = [t for t in trials if t["reg"] == code]
    row = {"code": code, **info}
    row.update(rate(ts))
    n = len(ts)
    row["pct_paper"] = round(100 - row["pct_no_paper"], 1) if n else None
    row["preprint_only"] = sum(1 for t in ts if not t["paper"] and t["preprint_hits"] > 0)
    row["registry_results"] = sum(1 for t in ts if t["registry_results"])
    dated = [t for t in ts if t["late_days"] is not None]
    late = [t for t in dated if t["late"]]
    row["dated"] = len(dated)
    row["late"] = len(late)
    row["pct_late"] = round(100 * len(late) / len(dated), 1) if dated else None
    row["late_median_days"] = int(statistics.median([t["late_days"] for t in late])) if late else None
    row["late_over_year"] = sum(1 for t in late if t["late_days"] > 365)
    row["quality"] = [{"item": name, "pct": round(100 * sum(1 for t in ts if fn(t)) / n, 1) if n else None} for name, fn in QUALITY_ITEMS]
    row["quality_score"] = round(sum(q["pct"] for q in row["quality"]) / len(row["quality"]), 1) if n else None
    row["participants_unreported"] = participants(ts)
    row["overdue"] = sum(1 for t in ts if t["overdue_days"] > 0)
    regs.append(row)

# ------------------------------------------------------------------ conditions and ethics committees
cond_list = []
for name in [n for n, _ in CONDITION_TAGS] + ["Other"]:
    ts = [t for t in trials if name in t["tags"]]
    if ts:
        row = {"tag": name}
        row.update(rate(ts))
        row["participants_unreported"] = participants(ts)
        cond_list.append(row)
trad = [t for t in trials if t["traditional"]]
trad_row = {"tag": "Traditional and complementary medicine"}
trad_row.update(rate(trad))
trad_row["participants_unreported"] = participants(trad)
cond_list.sort(key=lambda r: -r["n"])

ec_groups, ec_names = {}, {}
for t in trials:
    for e in t["ethics"]:
        ec_groups.setdefault(e["key"], []).append(t)
        ec_names.setdefault(e["key"], e["name"])
ec_list = []
for k, ts in ec_groups.items():
    row = {"key": k, "name": ec_names[k]}
    row.update(rate(ts))
    row["overdue"] = sum(1 for t in ts if t["overdue_days"] > 0)
    ec_list.append(row)
ec_list.sort(key=lambda r: (-r["n"], r["name"]))

# ------------------------------------------------------------------ registry history (collected month by month)
HISTORY_REGS = {"ctri": ("CTRI", "India"), "chictr": ("ChiCTR", "China"), "umin": ("UMIN", "Japan"),
                "kct": ("CRiS", "Korea"), "tctr": ("TCTR", "Thailand")}


def history_rows():
    months, seen = {}, set()

    def add(reg, month, paper_found, rd, ed, sponsor):
        row = months.setdefault((reg, month), {"month": month, "reg": reg, "n": 0, "with_paper": 0, "dated": 0, "late": 0,
                                               "industry": 0, "industry_paper": 0})
        row["n"] += 1
        row["with_paper"] += int(paper_found)
        if rd and ed:
            row["dated"] += 1
            row["late"] += int(rd > ed)
        if sponsor_type(clean_sponsor(sponsor)) == "Industry":
            row["industry"] += 1
            row["industry_paper"] += int(paper_found)

    # one row per trial: overlapping batches can hold the same trial, so keep the first record
    # and count a paper if any batch, or a later weekly re-check, found one
    records, hits = {}, {}
    for f in sorted((ROOT / "data" / "history").glob("*.json")):
        reg = HISTORY_REGS.get(f.name.split("_")[0], (f.name.split("_")[0].upper(), ""))[0]
        for tid, rec in json.loads(f.read_text(encoding="utf-8")).items():
            ps = rec.get("paper_search", {})
            if "journal_hits" not in ps:
                continue
            records.setdefault(tid, (reg, rec))
            hits[tid] = max(ps["journal_hits"], hits.get(tid, 0))
    for tid, (reg, rec) in records.items():
        seen.add(tid)
        rd, ed = parse_date(rec.get("reg_date")), parse_date(rec.get("enrol_date"))
        m = re.match(r"CTRI/(\d{4})/(\d{2})/", tid)
        month = "%s-%s" % m.groups() if m else (rd.strftime("%Y-%m") if rd else None)
        if month:
            add(reg, month, hits[tid] > 0 or tid in updates, rd, ed, rec.get("sponsor", ""))
    if ("CTRI", "2020-01") not in months:
        for t in trials:
            if t["reg"] == "CTRI":
                add("CTRI", "2020-01", t["paper"], parse_date(t["reg_date"]), parse_date(t["enrol_date"]), t["sponsor"])
    rows = sorted(months.values(), key=lambda r: (r["reg"], r["month"]))
    years = {}
    for r in rows:
        y = years.setdefault((r["reg"], r["month"][:4]), {"year": r["month"][:4], "reg": r["reg"], "n": 0, "with_paper": 0,
                                                          "dated": 0, "late": 0, "months": 0})
        for k in ("n", "with_paper", "dated", "late"):
            y[k] += r[k]
        y["months"] += 1
    ylist = sorted(years.values(), key=lambda r: (r["reg"], r["year"]))
    for r in rows + ylist:
        r["pct_no_paper"] = round(100 * (r["n"] - r["with_paper"]) / r["n"], 1)
        r["pct_late"] = round(100 * r["late"] / r["dated"], 1) if r["dated"] else None
    return rows, ylist


history_months, history_years = history_rows()

# ------------------------------------------------------------------ totals
n_all = len(trials)
p_all = sum(t["paper"] for t in trials)
dated_all = [t for t in trials if t["late_days"] is not None]
targets = [t["target"] for t in trials if t["target"] and not t["paper"] and not t["registry_results"]]
biggest = max((t for t in trials if t["target"] and not t["paper"] and not t["registry_results"]), key=lambda t: t["target"], default=None)
pilot_ids = {t["id"] for t in trials}
newly_all = sorted([{"id": tid, "found_on": up.get("found_on", ""), "paper_title": up.get("paper_title", ""),
                     "first_year": up.get("first_year"), "pmid": up.get("pmid", ""), "in_pilot": tid in pilot_ids}
                    for tid, up in updates.items()], key=lambda x: (x["found_on"], x["id"]), reverse=True)
newly = newly_all[:100]
check_state = load_json(ROOT / "data" / "paper_check_state.json", {})
paper_check = {
    "schedule": "Every Monday",
    "last_full_check": check_state.get("last_full_check"),
    "last_run": check_state.get("last_run"),
    "in_progress": bool(check_state.get("cursor")),
    "still_no_paper": check_state.get("still_no_paper"),
    "new_papers_total": len(updates),
    "new_papers_last_7_days": sum(1 for x in newly_all if x["found_on"] and
                                  (TODAY - datetime.date.fromisoformat(x["found_on"])).days <= 7),
}
out = {
    "generated": TODAY.isoformat(),
    "cohort": "Trials registered in January 2020",
    "totals": {
        "n": n_all, "with_paper": p_all, "no_paper": n_all - p_all,
        "pct_no_paper": round(100 * (n_all - p_all) / n_all, 1),
        "registries": len([r for r in regs if r["n"]]), "sponsors": len(sponsor_list),
        "with_sponsor": sum(1 for t in trials if t["sponsor"]),
        "registry_results": sum(1 for t in trials if t["registry_results"]),
        "no_result_anywhere": sum(1 for t in trials if not t["paper"] and not t["registry_results"]),
        "possible": sum(1 for t in trials if t.get("possible")),
        "late": sum(1 for t in dated_all if t["late"]), "dated": len(dated_all),
        "pct_late": round(100 * sum(1 for t in dated_all if t["late"]) / len(dated_all), 1) if dated_all else None,
        "late_over_year": sum(1 for t in dated_all if t["late"] and t["late_days"] > 365),
        "overdue": sum(1 for t in trials if t["overdue_days"] > 0),
        "participants_unreported": sum(targets), "participants_trials": len(targets),
        "participants_median": int(statistics.median(targets)) if targets else 0,
        "participants_biggest": {"id": biggest["id"], "target": biggest["target"]} if biggest else None,
        "ethics_committees": len(ec_list),
    },
    "registries": regs,
    "sponsors": sponsor_list,
    "sponsor_types": type_list,
    "conditions": cond_list,
    "traditional": trad_row,
    "ethics": ec_list,
    "newly_found": newly,
    "paper_check": paper_check,
    "risk_model": load_json(ROOT / "data" / "analysis" / "risk_factors.json", None),
    "history": {"months": history_months, "years": history_years,
                "n": sum(r["n"] for r in history_months),
                "regs": [{"code": c, "country": HISTORY_REGS[k][1], "n": sum(r["n"] for r in history_years if r["reg"] == c)}
                         for k, (c, _) in HISTORY_REGS.items() if any(r["reg"] == c for r in history_years)]},
    "trials": trials,
}
(ROOT / "assets").mkdir(exist_ok=True)
(ROOT / "assets" / "data.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")

# ------------------------------------------------------------------ static API
API = ROOT / "api"
API.mkdir(exist_ok=True)


def dump(name, obj):
    (API / name).write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


dump("summary.json", {"generated": out["generated"], "cohort": out["cohort"], "totals": out["totals"],
                      "history_trials": out["history"]["n"], "paper_check": paper_check})
dump("new_papers.json", {"paper_check": paper_check, "found": newly_all})
dump("registries.json", regs)
dump("sponsors.json", sponsor_list)
dump("conditions.json", cond_list + [trad_row])
dump("ethics_committees.json", ec_list)
dump("trials.json", trials)
dump("history.json", out["history"])
CSV_COLS = ["id", "reg", "title", "sponsor", "sponsor_type", "study_type", "phase", "status", "reg_date", "enrol_date",
            "late_days", "target", "paper", "journal_hits", "first_year", "registry_results", "due_date", "overdue_days"]
with open(API / "trials.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(CSV_COLS + ["conditions", "tags"])
    for t in trials:
        w.writerow([t.get(c, "") if t.get(c) is not None else "" for c in CSV_COLS] + ["; ".join(t["conditions"]), "; ".join(t["tags"])])

print("trials", n_all, "paper", p_all, "sponsors", len(sponsor_list), "full records", len(full))
print("late", out["totals"]["late"], "of", out["totals"]["dated"], "| over a year", out["totals"]["late_over_year"])
print("overdue", out["totals"]["overdue"], "| registry results", out["totals"]["registry_results"], "| participants", out["totals"]["participants_unreported"], out["totals"]["participants_biggest"])
print("quality", [(r["code"], r["quality_score"], r["pct_late"]) for r in regs])
print("conditions", [(c["tag"], c["n"], c["pct_no_paper"]) for c in cond_list], trad_row["n"], trad_row["pct_no_paper"])
print("ethics committees", len(ec_list), [(e["name"][:40], e["n"]) for e in ec_list[:8]])
