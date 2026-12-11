(function () {
  "use strict";
  var D = null;
  var app = document.getElementById("app");
  var REPO = "https://github.com/jaideeprao22/CliniTally";
  var SITE = "https://clinitally.jaideeprao.com";
  var TRAD = "Traditional and complementary medicine";
  var state = { q: "", reg: "", status: "", sponsor: "", tag: "", ec: "", flag: "", page: 0, sort: "id", dir: 1 };
  var sstate = { q: "", type: "", min: 1, sort: "n", dir: -1, page: 0 };
  var estate = { q: "", min: 2, page: 0 };
  var PER = 50;

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function fmt(n) { return Number(n || 0).toLocaleString("en-IN"); }
  function regOf(code) { return D.registries.filter(function (r) { return r.code === code; })[0]; }
  function sponsorOf(key) { return D.sponsors.filter(function (s) { return s.key === key; })[0]; }
  function whoUrl(t) { return "https://trialsearch.who.int/Trial2.aspx?TrialID=" + encodeURIComponent(t.who); }
  function epmcUrl(t) { return "https://europepmc.org/search?query=" + encodeURIComponent('"' + t.id + '"'); }
  function trialUrl(t) { return "#/trial/" + encodeURIComponent(t.id); }
  function sponsorUrl(key) { return "#/sponsor/" + encodeURIComponent(key); }
  function issueUrl(title) { return REPO + "/issues/new?template=report-result.yml&title=" + encodeURIComponent(title); }
  function sponsorLink(t) {
    return t.sponsor ? '<a href="' + sponsorUrl(t.sponsor_key) + '">' + esc(t.sponsor) + '</a>' : '<span class="muted">Not stated</span>';
  }
  function statusKey(t) {
    if (t.paper) return "paper";
    if (t.registry_results) return "registry";
    if (t.possible) return "possible";
    if (t.preprint_hits > 0) return "preprint";
    return "none";
  }
  function status(t) {
    var k = statusKey(t);
    if (k === "paper") return '<span class="pill ok">Paper found</span>';
    if (k === "registry") return '<span class="pill ok">Results on registry</span>';
    if (k === "possible") return '<span class="pill pre">Possible paper, unverified</span>';
    if (k === "preprint") return '<span class="pill pre">Preprint only</span>';
    return '<span class="pill no">No paper found</span>';
  }
  function flags(t) {
    var f = "";
    if (t.late) f += '<span class="pill flag" title="Registered after first enrolment">Registered ' + fmt(t.late_days) + ' days late</span> ';
    if (t.overdue_days > 0) f += '<span class="pill flag">Overdue</span> ';
    return f;
  }
  function pctBar(pct) { return '<div class="mini"><div style="width:' + pct + '%"></div></div>'; }
  function liveStatus() {
    var c = D.paper_check || {};
    var found = fmt(c.new_papers_total || 0) + ' new paper' + (c.new_papers_total === 1 ? '' : 's') + ' found since collection' +
      (c.new_papers_last_7_days ? ' (' + fmt(c.new_papers_last_7_days) + ' this week)' : '') + '.';
    if (c.last_full_check) {
      return '<span class="live">Live</span> Every Monday, every trial with no paper found is searched again in Europe PMC. Last full re-check finished ' +
        esc(c.last_full_check) + (c.in_progress ? '; the next pass is under way' : '') + '. ' + found;
    }
    if (c.in_progress) {
      return '<span class="live">Live</span> Every Monday, every trial with no paper found is searched again in Europe PMC. The first full pass is under way. ' + found;
    }
    return 'Every Monday, every trial with no paper found is searched again in Europe PMC.';
  }

  function kpi(v, l, hl) { return '<div class="card kpi' + (hl ? " hl" : "") + '"><div class="v">' + v + '</div><div class="l">' + l + '</div></div>'; }
  function hasFlag(t, f) {
    if (f === "late") return t.late;
    if (f === "late365") return t.late && t.late_days > 365;
    if (f === "overdue") return t.overdue_days > 0;
    if (f === "registry") return t.registry_results;
    if (f === "possible") return !!t.possible;
    if (f === "traditional") return t.traditional;
    return true;
  }

  function setNav(route) {
    var map = { registry: "registries", sponsor: "sponsors", trial: "trials", condition: "conditions", committee: "ethics" };
    route = map[route] || route;
    var links = document.querySelectorAll("#nav a");
    for (var i = 0; i < links.length; i++) {
      var h = links[i].getAttribute("href").replace("#/", "");
      links[i].className = (h === route) ? "on" : "";
    }
  }

  function bars(items, labelFn) {
    return '<div class="bars">' + items.filter(function (r) { return r.n; }).map(function (r) {
      var np = r.pct_no_paper, p = Math.round((100 - np) * 10) / 10;
      return '<div class="bar-row"><div class="name">' + labelFn(r) + '</div>' +
        '<div class="bar" role="img" aria-label="' + np + '% with no paper found"><div class="np" style="width:' + np + '%"></div><div class="p" style="width:' + p + '%"></div></div>' +
        '<div class="pct">' + np + '%</div></div>';
    }).join("") + '</div><div class="legend"><span><i class="sw" style="background:var(--bad)"></i>No paper found</span>' +
      '<span><i class="sw" style="background:var(--accent)"></i>Paper cites the registry ID</span></div>';
  }
  function regLabel(r) { return '<a href="#/registry/' + r.code + '">' + esc(r.code) + '</a><small>' + esc(r.country) + ' · ' + fmt(r.n) + ' trials</small>'; }
  function typeLabel(r) { return esc(r.type) + '<small>' + fmt(r.n) + ' trials</small>'; }
  function tagLabel(r) { return '<a href="#/condition/' + encodeURIComponent(r.tag) + '">' + esc(r.tag) + '</a><small>' + fmt(r.n) + ' trials</small>'; }

  function sponsorMiniTable(list) {
    return '<div class="tablewrap"><table><thead><tr><th>Sponsor</th><th class="num">Trials</th><th class="num">No paper</th></tr></thead><tbody>' +
      list.map(function (s) {
        return '<tr><td><a href="' + sponsorUrl(s.key) + '">' + esc(s.name) + '</a></td><td class="num">' + s.n + '</td><td class="num">' + s.pct_no_paper + '%</td></tr>';
      }).join("") + '</tbody></table></div>';
  }

  // ------------------------------------------------------------ overview
  function overview() {
    var T = D.totals;
    var sorted = D.registries.slice().sort(function (a, b) { return (b.pct_no_paper || 0) - (a.pct_no_paper || 0); });
    var top = D.sponsors.filter(function (s) { return s.n >= 3; }).slice(0, 8);
    var H = D.history || {}, hn = H.n || 0;
    var hp = (H.years || []).reduce(function (a, r) { return a + r.with_paper; }, 0);
    app.innerHTML =
      '<h1>Asia\'s first live tracker of unreported clinical trial results</h1>' +
      '<p class="lede">CliniTally follows ' + fmt(hn) + ' trials registered in five Asian registries, CTRI (India), ChiCTR (China), UMIN-CTR (Japan), CRiS (Korea) and TCTR (Thailand), and searches the literature every week for a journal paper that cites each trial\'s registry ID.</p>' +
      '<div class="note">' + liveStatus() + '</div>' +
      '<div class="grid kpis">' +
      kpi(fmt(hn), "Trials tracked") +
      kpi((hn ? (100 * (hn - hp) / hn).toFixed(1) : "0") + "%", "No journal paper found", true) +
      kpi((H.regs || []).length, "Asian registries") +
      '</div>' +
      '<p><a href="#/history">Year by year, registry by registry →</a></p>' +
      '<h2>January 2020 cohort: full records</h2>' +
      '<p class="lede">Every trial registered in January 2020 in ' + T.registries + ' registries in 5 countries, read in full: sponsor, ethics committee, sample size and registration timing. The figures below are for this cohort.</p>' +
      '<div class="grid kpis">' +
      kpi(fmt(T.n), "Trials checked") +
      kpi(T.pct_no_paper + "%", "No paper found after about 5 years", true) +
      kpi(fmt(T.participants_unreported), "Planned participants in trials with no result found", true) +
      kpi(T.pct_late + "%", "Registered after the first participant was enrolled", true) +
      '</div>' +
      '<div class="card"><h3>No paper found, by registry</h3><p class="muted small">Share of trials registered in January 2020 with no journal paper citing the registry ID.</p>' + bars(sorted, regLabel) + '</div>' +
      '<div class="grid two" style="margin-top:16px">' +
      '<div class="card"><h3>By type of sponsor</h3><p class="muted small">Sponsor type is assigned automatically from the sponsor name.</p>' + bars(D.sponsor_types, typeLabel) + '</div>' +
      '<div class="card"><h3>Sponsors with the most trials</h3><p class="muted small">Sponsors with 3 or more trials in this cohort.</p>' + sponsorMiniTable(top) +
      '<p style="margin-top:10px"><a href="#/sponsors">Full sponsor league table →</a></p></div>' +
      '</div>' +
      '<div class="card" style="margin-top:16px"><h3>By health area</h3><p class="muted small">A trial can sit in more than one area. Areas are assigned from the registered condition and title.</p>' + bars(D.conditions.slice(0, 10), tagLabel) +
      '<p style="margin-top:10px"><a href="#/conditions">All health areas →</a></p></div>' +
      '<h2>Beyond publication</h2>' +
      '<div class="grid two">' +
      '<div class="card"><h3>Registered late</h3><p><b>' + fmt(T.late) + '</b> of ' + fmt(T.dated) + ' trials with both dates were registered after the first participant was enrolled. <b>' + fmt(T.late_over_year) + '</b> were more than a year late.</p><p><a href="#/integrity">Registration integrity →</a></p></div>' +
      '<div class="card"><h3>Registry record quality</h3><p>Each registry is scored on nine basic items, such as a named sponsor, a stated sample size and a recorded completion date.</p><p><a href="#/integrity">Registry scores →</a></p></div>' +
      '<div class="card"><h3>Ethics committees</h3><p><b>' + fmt(T.ethics_committees) + '</b> committees approved trials in this cohort. See which approved trials have no paper.</p><p><a href="#/ethics">Ethics committee view →</a></p></div>' +
      '<div class="card"><h3>Report or correct a result</h3><p>Sponsors and investigators can report a paper or posted results. Verified reports update the trial page.</p><p><a href="#/report">Report a result →</a></p></div>' +
      '</div>' +
      '<h2>What the numbers mean</h2>' +
      '<div class="grid two">' +
      '<div class="card"><h3>What counts as a paper</h3><p>A journal article in PubMed or PubMed Central, found through Europe PMC, that names the trial\'s registry ID. A second search tries common spelling variants of each ID.</p></div>' +
      '<div class="card"><h3>Why these are upper bounds</h3><p>Papers that never print the registry ID are missed, and some national-language journals are only partly indexed. A hand-check of a random sample is under way and will set a published miss rate per registry.</p></div>' +
      '</div>' +
      '<p style="margin-top:20px"><a class="btn" href="#/trials">Browse all ' + fmt(T.n) + ' trials</a><a class="btn ghost" href="#/sponsors">Sponsor league table</a><a class="btn ghost" href="#/method">Read the method</a></p>';
  }

  // ------------------------------------------------------------ registries
  function registries() {
    var rows = D.registries.map(function (r) {
      return '<tr><td><a href="#/registry/' + r.code + '"><b>' + esc(r.code) + '</b></a><div class="muted small">' + esc(r.name) + '</div></td>' +
        '<td>' + esc(r.country) + '</td><td class="num">' + fmt(r.n) + '</td>' +
        '<td class="num">' + fmt(r.with_paper) + '</td><td class="num">' + fmt(r.no_paper) + '</td>' +
        '<td class="num"><b>' + r.pct_no_paper + '%</b></td><td class="num">' + (r.pct_late == null ? "—" : r.pct_late + "%") + '</td><td class="num">' + r.quality_score + '</td></tr>';
    }).join("");
    app.innerHTML = '<h1>Registry league table</h1><p class="lede">Trials registered in January 2020, by registry.</p>' +
      '<div class="tablewrap"><table><thead><tr><th>Registry</th><th>Country</th><th class="num">Trials</th><th class="num">Paper found</th><th class="num">No paper found</th><th class="num">% no paper</th><th class="num">% registered late</th><th class="num">Record quality (0-100)</th></tr></thead><tbody>' + rows + '</tbody></table></div>' +
      '<p class="muted small" style="margin-top:12px">CTRI, jRCT and TCTR cover every trial the WHO portal returned for the month. ChiCTR, UMIN and IRCT are random samples (fixed seed). Korea\'s CRiS is being added.</p>' +
      '<div class="card" style="margin-top:20px"><h3>Compare visually</h3>' + bars(D.registries, regLabel) + '</div>';
  }

  function registry(code) {
    var r = regOf(code);
    if (!r) { notFound(); return; }
    resetTrialFilters(); state.reg = code;
    var sp = D.sponsors.filter(function (s) { return s.regs.indexOf(code) >= 0 && s.n >= 2; }).slice(0, 10);
    app.innerHTML = '<p class="small"><a href="#/registries">← All registries</a></p>' +
      '<h1>' + esc(r.code) + ': ' + esc(r.name) + '</h1><p class="lede">' + esc(r.country) + ' · trials registered in January 2020</p>' +
      '<div class="grid kpis">' +
      kpi(fmt(r.n), "Trials checked") +
      kpi(r.pct_no_paper + "%", "No paper found", true) +
      kpi(r.pct_late == null ? "—" : r.pct_late + "%", "Registered after first enrolment", true) +
      kpi(r.quality_score, "Record quality score (0-100)") +
      kpi(fmt(r.participants_unreported), "Planned participants, no result found") +
      '</div>' +
      '<div class="grid two" style="margin-bottom:16px"><div class="card"><h3>Record quality items</h3>' + qualityList(r) + '</div>' +
      (sp.length ? '<div class="card"><h3>Sponsors with 2 or more trials here</h3>' + sponsorMiniTable(sp) + '</div>' : '') + '</div>' +
      '<div id="tbl"></div>';
    trialTable(document.getElementById("tbl"), { lockReg: true });
  }
  function qualityList(r) {
    return '<table><tbody>' + r.quality.map(function (q) {
      return '<tr><td>' + esc(q.item) + '</td><td class="num"><b>' + q.pct + '%</b>' + '<div class="mini good"><div style="width:' + q.pct + '%"></div></div></td></tr>';
    }).join("") + '</tbody></table>';
  }

  // ------------------------------------------------------------ sponsors
  function sponsors() {
    var typeOpts = '<option value="">All sponsor types</option>' + D.sponsor_types.map(function (t) {
      return '<option value="' + esc(t.type) + '">' + esc(t.type) + '</option>';
    }).join("");
    app.innerHTML = '<h1>Sponsor league table</h1>' +
      '<p class="lede">Every sponsor in the January 2020 cohort, with how many of its trials have a paper citing the registry ID.</p>' +
      '<div class="note">Sponsor names come from each trial\'s WHO ICTRP record. Spelling variants of the same name are merged automatically; different branches of one organisation may still appear separately. Small counts swing a lot, so treat sponsors with 1 or 2 trials with care.</div>' +
      '<div class="filters"><input id="sq" type="search" placeholder="Search sponsor name" value="' + esc(sstate.q) + '">' +
      '<select id="stype">' + typeOpts + '</select>' +
      '<select id="smin"><option value="1">Any number of trials</option><option value="2">2 or more trials</option><option value="3">3 or more trials</option><option value="5">5 or more trials</option></select></div>' +
      '<div id="srows"></div>';
    document.getElementById("stype").value = sstate.type;
    document.getElementById("smin").value = String(sstate.min);
    document.getElementById("sq").addEventListener("input", function (e) { sstate.q = e.target.value; sstate.page = 0; draw(); });
    document.getElementById("stype").addEventListener("change", function (e) { sstate.type = e.target.value; sstate.page = 0; draw(); });
    document.getElementById("smin").addEventListener("change", function (e) { sstate.min = +e.target.value; sstate.page = 0; draw(); });
    draw();

    function draw() {
      var q = sstate.q.trim().toLowerCase();
      var list = D.sponsors.filter(function (s) {
        return s.n >= sstate.min && (!sstate.type || s.type === sstate.type) && (!q || s.name.toLowerCase().indexOf(q) >= 0);
      });
      var k = sstate.sort, d = sstate.dir;
      list.sort(function (a, b) {
        var x = a[k], y = b[k];
        if (typeof x === "string") { x = x.toLowerCase(); y = y.toLowerCase(); }
        return (x > y ? 1 : x < y ? -1 : 0) * d || b.n - a.n;
      });
      var pages = Math.max(1, Math.ceil(list.length / PER));
      if (sstate.page >= pages) sstate.page = pages - 1;
      var body = list.slice(sstate.page * PER, sstate.page * PER + PER).map(function (s, i) {
        return '<tr><td class="num muted">' + (sstate.page * PER + i + 1) + '</td><td><a href="' + sponsorUrl(s.key) + '"><b>' + esc(s.name) + '</b></a><div class="muted small">' + esc(s.type) + ' · ' + s.regs.join(", ") + '</div></td>' +
          '<td class="num">' + s.n + '</td><td class="num">' + s.with_paper + '</td><td class="num">' + s.no_paper + '</td>' +
          '<td class="num"><b>' + s.pct_no_paper + '%</b>' + pctBar(s.pct_no_paper) + '</td><td class="num">' + s.late + '</td></tr>';
      }).join("") || '<tr><td colspan="7" class="muted">No sponsors match these filters.</td></tr>';
      var el = document.getElementById("srows");
      el.innerHTML = '<p class="muted small">' + fmt(list.length) + ' sponsors</p><div class="tablewrap"><table><thead><tr><th class="num">#</th>' +
        '<th class="sort" data-k="name">Sponsor</th><th class="sort num" data-k="n">Trials</th><th class="sort num" data-k="with_paper">Paper found</th>' +
        '<th class="sort num" data-k="no_paper">No paper</th><th class="sort num" data-k="pct_no_paper">% no paper</th><th class="sort num" data-k="late">Registered late</th></tr></thead><tbody>' + body + '</tbody></table></div>' +
        pager("s", sstate.page, pages);
      bindSort(el, sstate, draw, "name");
      bindPager("s", sstate, draw);
    }
  }

  function sponsor(key) {
    var s = sponsorOf(key);
    if (!s) { notFound(); return; }
    resetTrialFilters(); state.sponsor = key;
    var rank = s.rank ? '<p>Rank <b>' + s.rank + '</b> of ' + s.rank_of + ' sponsors with 3 or more trials (1 = lowest share with no paper).</p>' : '<p class="muted">Sponsors need 3 or more trials to be ranked.</p>';
    app.innerHTML = '<p class="small noprint"><a href="#/sponsors">← All sponsors</a></p>' +
      '<h1>' + esc(s.name) + '</h1><p class="lede">Reporting report card · ' + esc(s.type) + ' · registries: ' + s.regs.join(", ") + '</p>' +
      '<div class="grid kpis">' +
      kpi(s.n, "Trials registered in January 2020") +
      kpi(s.with_paper, "Paper found") +
      kpi(s.pct_no_paper + "%", "No paper found", true) +
      kpi(s.late, "Registered after first enrolment") +
      kpi(s.overdue, "Past the reporting due date") +
      kpi(fmt(s.participants_unreported), "Planned participants, no result found") +
      '</div>' +
      '<div class="card">' + rank + '<p class="muted small">Cohort: trials registered in January 2020. Data updated ' + esc(D.generated) + '. Source: ' + SITE + '</p>' +
      '<p class="noprint"><a class="btn" href="#" id="printbtn">Print or save as PDF</a><a class="btn ghost" href="#" id="csvbtn">Download this sponsor\'s trials (CSV)</a></p></div>' +
      '<div id="tbl" style="margin-top:16px"></div>' +
      '<div class="note noprint" style="margin-top:16px">Are you this sponsor, and has a paper or result been published? <a href="' + issueUrl("Results for sponsor: " + s.name) + '">Report it here</a> with the trial ID and link, and it will be checked and added.</div>';
    document.getElementById("printbtn").addEventListener("click", function (e) { e.preventDefault(); window.print(); });
    document.getElementById("csvbtn").addEventListener("click", function (e) {
      e.preventDefault();
      downloadCsv("clinitally-" + s.name.replace(/[^A-Za-z0-9]+/g, "-").slice(0, 40) + ".csv", D.trials.filter(function (t) { return t.sponsor_key === key; }));
    });
    trialTable(document.getElementById("tbl"), { hideSponsor: true });
  }

  function downloadCsv(name, list) {
    var cols = ["id", "reg", "title", "sponsor", "study_type", "phase", "status", "reg_date", "enrol_date", "late_days", "target", "paper", "first_year", "registry_results", "due_date", "overdue_days"];
    var q = function (v) { v = v == null ? "" : String(v); return '"' + v.replace(/"/g, '""') + '"'; };
    var csv = cols.join(",") + "\n" + list.map(function (t) { return cols.map(function (c) { return q(t[c]); }).join(","); }).join("\n");
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    a.download = name; document.body.appendChild(a); a.click(); a.remove();
  }

  // ------------------------------------------------------------ conditions
  function conditions() {
    var all = D.conditions.concat([D.traditional]);
    var rows = all.map(function (c) {
      return '<tr><td><a href="#/condition/' + encodeURIComponent(c.tag) + '"><b>' + esc(c.tag) + '</b></a></td><td class="num">' + c.n + '</td><td class="num">' + c.with_paper + '</td><td class="num">' + c.no_paper + '</td>' +
        '<td class="num"><b>' + c.pct_no_paper + '%</b>' + pctBar(c.pct_no_paper) + '</td><td class="num">' + fmt(c.participants_unreported) + '</td></tr>';
    }).join("");
    app.innerHTML = '<h1>Health areas</h1><p class="lede">Find the trials with no paper in a disease area. Useful for systematic reviewers and guideline groups looking for missing evidence.</p>' +
      '<div class="note">Areas are assigned automatically from the registered condition and the trial title. A trial can appear in more than one area. "' + TRAD + '" is assigned from the intervention and counts trials across all areas.</div>' +
      '<div class="tablewrap"><table><thead><tr><th>Health area</th><th class="num">Trials</th><th class="num">Paper found</th><th class="num">No paper</th><th class="num">% no paper</th><th class="num">Planned participants, no result found</th></tr></thead><tbody>' + rows + '</tbody></table></div>';
  }
  function condition(tag) {
    var c = tag === TRAD ? D.traditional : D.conditions.filter(function (x) { return x.tag === tag; })[0];
    if (!c) { notFound(); return; }
    resetTrialFilters();
    if (tag === TRAD) state.flag = "traditional"; else state.tag = tag;
    app.innerHTML = '<p class="small"><a href="#/conditions">← All health areas</a></p><h1>' + esc(tag) + '</h1>' +
      '<div class="grid kpis">' + kpi(c.n, "Trials") + kpi(c.with_paper, "Paper found") + kpi(c.pct_no_paper + "%", "No paper found", true) + kpi(fmt(c.participants_unreported), "Planned participants, no result found") + '</div><div id="tbl"></div>';
    trialTable(document.getElementById("tbl"), { lockTag: true });
  }

  // ------------------------------------------------------------ ethics committees
  function ethics() {
    app.innerHTML = '<h1>Ethics committees</h1><p class="lede">Which approved trials went on to publish? Ethics committees approve each trial and can ask investigators for results.</p>' +
      '<div class="note">Committee names are taken from the registry record as entered. Many records only say "Institutional Ethics Committee"; those are shown with the investigator\'s institution. Committee names are available mainly for CTRI (India). The same committee can appear under more than one spelling.</div>' +
      '<div class="filters"><input id="eq" type="search" placeholder="Search committee or institution" value="' + esc(estate.q) + '">' +
      '<select id="emin"><option value="1">Any number of trials</option><option value="2">2 or more trials</option><option value="3">3 or more trials</option><option value="5">5 or more trials</option></select></div><div id="erows"></div>';
    document.getElementById("emin").value = String(estate.min);
    document.getElementById("eq").addEventListener("input", function (e) { estate.q = e.target.value; estate.page = 0; draw(); });
    document.getElementById("emin").addEventListener("change", function (e) { estate.min = +e.target.value; estate.page = 0; draw(); });
    draw();
    function draw() {
      var q = estate.q.trim().toLowerCase();
      var list = D.ethics.filter(function (e) { return e.n >= estate.min && (!q || e.name.toLowerCase().indexOf(q) >= 0); });
      var pages = Math.max(1, Math.ceil(list.length / PER));
      if (estate.page >= pages) estate.page = pages - 1;
      var body = list.slice(estate.page * PER, estate.page * PER + PER).map(function (e) {
        return '<tr><td><a href="#/committee/' + encodeURIComponent(e.key) + '"><b>' + esc(e.name) + '</b></a></td><td class="num">' + e.n + '</td><td class="num">' + e.with_paper + '</td><td class="num">' + e.no_paper + '</td><td class="num"><b>' + e.pct_no_paper + '%</b>' + pctBar(e.pct_no_paper) + '</td></tr>';
      }).join("") || '<tr><td colspan="5" class="muted">No committees match.</td></tr>';
      document.getElementById("erows").innerHTML = '<p class="muted small">' + fmt(list.length) + ' committees</p><div class="tablewrap"><table><thead><tr><th>Ethics committee</th><th class="num">Trials approved</th><th class="num">Paper found</th><th class="num">No paper</th><th class="num">% no paper</th></tr></thead><tbody>' + body + '</tbody></table></div>' + pager("e", estate.page, pages);
      bindPager("e", estate, draw);
    }
  }
  function committee(key) {
    var e = D.ethics.filter(function (x) { return x.key === key; })[0];
    if (!e) { notFound(); return; }
    resetTrialFilters(); state.ec = key;
    app.innerHTML = '<p class="small noprint"><a href="#/ethics">← All ethics committees</a></p><h1>' + esc(e.name) + '</h1><p class="lede">Trials this committee approved, registered in January 2020.</p>' +
      '<div class="grid kpis">' + kpi(e.n, "Trials approved") + kpi(e.with_paper, "Paper found") + kpi(e.pct_no_paper + "%", "No paper found", true) + kpi(e.overdue, "Past the reporting due date") + '</div>' +
      '<p class="noprint"><a class="btn" href="#" id="printbtn">Print or save as PDF</a></p><div id="tbl"></div>';
    document.getElementById("printbtn").addEventListener("click", function (ev) { ev.preventDefault(); window.print(); });
    trialTable(document.getElementById("tbl"), {});
  }

  // ------------------------------------------------------------ integrity
  function integrity() {
    var T = D.totals;
    var lateRows = D.registries.map(function (r) {
      return '<tr><td><a href="#/registry/' + r.code + '"><b>' + r.code + '</b></a> <span class="muted small">' + esc(r.country) + '</span></td><td class="num">' + r.dated + '</td><td class="num">' + r.late + '</td><td class="num"><b>' + (r.pct_late == null ? "—" : r.pct_late + "%") + '</b></td><td class="num">' + (r.late_median_days == null ? "—" : fmt(r.late_median_days)) + '</td><td class="num">' + r.late_over_year + '</td></tr>';
    }).join("");
    var items = D.registries[0].quality.map(function (q) { return q.item; });
    var qHead = D.registries.map(function (r) { return '<th class="num">' + r.code + '</th>'; }).join("");
    var qRows = items.map(function (it, i) {
      return '<tr><td>' + esc(it) + '</td>' + D.registries.map(function (r) { var p = r.quality[i].pct; return '<td class="num ' + (p >= 90 ? "good" : p < 50 ? "poor" : "") + '">' + p + '%</td>'; }).join("") + '</tr>';
    }).join("") + '<tr><td><b>Score (average)</b></td>' + D.registries.map(function (r) { return '<td class="num"><b>' + r.quality_score + '</b></td>'; }).join("") + '</tr>';
    var big = T.participants_biggest;
    app.innerHTML = '<h1>Registration integrity</h1><p class="lede">Publication is one test. These checks ask how trials were registered, how complete the registry records are, and how many participants are affected.</p>' +

      '<h2>1. Trials registered after they started</h2>' +
      '<p>A trial should be registered before the first participant is enrolled. Registering later lets outcomes be chosen after data are seen. This compares the registration date with the date of first enrolment in each record.</p>' +
      '<div class="grid kpis">' + kpi(fmt(T.late), "Registered after first enrolment", true) + kpi(T.pct_late + "%", "Of the " + fmt(T.dated) + " trials with both dates", true) + kpi(fmt(T.late_over_year), "More than one year late", true) + '</div>' +
      '<div class="tablewrap"><table><thead><tr><th>Registry</th><th class="num">Trials with both dates</th><th class="num">Registered late</th><th class="num">% late</th><th class="num">Median days late</th><th class="num">Over 1 year late</th></tr></thead><tbody>' + lateRows + '</tbody></table></div>' +
      '<p style="margin-top:10px"><a class="btn ghost" href="#/trials?flag=late">See the late-registered trials</a><a class="btn ghost" href="#/trials?flag=late365">More than a year late</a></p>' +
      '<p class="muted small">Dates are as entered by the registrant and shown in the WHO copy of the record. Some registries accept observational studies and completed studies, where late registration is permitted.</p>' +

      '<h2>2. Registry record quality</h2>' +
      '<p>Nine basic items, scored as the share of trials where the item is present in the WHO ICTRP copy of the record. The score is the simple average.</p>' +
      '<div class="tablewrap"><table><thead><tr><th>Item</th>' + qHead + '</tr></thead><tbody>' + qRows + '</tbody></table></div>' +
      '<p class="muted small">An item can be present in the national registry but missing from the WHO copy; that still limits what the world can see.</p>' +

      '<h2>3. Reporting clock</h2>' +
      '<p><b>' + fmt(T.overdue) + '</b> trials are past their reporting due date with no paper and no results on the registry. The due date is 24 months after the recorded completion date. Where no completion date is recorded, it is 36 months after the later of first enrolment and registration.</p>' +
      '<p><a class="btn ghost" href="#/trials?flag=overdue">See the overdue trials</a></p>' +

      '<h2>4. Participants</h2>' +
      '<p>Trials with no paper and no registry results planned to enrol <b>' + fmt(T.participants_unreported) + '</b> participants across ' + fmt(T.participants_trials) + ' trials (median ' + fmt(T.participants_median) + ' per trial).' +
      (big ? ' The largest single trial, <a href="#/trial/' + encodeURIComponent(big.id) + '">' + esc(big.id) + '</a>, planned ' + fmt(big.target) + '.' : '') + '</p>' +
      '<p class="muted small">This is the planned sample size at registration. Actual enrolment may be lower, and some trials never started.</p>' +
      riskSection();
  }
  function riskSection() {
    var R = D.risk_model;
    if (!R || !R.factors) return "";
    var rows = R.factors.map(function (f) {
      return '<tr><td>' + esc(f.label) + '</td><td class="num">' + f.n + '</td><td class="num">' + f.pct_no_paper + '%</td><td class="num"><b>' + f.or + '</b></td><td class="num">' + f.lo + ' to ' + f.hi + '</td></tr>';
    }).join("");
    return '<h2>5. Which trials are more likely to have no paper</h2><p>' + esc(R.summary) + '</p>' +
      '<div class="tablewrap"><table><thead><tr><th>Factor</th><th class="num">Trials</th><th class="num">% no paper</th><th class="num">Adjusted odds ratio</th><th class="num">95% interval</th></tr></thead><tbody>' + rows + '</tbody></table></div>' +
      '<p class="muted small">' + esc(R.note) + '</p>';
  }

  // ------------------------------------------------------------ history
  var hreg = "";
  function history() {
    var H = D.history;
    var regs = H.regs || [];
    var yearsAll = [];
    H.years.forEach(function (r) { if (yearsAll.indexOf(r.year) < 0) yearsAll.push(r.year); });
    yearsAll.sort();
    var cell = function (code, year, key) {
      var r = H.years.filter(function (x) { return x.reg === code && x.year === year; })[0];
      if (!r) return '<td class="num muted">—</td>';
      var v = r[key];
      return '<td class="num">' + (v == null ? '—' : '<b>' + v + '%</b>') + '<div class="muted small">' + fmt(r.n) + '</div></td>';
    };
    var pivot = function (key) {
      return '<div class="tablewrap"><table><thead><tr><th>Year registered</th>' + regs.map(function (g) { return '<th class="num">' + esc(g.code) + '<div class="small">' + esc(g.country) + '</div></th>'; }).join("") + '</tr></thead><tbody>' +
        yearsAll.map(function (y) { return '<tr><td><b>' + y + '</b></td>' + regs.map(function (g) { return cell(g.code, y, key); }).join("") + '</tr>'; }).join("") + '</tbody></table></div>';
    };
    if (!hreg || !regs.some(function (g) { return g.code === hreg; })) hreg = regs.length ? regs[0].code : "";
    app.innerHTML = '<h1>Registry history</h1><p class="lede">Year by year across Asian registries: how many registered trials have a paper that cites the registry ID, and how many were registered after enrolment began.</p>' +
      '<div class="note">' + liveStatus() + '</div>' +
      '<div class="note">' + fmt(H.n) + ' trials: every trial ID registered from 2015 to 2022 in CTRI (India), UMIN-CTR (Japan), CRiS (Korea) and TCTR (Thailand), and from 2018 to 2022 in ChiCTR (China), the year it moved to its current numbering. Rows for 2014 and 2023 are part-years at the edges of the collection. Newer years have had less time to publish, so their share with no paper is higher for that reason alone. Figures are not yet hand-checked.</div>' +
      '<div class="grid kpis">' + kpi(fmt(H.n), "Trials collected") + regs.map(function (g) { return kpi(fmt(g.n), esc(g.code) + " · " + esc(g.country)); }).join("") + '</div>' +
      '<h2>No paper found</h2><p class="muted small">Share of trials with no journal paper citing the registry ID. The small number is the count of trials.</p>' + pivot("pct_no_paper") +
      '<h2>Registered after enrolment began</h2><p class="muted small">Share of trials whose registration date is later than the date of first enrolment.</p>' + pivot("pct_late") +
      '<h2>By month</h2><div class="filters"><select id="hreg">' + regs.map(function (g) { return '<option value="' + esc(g.code) + '">' + esc(g.code) + ' (' + esc(g.country) + ')</option>'; }).join("") + '</select></div><div id="hrows"></div>' +
      '<p class="muted small" style="margin-top:10px">Download: <a href="api/history.json">api/history.json</a>. Raw records are in the <a href="' + REPO + '/tree/main/data/history">GitHub history folder</a>.</p>';
    var draw = function () {
      var rows = H.months.filter(function (r) { return r.reg === hreg; }).reverse().map(function (r) {
        return '<tr><td>' + esc(r.month) + '</td><td class="num">' + fmt(r.n) + '</td><td class="num">' + fmt(r.with_paper) + '</td><td class="num"><b>' + r.pct_no_paper + '%</b>' + pctBar(r.pct_no_paper) + '</td><td class="num">' + (r.pct_late == null ? '—' : r.pct_late + '%') + '</td><td class="num">' + fmt(r.industry) + '</td></tr>';
      }).join("");
      document.getElementById("hrows").innerHTML = '<div class="tablewrap"><table><thead><tr><th>Month registered</th><th class="num">Trials</th><th class="num">Paper found</th><th class="num">% no paper</th><th class="num">% registered late</th><th class="num">Industry trials</th></tr></thead><tbody>' + rows + '</tbody></table></div>';
    };
    var sel = document.getElementById("hreg");
    if (sel) { sel.value = hreg; sel.addEventListener("change", function (e) { hreg = e.target.value; draw(); }); draw(); }
  }

  // ------------------------------------------------------------ trial table
  function resetTrialFilters() { state.q = ""; state.reg = ""; state.status = ""; state.sponsor = ""; state.tag = ""; state.ec = ""; state.flag = ""; state.page = 0; }

  function filtered() {
    var q = state.q.trim().toLowerCase();
    var list = D.trials.filter(function (t) {
      if (state.reg && t.reg !== state.reg) return false;
      if (state.sponsor && t.sponsor_key !== state.sponsor) return false;
      if (state.tag && t.tags.indexOf(state.tag) < 0) return false;
      if (state.ec && !t.ethics.some(function (e) { return e.key === state.ec; })) return false;
      if (state.flag && !hasFlag(t, state.flag)) return false;
      if (state.status && statusKey(t) !== state.status) return false;
      if (q && (t.id + " " + t.title + " " + t.sponsor + " " + t.investigator + " " + t.conditions.join(" ") + " " + t.paper_title).toLowerCase().indexOf(q) < 0) return false;
      return true;
    });
    var k = state.sort, d = state.dir;
    list.sort(function (a, b) {
      var x = a[k], y = b[k];
      if (k === "status") { x = statusKey(a); y = statusKey(b); }
      if (x == null) x = ""; if (y == null) y = "";
      if (typeof x === "string") { x = x.toLowerCase(); y = String(y).toLowerCase(); }
      return (x > y ? 1 : x < y ? -1 : 0) * d;
    });
    return list;
  }

  function trialTable(el, opt) {
    opt = opt || {};
    var regOpts = '<option value="">All registries</option>' + D.registries.filter(function (r) { return r.n; }).map(function (r) {
      return '<option value="' + r.code + '">' + r.code + ' (' + esc(r.country) + ')</option>';
    }).join("");
    var tagOpts = '<option value="">All health areas</option>' + D.conditions.map(function (c) { return '<option value="' + esc(c.tag) + '">' + esc(c.tag) + '</option>'; }).join("");
    el.innerHTML = '<div class="filters noprint">' +
      '<input id="q" type="search" placeholder="Search trial ID, title, sponsor, investigator or condition" value="' + esc(state.q) + '">' +
      (opt.lockReg ? "" : '<select id="reg">' + regOpts + '</select>') +
      (opt.lockTag ? "" : '<select id="tag">' + tagOpts + '</select>') +
      '<select id="st"><option value="">Any result</option><option value="none">No paper found</option><option value="paper">Paper found</option><option value="registry">Results on registry</option><option value="possible">Possible paper, unverified</option><option value="preprint">Preprint only</option></select>' +
      '<select id="fl"><option value="">Any flag</option><option value="late">Registered late</option><option value="late365">Over 1 year late</option><option value="overdue">Overdue</option><option value="traditional">Traditional medicine</option></select>' +
      '</div><div id="rows"></div>';
    var sel = function (id, key) {
      var n = document.getElementById(id); if (!n) return;
      n.value = state[key];
      n.addEventListener("change", function (e) { state[key] = e.target.value; state.page = 0; draw(); });
    };
    sel("reg", "reg"); sel("tag", "tag"); sel("st", "status"); sel("fl", "flag");
    document.getElementById("q").addEventListener("input", function (e) { state.q = e.target.value; state.page = 0; draw(); });
    draw();

    function draw() {
      var list = filtered(), pages = Math.max(1, Math.ceil(list.length / PER));
      if (state.page >= pages) state.page = pages - 1;
      var slice = list.slice(state.page * PER, state.page * PER + PER);
      var body = slice.map(function (t) {
        return '<tr><td><a href="' + trialUrl(t) + '"><b>' + esc(t.id) + '</b></a><div class="muted small">' + esc(t.reg) + '</div></td>' +
          '<td>' + (t.title ? esc(t.title) : '<span class="muted">—</span>') + '</td>' +
          (opt.hideSponsor ? '' : '<td>' + sponsorLink(t) + '</td>') +
          '<td>' + status(t) + (t.first_year ? '<div class="muted small">first paper ' + t.first_year + '</div>' : '') + '<div>' + flags(t) + '</div></td></tr>';
      }).join("") || '<tr><td colspan="4" class="muted">No trials match these filters.</td></tr>';
      var rows = document.getElementById("rows");
      rows.innerHTML = '<p class="muted small">' + fmt(list.length) + ' trials <a href="#" id="dl" class="noprint">· download these as CSV</a></p><div class="tablewrap"><table><thead><tr>' +
        '<th class="sort" data-k="id">Trial ID</th><th class="sort" data-k="title">Trial title</th>' +
        (opt.hideSponsor ? '' : '<th class="sort" data-k="sponsor">Sponsor</th>') +
        '<th class="sort" data-k="status">Result and flags</th></tr></thead><tbody>' + body + '</tbody></table></div>' + pager("t", state.page, pages);
      bindSort(rows, state, draw, "id");
      bindPager("t", state, draw);
      document.getElementById("dl").addEventListener("click", function (e) { e.preventDefault(); downloadCsv("clinitally-trials.csv", list); });
    }
  }
  function pager(p, page, pages) {
    return '<div class="pager noprint"><button id="' + p + 'pv"' + (page ? "" : " disabled") + '>Previous</button><span>Page ' + (page + 1) + ' of ' + pages + '</span><button id="' + p + 'nx"' + (page < pages - 1 ? "" : " disabled") + '>Next</button></div>';
  }
  function bindPager(p, st, draw) {
    document.getElementById(p + "pv").addEventListener("click", function () { st.page--; draw(); });
    document.getElementById(p + "nx").addEventListener("click", function () { st.page++; draw(); });
  }
  function bindSort(el, st, draw, textKey) {
    var ths = el.querySelectorAll("th.sort");
    for (var i = 0; i < ths.length; i++) ths[i].addEventListener("click", function () {
      var k = this.getAttribute("data-k");
      if (st.sort === k) st.dir = -st.dir; else { st.sort = k; st.dir = (k === textKey || k === "title" || k === "sponsor" || k === "status") ? 1 : -1; }
      draw();
    });
  }

  function trials(query) {
    resetTrialFilters();
    if (query && query.flag) state.flag = query.flag;
    if (query && query.status) state.status = query.status;
    app.innerHTML = '<h1>All trials</h1><p class="lede">Every trial in this release, with its sponsor, what the literature search found, and registration flags.</p><div id="tbl"></div>';
    trialTable(document.getElementById("tbl"), {});
  }

  // ------------------------------------------------------------ trial page
  function row(label, val) { return '<dt>' + label + '</dt><dd>' + (val || '<span class="muted">—</span>') + '</dd>'; }
  function list(items) { return items && items.length ? items.map(esc).join("<br>") : ""; }

  function trial(id) {
    var t = D.trials.filter(function (x) { return x.id === id; })[0];
    if (!t) { notFound(); return; }
    var r = regOf(t.reg);
    var timing = t.late_days == null ? "" : (t.late ? '<b class="bad">Registered ' + fmt(t.late_days) + ' days after first enrolment</b>' : 'Registered on or before first enrolment');
    var due = t.due_date ? esc(t.due_date) + (t.overdue_days > 0 ? ' · <b class="bad">' + fmt(t.overdue_days) + ' days overdue</b>' : '') + '<div class="muted small">' + esc(t.due_basis) + '</div>' : "";
    var possible = t.possible ? '<div class="note"><b>Possible paper, unverified.</b> A paper with a similar title' + (t.possible.author_match ? ' and a matching investigator name' : '') + ' was found: "' + esc(t.possible.title) + '" (' + esc(String(t.possible.year || "")) + '). ' +
      (t.possible.pmid ? '<a href="https://europepmc.org/abstract/MED/' + esc(t.possible.pmid) + '" target="_blank" rel="noopener">Open in Europe PMC</a>. ' : '') + 'It does not cite the registry ID, so it has not been counted.</div>' : "";
    var corr = t.correction ? '<div class="note"><b>Reported by a reader and verified on ' + esc(t.correction.verified_on) + ':</b> ' + esc(t.correction.kind) + ' · <a href="' + esc(t.correction.link) + '" target="_blank" rel="noopener">link</a></div>' : "";
    var ec = t.ethics.length ? t.ethics.map(function (e) { return '<a href="#/committee/' + encodeURIComponent(e.key) + '">' + esc(e.name) + '</a>' + (e.date ? ' <span class="muted small">(' + esc(e.date) + ')</span>' : ''); }).join("<br>") : "";
    app.innerHTML = '<p class="small"><a href="#/registry/' + t.reg + '">← ' + esc(t.reg) + ' trials</a></p>' +
      '<h1>' + esc(t.id) + '</h1>' + (t.title ? '<p class="lede">' + esc(t.title) + '</p>' : '') + '<p>' + status(t) + ' ' + flags(t) + '</p>' + corr + possible +
      '<div class="grid two">' +
      '<div class="card"><h3>Registration</h3><dl class="dl">' +
      row("Registry", esc(r.name) + ' (' + esc(r.country) + ')') +
      row("Sponsor", sponsorLink(t)) +
      row("Sponsor type", esc(t.sponsor_type)) +
      row("Scientific contact", esc(t.investigator) + (t.affiliation ? '<div class="muted small">' + esc(t.affiliation) + (t.place ? ', ' + esc(t.place) : '') + '</div>' : '')) +
      row("Date registered", esc(t.reg_date)) +
      row("First enrolment", esc(t.enrol_date)) +
      row("Registration timing", timing) +
      row("Recruitment status", esc(t.status)) +
      row("Study type", esc(t.study_type) + (t.design ? '<div class="muted small">' + esc(t.design) + '</div>' : '')) +
      row("Phase", esc(t.phase)) +
      row("Planned sample size", t.target ? fmt(t.target) : "") +
      row("Countries", t.countries.length > 6 ? t.countries.length + " countries" : esc(t.countries.join(", "))) +
      row("Ethics approval", ec) +
      '</dl></div>' +
      '<div><div class="card"><h3>Results</h3><dl class="dl">' +
      row("Journal papers citing the ID", fmt(t.journal_hits)) +
      row("Preprints citing the ID", fmt(t.preprint_hits)) +
      row("First paper year", t.first_year ? String(t.first_year) : "") +
      row("Example paper", esc(t.paper_title)) +
      row("Results on the registry", t.registry_results ? "Marked as available" + (t.results_url ? ' · <a href="' + esc(t.results_url) + '" target="_blank" rel="noopener">link</a>' : '') : "None recorded") +
      row("Completion date", esc(t.completion_date)) +
      row("Reporting due", due) +
      '</dl></div>' +
      '<div class="card" style="margin-top:16px"><h3>What was registered</h3><dl class="dl">' +
      row("Scientific title", esc(t.sci_title)) +
      row("Conditions", list(t.conditions)) +
      row("Health areas", t.tags.map(function (g) { return '<a href="#/condition/' + encodeURIComponent(g) + '">' + esc(g) + '</a>'; }).join(", ")) +
      row("Interventions", list(t.interventions)) +
      row("Primary outcome", list(t.primary_outcomes)) +
      '</dl>' + (t.paper ? '<p class="muted small" style="margin-top:10px">Compare the registered primary outcome above with the outcome reported in the paper. Differences can signal outcome switching.</p>' : '') + '</div></div></div>' +
      '<p style="margin-top:18px"><a class="btn" href="' + whoUrl(t) + '" target="_blank" rel="noopener">Registry record (WHO ICTRP)</a>' +
      (t.source_url ? '<a class="btn ghost" href="' + esc(t.source_url) + '" target="_blank" rel="noopener">Source registry record</a>' : '') +
      '<a class="btn ghost" href="' + epmcUrl(t) + '" target="_blank" rel="noopener">Search Europe PMC</a></p>' +
      (t.paper ? "" : '<div class="note" style="margin-top:16px">Know of a paper or posted results for this trial? <a href="' + issueUrl("Result found for " + t.id) + '">Report it here</a> and it will be checked and added.</div>');
  }

  // ------------------------------------------------------------ data, report, method, about
  function dataPage() {
    var files = [["api/summary.json", "Headline totals"], ["api/registries.json", "Per-registry results, late registration and quality scores"], ["api/sponsors.json", "Per-sponsor results"],
      ["api/conditions.json", "Per health area results"], ["api/ethics_committees.json", "Per ethics committee results"], ["api/trials.json", "Every trial with all fields"], ["api/trials.csv", "Every trial, spreadsheet format"],
      ["api/history.json", "Registry history by registry, year and month"], ["api/new_papers.json", "Papers found by the weekly re-check, with the date found"]];
    var newly = D.newly_found.length ? '<div class="tablewrap"><table><thead><tr><th>Found on</th><th>Trial</th><th>Paper</th><th class="num">Published</th></tr></thead><tbody>' + D.newly_found.map(function (n) {
      var link = n.in_pilot ? '#/trial/' + encodeURIComponent(n.id) : 'https://europepmc.org/search?query=' + encodeURIComponent('"' + n.id.replace("JPRN-", "") + '"');
      return '<tr><td>' + esc(n.found_on) + '</td><td><a href="' + link + '"' + (n.in_pilot ? '' : ' target="_blank" rel="noopener"') + '>' + esc(n.id) + '</a></td><td>' + esc(n.paper_title) + '</td><td class="num">' + esc(n.first_year || "") + '</td></tr>';
    }).join("") + '</tbody></table></div><p class="muted small">The 100 most recent finds. Full list: <a href="api/new_papers.json">api/new_papers.json</a>.</p>' : '<p class="muted">The weekly re-check has found no new papers yet.</p>';
    app.innerHTML = '<h1>Data and API</h1><p class="lede">Everything on this site is open. Use it in your own research, audits or reporting.</p>' +
      '<h2>Download or call the data</h2><div class="tablewrap"><table><thead><tr><th>File</th><th>What it holds</th></tr></thead><tbody>' + files.map(function (f) {
        return '<tr><td><a href="' + f[0] + '"><code>' + SITE + '/' + f[0] + '</code></a></td><td>' + f[1] + '</td></tr>';
      }).join("") + '</tbody></table></div>' +
      '<p class="muted small" style="margin-top:10px">These are plain files with stable addresses, updated whenever the site data is rebuilt. No key or sign-up is needed. Raw search files are in the <a href="' + REPO + '/tree/main/data">GitHub data folder</a>.</p>' +
      '<h2>Newly found papers</h2><div class="note">' + liveStatus() + '</div>' + newly +
      '<h2>Cite</h2><div class="card"><p>Rao M., Jaideep. CliniTally: Asia\'s first live tracker of unreported clinical trial results. Zenodo. <a href="https://doi.org/10.5281/zenodo.25099724">https://doi.org/10.5281/zenodo.25099724</a></p><p class="muted small">Licence: MIT. A Zenodo DOI will be added at the first full release.</p></div>';
  }

  function report() {
    app.innerHTML = '<h1>Report or publish a result</h1><p class="lede">CliniTally is meant to be corrected. If a trial here has results, tell us and the record will be updated.</p>' +
      '<div class="grid two">' +
      '<div class="card"><h3>1. Report a paper or posted results</h3><p>Use the short form. Give the trial ID and a link to the paper, the registry results or the preprint.</p><p><a class="btn" href="' + issueUrl("Result found for <trial ID>") + '">Open the report form</a></p><p class="muted small">The form is on GitHub and needs a free GitHub account. Each report is checked against the link before the trial page changes.</p></div>' +
      '<div class="card"><h3>2. What happens next</h3><p>A verified report is added to the public corrections file. The trial page then shows the result with the date it was verified, and the sponsor\'s figures update at the next rebuild.</p><p><a href="' + REPO + '/blob/main/data/corrections.csv">See the corrections file</a></p></div>' +
      '</div>' +
      '<h2>Results never written up?</h2>' +
      '<p>Many trials here were completed but never reported, often thesis work. Unreported results still help patients and reviewers. Two routes need little time:</p>' +
      '<div class="grid two">' +
      '<div class="card"><h3>Post results on the registry</h3><p>Most registries let the registrant add a results summary to the trial record. This is free and counts as reporting under the WHO standard.</p></div>' +
      '<div class="card"><h3>Write a short results report</h3><p>A brief report can follow this outline:</p><ol><li>Trial ID, title, sponsor and dates</li><li>Participants: planned, enrolled, analysed</li><li>Registered primary outcome, with the result and a confidence interval</li><li>Secondary outcomes, in the registered order</li><li>Harms</li><li>Changes from the registered plan, with reasons</li><li>Why the trial stopped, if it stopped early</li></ol></div>' +
      '</div>';
  }

  function method() {
    app.innerHTML = '<h1>Method</h1><p class="lede">How each trial is checked, and the limits of this release.</p>' +
      '<div class="grid two">' +
      '<div class="card"><h3>1. Build the cohort</h3><p>Trials registered between 1 and 31 January 2020 were listed from the WHO ICTRP Search Portal. Old records returned by the portal\'s date filter were removed by the date inside the trial ID.</p></div>' +
      '<div class="card"><h3>2. Read each record</h3><p>Each trial\'s WHO ICTRP record supplied the sponsor, titles, dates, status, design, sample size, conditions, interventions, primary outcome, scientific contact, ethics review and results fields.</p></div>' +
      '<div class="card"><h3>3. Search the literature</h3><p>Each registry ID was searched as an exact phrase in Europe PMC. Hits from PubMed or PubMed Central count as papers; preprints are shown separately. Trials with no paper were searched again with spelling variants of the ID.</p></div>' +
      '<div class="card"><h3>4. Look for uncited papers</h3><p>Trials with no paper are also searched by title words and investigator name. A close match is shown as a "possible paper, unverified" and is left out of the counts until checked by hand.</p></div>' +
      '<div class="card"><h3>5. Registration timing</h3><p>A trial is flagged as registered late when its registration date is after its date of first enrolment.</p></div>' +
      '<div class="card"><h3>6. Reporting due date</h3><p>24 months after the recorded completion date. Where no completion date is recorded, 36 months after the later of first enrolment and registration.</p></div>' +
      '<div class="card"><h3>7. Group by sponsor, health area and ethics committee</h3><p>Names are merged when they match after removing case, punctuation and filler words. Sponsor type and health area are assigned from keywords.</p></div>' +
      '<div class="card"><h3>8. Hand-check (in progress)</h3><p>A random sample of "no paper found" trials per registry will be checked by hand. The share found this way becomes the published miss rate.</p></div>' +
      '<div class="card"><h3>9. Registry history</h3><p>Every trial ID in CTRI, UMIN-CTR, CRiS and TCTR registered from 2015 to 2022, and in ChiCTR from 2018 to 2022, was read in number order from its WHO ICTRP record, and each ID was searched as an exact phrase in Europe PMC.</p></div>' +
      '<div class="card"><h3>10. Weekly re-check</h3><p>Every Monday, every trial with no paper found is searched again in Europe PMC, about 25 IDs per query. A query with a journal hit is split in half until the trial is found. Each new find is listed with the date it was found, and the counts update the same day.</p></div>' +
      '</div><h2>Known limits</h2><ul>' +
      '<li>Papers that never print the registry ID are missed unless caught by the title search.</li>' +
      '<li>Chinese- and Japanese-language journals are only partly indexed in Europe PMC.</li>' +
      '<li>The WHO copy of a record can be older than the national registry. CTRI records in the WHO copy were last refreshed in 2021.</li>' +
      '<li>Some January 2020 trials may still be running.</li>' +
      '<li>Sponsor, health area and ethics committee groupings are automatic and can split or merge names wrongly.</li>' +
      '<li>In the January 2020 pilot, ChiCTR, UMIN and IRCT figures come from random samples, and Korea (CRiS) is covered in the Registry history only.</li>' +
      '<li>jRCT (Japan), IRCT (Iran) and ChiCTR trials registered before 2018 are outside the Registry history.</li></ul>' +
      '<p><a href="' + REPO + '/blob/main/docs/pilot-method-jan2020.md">Method note on GitHub</a></p>';
  }

  function about() {
    app.innerHTML = '<h1>About CliniTally</h1>' +
      '<p class="lede">CliniTally is Asia\'s first live tracker of unreported clinical trial results, built by Dr. Jaideep Rao M., MBBS, MD Community Medicine.</p>' +
      '<div class="grid two"><div class="card"><h3>Who it is for</h3><p>Research-integrity researchers, registries and regulators, ethics committees, journal editors, systematic reviewers, patient groups and journalists.</p></div>' +
      '<div class="card"><h3>Open by design</h3><p>All code and data are on <a href="' + REPO + '">GitHub</a> under the MIT License. See <a href="#/data">Data and API</a>.</p></div>' +
      '<div class="card"><h3>Corrections</h3><p>Found a paper we missed? <a href="#/report">Report a result</a>.</p></div></div>' +
      '<h2>Contact</h2><p><a href="https://orcid.org/0009-0003-7421-8280">ORCID 0009-0003-7421-8280</a> · <a href="https://jaideeprao.com">jaideeprao.com</a></p>';
  }

  function notFound() { app.innerHTML = '<h1>Page not found</h1><p><a href="#/">Back to overview</a></p>'; }

  function route() {
    var raw = location.hash.replace(/^#\/?/, "");
    var qs = {};
    var qi = raw.indexOf("?");
    if (qi >= 0) { raw.slice(qi + 1).split("&").forEach(function (p) { var kv = p.split("="); qs[kv[0]] = decodeURIComponent(kv[1] || ""); }); raw = raw.slice(0, qi); }
    var h = decodeURIComponent(raw);
    var parts = h.split("/");
    var rest = parts.slice(1).join("/");
    setNav(parts[0]);
    window.scrollTo(0, 0);
    if (parts[0] === "") overview();
    else if (parts[0] === "registries") registries();
    else if (parts[0] === "registry") registry(parts[1]);
    else if (parts[0] === "sponsors") sponsors();
    else if (parts[0] === "sponsor") sponsor(rest);
    else if (parts[0] === "conditions") conditions();
    else if (parts[0] === "condition") condition(rest);
    else if (parts[0] === "ethics") ethics();
    else if (parts[0] === "committee") committee(rest);
    else if (parts[0] === "integrity") integrity();
    else if (parts[0] === "history") history();
    else if (parts[0] === "trials") trials(qs);
    else if (parts[0] === "trial") trial(rest);
    else if (parts[0] === "data") dataPage();
    else if (parts[0] === "report") report();
    else if (parts[0] === "method") method();
    else if (parts[0] === "about") about();
    else notFound();
  }

  fetch("assets/data.json").then(function (r) { return r.json(); }).then(function (d) {
    D = d;
    var pc = d.paper_check || {};
    document.getElementById("gen").textContent = "Data updated " + d.generated + (pc.last_full_check ? " · Papers re-checked weekly, last full check " + pc.last_full_check : " · Papers re-checked weekly");
    window.addEventListener("hashchange", route);
    route();
  }).catch(function () { app.innerHTML = '<p>Could not load data.</p>'; });
})();
