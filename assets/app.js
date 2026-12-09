(function () {
  "use strict";
  var D = null;
  var app = document.getElementById("app");
  var REPO = "https://github.com/jaideeprao22/CliniTally";
  var state = { q: "", reg: "", status: "", page: 0, sort: "id", dir: 1 };
  var PER = 50;

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function fmt(n) { return Number(n).toLocaleString("en-US"); }
  function regOf(code) { return D.registries.filter(function (r) { return r.code === code; })[0]; }
  function whoUrl(t) { return "https://trialsearch.who.int/Trial2.aspx?TrialID=" + encodeURIComponent(t.who); }
  function epmcUrl(t) { return "https://europepmc.org/search?query=" + encodeURIComponent('"' + t.id + '"'); }
  function trialUrl(t) { return "#/trial/" + encodeURIComponent(t.id); }
  function status(t) {
    if (t.paper) return '<span class="pill ok">Paper found</span>';
    if (t.preprint_hits > 0) return '<span class="pill pre">Preprint only</span>';
    return '<span class="pill no">No paper found</span>';
  }
  function statusKey(t) { return t.paper ? "paper" : (t.preprint_hits > 0 ? "preprint" : "none"); }

  function setNav(route) {
    var links = document.querySelectorAll("#nav a");
    for (var i = 0; i < links.length; i++) {
      var h = links[i].getAttribute("href").replace("#/", "");
      links[i].className = (h === route || (h === "" && route === "")) ? "on" : "";
    }
  }

  function bars(regs) {
    return '<div class="bars">' + regs.filter(function (r) { return r.n; }).map(function (r) {
      var np = r.pct_no_paper, p = r.pct_paper;
      return '<div class="bar-row"><div class="name"><a href="#/registry/' + r.code + '">' + esc(r.code) + '</a><small>' +
        esc(r.country) + ' · ' + fmt(r.n) + ' trials</small></div>' +
        '<div class="bar" role="img" aria-label="' + np + '% with no paper found"><div class="np" style="width:' + np + '%"></div><div class="p" style="width:' + p + '%"></div></div>' +
        '<div class="pct">' + np + '%</div></div>';
    }).join("") + '</div><div class="legend"><span><i class="sw" style="background:var(--bad)"></i>No paper found</span>' +
      '<span><i class="sw" style="background:var(--accent)"></i>Paper cites the registry ID</span></div>';
  }

  function overview() {
    var T = D.totals;
    var sorted = D.registries.slice().sort(function (a, b) { return (b.pct_no_paper || 0) - (a.pct_no_paper || 0); });
    app.innerHTML =
      '<h1>How many registered clinical trials in Asia have a published paper?</h1>' +
      '<p class="lede">CliniTally takes every trial in a registry cohort and searches the literature for a journal paper that cites its registry ID. ' +
      'This first release covers ' + T.registries + ' registries in 5 countries for trials registered in January 2020.</p>' +
      '<div class="grid kpis">' +
      '<div class="card kpi"><div class="v">' + fmt(T.n) + '</div><div class="l">Trials checked</div></div>' +
      '<div class="card kpi"><div class="v">' + fmt(T.with_paper) + '</div><div class="l">With a paper citing the trial ID</div></div>' +
      '<div class="card kpi hl"><div class="v">' + T.pct_no_paper + '%</div><div class="l">No paper found after about 5 years</div></div>' +
      '<div class="card kpi"><div class="v">' + T.registries + '</div><div class="l">Registries in this release</div></div>' +
      '</div>' +
      '<div class="card"><h3>No paper found, by registry</h3><p class="muted small">Share of trials registered in January 2020 with no journal paper citing the registry ID.</p>' + bars(sorted) + '</div>' +
      '<h2>What the numbers mean</h2>' +
      '<div class="grid two">' +
      '<div class="card"><h3>What counts as a paper</h3><p>A journal article in PubMed or PubMed Central, found through Europe PMC, that names the trial\'s registry ID. A second search tries common spelling variants of each ID.</p></div>' +
      '<div class="card"><h3>Why these are upper bounds</h3><p>Papers that never print the registry ID are missed, and some national-language journals are only partly indexed. A hand-check of a random sample is under way and will set a published miss rate per registry.</p></div>' +
      '</div>' +
      '<p style="margin-top:20px"><a class="btn" href="#/trials">Browse all ' + fmt(T.n) + ' trials</a><a class="btn ghost" href="#/method">Read the method</a></p>';
  }

  function registries() {
    var rows = D.registries.map(function (r) {
      return '<tr><td><a href="#/registry/' + r.code + '"><b>' + esc(r.code) + '</b></a><div class="muted small">' + esc(r.name) + '</div></td>' +
        '<td>' + esc(r.country) + '</td><td class="num">' + (r.n ? fmt(r.n) : "—") + '</td>' +
        '<td class="num">' + (r.n ? fmt(r.with_paper) : "—") + '</td>' +
        '<td class="num">' + (r.n ? fmt(r.no_paper) : "—") + '</td>' +
        '<td class="num"><b>' + (r.n ? r.pct_no_paper + "%" : "—") + '</b></td></tr>';
    }).join("");
    app.innerHTML = '<h1>Registry league table</h1><p class="lede">Trials registered in January 2020, by registry.</p>' +
      '<div class="tablewrap"><table><thead><tr><th>Registry</th><th>Country</th><th class="num">Trials</th><th class="num">Paper found</th><th class="num">No paper found</th><th class="num">% no paper</th></tr></thead><tbody>' + rows + '</tbody></table></div>' +
      '<p class="muted small" style="margin-top:12px">CTRI, jRCT and TCTR cover every trial the WHO portal returned for the month. ChiCTR, UMIN and IRCT are random samples (fixed seed). Korea\'s CRiS is being added.</p>' +
      '<div class="card" style="margin-top:20px"><h3>Compare visually</h3>' + bars(D.registries) + '</div>';
  }

  function registry(code) {
    var r = regOf(code);
    if (!r) { notFound(); return; }
    state.reg = code; state.page = 0;
    app.innerHTML = '<p class="small"><a href="#/registries">← All registries</a></p>' +
      '<h1>' + esc(r.code) + ': ' + esc(r.name) + '</h1><p class="lede">' + esc(r.country) + ' · trials registered in January 2020</p>' +
      '<div class="grid kpis">' +
      '<div class="card kpi"><div class="v">' + fmt(r.n) + '</div><div class="l">Trials checked</div></div>' +
      '<div class="card kpi"><div class="v">' + fmt(r.with_paper) + '</div><div class="l">Paper found (' + r.pct_paper + '%)</div></div>' +
      '<div class="card kpi hl"><div class="v">' + r.pct_no_paper + '%</div><div class="l">No paper found</div></div>' +
      '<div class="card kpi"><div class="v">' + fmt(r.preprint_only) + '</div><div class="l">Preprint only</div></div>' +
      '</div><div id="tbl"></div>';
    trialTable(document.getElementById("tbl"), true);
  }

  function filtered() {
    var q = state.q.trim().toLowerCase();
    var list = D.trials.filter(function (t) {
      if (state.reg && t.reg !== state.reg) return false;
      if (state.status && statusKey(t) !== state.status) return false;
      if (q && (t.id + " " + t.paper_title).toLowerCase().indexOf(q) < 0) return false;
      return true;
    });
    var k = state.sort, d = state.dir;
    list.sort(function (a, b) {
      var x = a[k], y = b[k];
      if (k === "status") { x = statusKey(a); y = statusKey(b); }
      if (x == null) x = ""; if (y == null) y = "";
      return (x > y ? 1 : x < y ? -1 : 0) * d;
    });
    return list;
  }

  function trialTable(el, lockReg) {
    var regOpts = '<option value="">All registries</option>' + D.registries.filter(function (r) { return r.n; }).map(function (r) {
      return '<option value="' + r.code + '"' + (state.reg === r.code ? " selected" : "") + '>' + r.code + ' (' + esc(r.country) + ')</option>';
    }).join("");
    el.innerHTML = '<div class="filters">' +
      '<input id="q" type="search" placeholder="Search by trial ID or paper title" value="' + esc(state.q) + '">' +
      (lockReg ? "" : '<select id="reg">' + regOpts + '</select>') +
      '<select id="st"><option value="">Any result</option><option value="none">No paper found</option><option value="paper">Paper found</option><option value="preprint">Preprint only</option></select>' +
      '</div><div id="rows"></div>';
    document.getElementById("st").value = state.status;
    document.getElementById("q").addEventListener("input", function (e) { state.q = e.target.value; state.page = 0; draw(); });
    document.getElementById("st").addEventListener("change", function (e) { state.status = e.target.value; state.page = 0; draw(); });
    if (!lockReg) document.getElementById("reg").addEventListener("change", function (e) { state.reg = e.target.value; state.page = 0; draw(); });
    draw();

    function draw() {
      var list = filtered(), pages = Math.max(1, Math.ceil(list.length / PER));
      if (state.page >= pages) state.page = pages - 1;
      var slice = list.slice(state.page * PER, state.page * PER + PER);
      var body = slice.map(function (t) {
        return '<tr><td><a href="' + trialUrl(t) + '"><b>' + esc(t.id) + '</b></a></td><td>' + esc(t.reg) + '</td><td>' + status(t) + '</td>' +
          '<td class="num">' + (t.first_year || "—") + '</td><td>' + (t.paper_title ? esc(t.paper_title) : '<span class="muted">—</span>') + '</td></tr>';
      }).join("") || '<tr><td colspan="5" class="muted">No trials match these filters.</td></tr>';
      var rows = document.getElementById("rows");
      rows.innerHTML = '<p class="muted small">' + fmt(list.length) + ' trials</p><div class="tablewrap"><table><thead><tr>' +
        '<th class="sort" data-k="id">Trial ID</th><th class="sort" data-k="reg">Registry</th><th class="sort" data-k="status">Result</th>' +
        '<th class="sort num" data-k="first_year">First paper year</th><th>Paper title</th></tr></thead><tbody>' + body + '</tbody></table></div>' +
        '<div class="pager"><button id="pv"' + (state.page ? "" : " disabled") + '>Previous</button><span>Page ' + (state.page + 1) + ' of ' + pages + '</span>' +
        '<button id="nx"' + (state.page < pages - 1 ? "" : " disabled") + '>Next</button></div>';
      var ths = rows.querySelectorAll("th.sort");
      for (var i = 0; i < ths.length; i++) ths[i].addEventListener("click", function () {
        var k = this.getAttribute("data-k");
        if (state.sort === k) state.dir = -state.dir; else { state.sort = k; state.dir = 1; }
        draw();
      });
      document.getElementById("pv").addEventListener("click", function () { state.page--; draw(); });
      document.getElementById("nx").addEventListener("click", function () { state.page++; draw(); });
    }
  }

  function trials() {
    app.innerHTML = '<h1>All trials</h1><p class="lede">Every trial in this release, with what the literature search found.</p>' +
      '<p class="small"><a href="' + REPO + '/tree/main/data/pilot">Download the data (CSV)</a></p><div id="tbl"></div>';
    trialTable(document.getElementById("tbl"), false);
  }

  function trial(id) {
    var t = D.trials.filter(function (x) { return x.id === id; })[0];
    if (!t) { notFound(); return; }
    var r = regOf(t.reg);
    app.innerHTML = '<p class="small"><a href="#/registry/' + t.reg + '">← ' + esc(t.reg) + ' trials</a></p>' +
      '<h1>' + esc(t.id) + '</h1><p>' + status(t) + '</p>' +
      '<div class="card"><dl class="dl">' +
      '<dt>Registry</dt><dd>' + esc(r.name) + ' (' + esc(r.country) + ')</dd>' +
      '<dt>Registered</dt><dd>January 2020</dd>' +
      '<dt>Journal papers citing the ID</dt><dd>' + fmt(t.journal_hits) + '</dd>' +
      '<dt>Preprints citing the ID</dt><dd>' + fmt(t.preprint_hits) + '</dd>' +
      '<dt>First paper year</dt><dd>' + (t.first_year || "—") + '</dd>' +
      '<dt>Example paper</dt><dd>' + (t.paper_title ? esc(t.paper_title) : '<span class="muted">None found</span>') + '</dd>' +
      '</dl></div>' +
      '<p style="margin-top:18px"><a class="btn" href="' + whoUrl(t) + '" target="_blank" rel="noopener">Registry record (WHO ICTRP)</a>' +
      '<a class="btn ghost" href="' + epmcUrl(t) + '" target="_blank" rel="noopener">Search Europe PMC</a></p>' +
      (t.paper ? "" : '<div class="note" style="margin-top:16px">Know of a paper or posted results for this trial? Open an issue on <a href="' + REPO + '/issues/new?title=' + encodeURIComponent("Result found for " + t.id) + '">GitHub</a> and it will be checked and added.</div>');
  }

  function method() {
    app.innerHTML = '<h1>Method</h1><p class="lede">How each trial is checked, and the limits of this release.</p>' +
      '<div class="grid two">' +
      '<div class="card"><h3>1. Build the cohort</h3><p>Trials registered between 1 and 31 January 2020 were listed from the WHO ICTRP Search Portal. Old records returned by the portal\'s date filter were removed by the date inside the trial ID.</p></div>' +
      '<div class="card"><h3>2. Search the literature</h3><p>Each registry ID was searched as an exact phrase in Europe PMC. Hits from PubMed or PubMed Central count as papers; preprints are shown separately.</p></div>' +
      '<div class="card"><h3>3. Second pass</h3><p>Trials with no paper were searched again with hyphen and space variants of the ID, and "UMIN-CTR" forms for Japan. This found one more paper.</p></div>' +
      '<div class="card"><h3>4. Hand-check (in progress)</h3><p>A random sample of "no paper found" trials per registry will be checked by title and investigator name. The share found this way becomes the published miss rate.</p></div>' +
      '</div><h2>Known limits</h2><ul>' +
      '<li>Papers that never print the registry ID are missed.</li>' +
      '<li>Chinese- and Japanese-language journals are only partly indexed in Europe PMC.</li>' +
      '<li>Results posted directly on a registry are not yet counted.</li>' +
      '<li>Some January 2020 trials may still be running.</li>' +
      '<li>ChiCTR, UMIN and IRCT figures come from random samples; Korea (CRiS) is not yet included.</li></ul>' +
      '<p><a href="' + REPO + '/blob/main/docs/pilot-method-jan2020.md">Full method note on GitHub</a></p>';
  }

  function about() {
    app.innerHTML = '<h1>About CliniTally</h1>' +
      '<p class="lede">CliniTally is an open tracker of clinical trial results across Asian trial registries, built by Dr. Jaideep Rao M., MBBS, MD Community Medicine.</p>' +
      '<div class="grid two"><div class="card"><h3>Open by design</h3><p>All code and data are on <a href="' + REPO + '">GitHub</a> under the MIT License. Anyone can reuse, check or extend them.</p></div>' +
      '<div class="card"><h3>Corrections</h3><p>Found a paper we missed? <a href="' + REPO + '/issues">Open an issue</a> with the trial ID and the paper link.</p></div></div>' +
      '<h2>Cite</h2><div class="card"><p>Rao M., Jaideep. CliniTally: clinical trial results across Asian registries (pilot, January 2020 cohort). ' + REPO + '</p><p class="muted small">A Zenodo DOI will be added at the first full release.</p></div>' +
      '<h2>Contact</h2><p><a href="https://orcid.org/0009-0003-7421-8280">ORCID 0009-0003-7421-8280</a> · <a href="https://jaideeprao.com">jaideeprao.com</a></p>';
  }

  function notFound() { app.innerHTML = '<h1>Page not found</h1><p><a href="#/">Back to overview</a></p>'; }

  function route() {
    var h = decodeURIComponent(location.hash.replace(/^#\/?/, ""));
    var parts = h.split("/");
    setNav(parts[0]);
    window.scrollTo(0, 0);
    if (parts[0] !== "registry" && parts[0] !== "trials") { state.reg = ""; }
    if (parts[0] === "") overview();
    else if (parts[0] === "registries") registries();
    else if (parts[0] === "registry") registry(parts[1]);
    else if (parts[0] === "trials") trials();
    else if (parts[0] === "trial") trial(parts.slice(1).join("/"));
    else if (parts[0] === "method") method();
    else if (parts[0] === "about") about();
    else notFound();
  }

  fetch("assets/data.json").then(function (r) { return r.json(); }).then(function (d) {
    D = d;
    document.getElementById("gen").textContent = "Data updated " + d.generated;
    window.addEventListener("hashchange", route);
    route();
  }).catch(function () { app.innerHTML = '<p>Could not load data.</p>'; });
})();
