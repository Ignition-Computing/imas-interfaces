(function () {
  "use strict";

  const app = document.getElementById("app");
  const byId = new Map(CODES.map((c) => [c.id, c]));
  const allIds = [...new Set(CODES.flatMap((c) => [...c.input_paths, ...c.output_paths].map(idsOf)))].sort();

  function idsOf(path) {
    return path.split("/")[0];
  }
  function restOf(path) {
    const i = path.indexOf("/");
    return i === -1 ? "" : path.slice(i + 1);
  }
  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }
  function groupByIds(paths) {
    const groups = new Map();
    for (const p of paths) {
      const ids = idsOf(p);
      if (!groups.has(ids)) groups.set(ids, []);
      groups.get(ids).push(p);
    }
    return [...groups.entries()].sort((a, b) => a[0].localeCompare(b[0]));
  }

  /* ---------------- routing ---------------- */

  function parseHash() {
    const h = location.hash.replace(/^#\/?/, "");
    const [view, ...rest] = h.split("/");
    return { view: view || "overview", rest };
  }

  function navigate(hash) {
    location.hash = hash;
  }

  function setActiveTab(view) {
    document.querySelectorAll(".switch").forEach((btn) => {
      btn.setAttribute("aria-selected", String(btn.dataset.view === view));
    });
  }

  function route() {
    const { view, rest } = parseHash();
    if (view === "detail" && rest[0]) {
      setActiveTab("overview");
      renderDetail(decodeURIComponent(rest[0]));
    } else if (view === "search") {
      setActiveTab("search");
      renderSearch(rest[0] ? decodeURIComponent(rest.join("/")) : "");
    } else if (view === "compare") {
      setActiveTab("compare");
      renderCompare(rest[0] ? decodeURIComponent(rest[0]) : null, rest[1] ? decodeURIComponent(rest[1]) : null);
    } else if (view === "check") {
      setActiveTab("check");
      renderCheck(rest[0] ? decodeURIComponent(rest[0]) : null);
    } else {
      setActiveTab("overview");
      renderOverview();
    }
    window.scrollTo(0, 0);
  }

  window.addEventListener("hashchange", route);
  document.querySelectorAll(".switch").forEach((btn) => {
    btn.addEventListener("click", () => navigate(`/${btn.dataset.view}`));
  });

  /* ---------------- overview ---------------- */

  function renderOverview() {
    const cards = CODES.map((c) => `
      <button class="code-card" data-nav="/detail/${encodeURIComponent(c.id)}">
        <span class="code-card-name">${escapeHtml(c.name)}</span>
        <span class="code-card-meta">DD ${escapeHtml(c.data_dictionary_version || "—")} &middot; ${escapeHtml(c.version || "—")}</span>
        <span class="led-row">
          <span class="led led-in">
            <span class="led-label">IN</span>
            <span class="led-value">${c.input_paths.length}</span>
          </span>
          <span class="led led-out">
            <span class="led-label">OUT</span>
            <span class="led-value">${c.output_paths.length}</span>
          </span>
        </span>
      </button>
    `).join("");

    app.innerHTML = `
      <p class="stats-line"><strong>${CODES.length}</strong> codes &middot; <strong>${allIds.length}</strong> distinct IDS referenced. Select a code to inspect its interface, or use Search / Compare above.</p>
      <div class="code-grid">${cards}</div>
    `;
    bindNavButtons();
  }

  function bindNavButtons() {
    app.querySelectorAll("[data-nav]").forEach((el) => {
      el.addEventListener("click", () => navigate(el.dataset.nav));
    });
  }

  /* ---------------- detail ---------------- */

  function pathListHtml(paths, direction, invalidSet) {
    if (!paths.length) return `<p class="empty-note">none</p>`;
    return groupByIds(paths).map(([ids, items]) => {
      const badCount = invalidSet ? items.filter((p) => invalidSet.has(p)).length : 0;
      return `
      <details class="ids-group${badCount ? " has-invalid" : ""}">
        <summary><span>${escapeHtml(ids)}</span><span class="count">${items.length}${badCount ? ` <span class="count-invalid">${badCount} invalid</span>` : ""}</span></summary>
        <ul class="path-list">
          ${items.map((p) => {
            const bad = invalidSet && invalidSet.has(p);
            return `<li${bad ? ' class="invalid-path"' : ""}><span class="jack ${direction}${bad ? " invalid" : ""}"></span><span>${escapeHtml(restOf(p))}${bad ? ' <em class="invalid-label">incorrect path</em>' : ""}</span></li>`;
          }).join("")}
        </ul>
      </details>
    `}).join("");
  }

  function renderDetail(id) {
    const c = byId.get(id);
    if (!c) {
      app.innerHTML = `<p class="empty-note">Unknown code &ldquo;${escapeHtml(id)}&rdquo;.</p>`;
      return;
    }

    const invalidSet = new Set(c.invalid_paths || []);
    const structuralErrors = c.structural_errors || [];

    const sourceFiles = c.interface_source_files.length
      ? `<ul>${c.interface_source_files.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>`
      : "—";

    const structuralHtml = structuralErrors.length ? `
      <div class="validation-issues">
        <div class="validation-issues-head">Validation issues</div>
        <ul>${structuralErrors.map((e) => `<li>${escapeHtml(e)}</li>`).join("")}</ul>
      </div>
    ` : "";

    app.innerHTML = `
      <button class="back-link" data-nav="/overview">&#9668; overview</button>
      <div class="detail-head">
        <h1 class="detail-title">${escapeHtml(c.name)}</h1>
        <div class="detail-actions">
          <button class="pill-btn amber" data-nav="/compare/${encodeURIComponent(c.id)}">Compare as destination (input)</button>
          <button class="pill-btn cyan" data-nav="/compare//${encodeURIComponent(c.id)}">Compare as source (output)</button>
        </div>
      </div>

      ${structuralHtml}

      <dl class="spec-plate">
        <dt>Repository</dt><dd>${c.url ? `<a href="${escapeHtml(c.url.trim())}" target="_blank" rel="noopener">${escapeHtml(c.url.trim())}</a>` : "—"}</dd>
        <dt>Version</dt><dd>${escapeHtml(c.version || "—")}</dd>
        <dt>DD version</dt><dd>${escapeHtml(c.data_dictionary_version || "—")}</dd>
        <dt>Source file(s)</dt><dd>${sourceFiles}</dd>
        ${c.notes ? `<dt>Notes</dt><dd>${escapeHtml(c.notes)}</dd>` : ""}
      </dl>

      <div class="io-columns">
        <div>
          <div class="io-col-head in"><span>Input</span><span>${c.input_paths.length}</span></div>
          ${pathListHtml(c.input_paths, "in", invalidSet)}
        </div>
        <div>
          <div class="io-col-head out"><span>Output</span><span>${c.output_paths.length}</span></div>
          ${pathListHtml(c.output_paths, "out", invalidSet)}
        </div>
      </div>
    `;
    bindNavButtons();
  }

  /* ---------------- search ---------------- */

  function renderSearch(initialQuery) {
    app.innerHTML = `
      <div class="search-bar">
        <input type="text" id="search-input" placeholder="Search by IDS name or path, e.g. magnetics or b_field_pol_probe/name&hellip;" value="${escapeHtml(initialQuery)}" autocomplete="off">
        <button class="clear-btn" id="search-clear">Clear</button>
      </div>
      <div class="chip-row" id="ids-chips">
        ${allIds.map((ids) => `<button class="chip" data-ids="${escapeHtml(ids)}">${escapeHtml(ids)}</button>`).join("")}
      </div>
      <div id="search-results"></div>
    `;

    const input = document.getElementById("search-input");
    const resultsEl = document.getElementById("search-results");
    const chipsEl = document.getElementById("ids-chips");

    function runSearch(q) {
      q = q.trim().toLowerCase();
      chipsEl.querySelectorAll(".chip").forEach((chip) => {
        chip.classList.toggle("active", q !== "" && chip.dataset.ids.toLowerCase() === q);
      });

      if (!q) {
        resultsEl.innerHTML = `<p class="empty-note">Type an IDS name (e.g. &ldquo;equilibrium&rdquo;) or a path fragment (e.g. &ldquo;b_field_pol_probe&rdquo;) to see which codes use it.</p>`;
        return;
      }

      const matches = new Map(); // path -> { in: [codes], out: [codes] }
      for (const c of CODES) {
        for (const p of c.input_paths) {
          if (p.toLowerCase().includes(q)) {
            if (!matches.has(p)) matches.set(p, { in: [], out: [] });
            matches.get(p).in.push(c);
          }
        }
        for (const p of c.output_paths) {
          if (p.toLowerCase().includes(q)) {
            if (!matches.has(p)) matches.set(p, { in: [], out: [] });
            matches.get(p).out.push(c);
          }
        }
      }

      const sortedPaths = [...matches.keys()].sort();
      if (!sortedPaths.length) {
        resultsEl.innerHTML = `<p class="empty-note">No IDS paths match &ldquo;${escapeHtml(q)}&rdquo;.</p>`;
        return;
      }

      resultsEl.innerHTML = `
        <p class="result-count">${sortedPaths.length} matching path${sortedPaths.length === 1 ? "" : "s"}</p>
        <div class="result-list">
          ${sortedPaths.map((p) => {
            const { in: inCodes, out: outCodes } = matches.get(p);
            const ids = idsOf(p);
            const rest = restOf(p);
            const tags = [
              ...inCodes.map((c) => `<span class="tag in" data-nav="/detail/${encodeURIComponent(c.id)}" title="Used as input by ${escapeHtml(c.name)}">IN &middot; ${escapeHtml(c.name)}</span>`),
              ...outCodes.map((c) => `<span class="tag out" data-nav="/detail/${encodeURIComponent(c.id)}" title="Produced as output by ${escapeHtml(c.name)}">OUT &middot; ${escapeHtml(c.name)}</span>`),
            ].join("");
            return `
              <div class="result-row">
                <span class="result-path"><span class="ids-part">${escapeHtml(ids)}</span><span class="rest-part">/${escapeHtml(rest)}</span></span>
                <span class="tag-group">${tags || '<span class="empty-note" style="padding:0">no codes</span>'}</span>
              </div>
            `;
          }).join("")}
        </div>
      `;
      bindNavButtons();
    }

    input.addEventListener("input", () => runSearch(input.value));
    document.getElementById("search-clear").addEventListener("click", () => {
      input.value = "";
      runSearch("");
      input.focus();
    });
    chipsEl.querySelectorAll(".chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        input.value = chip.dataset.ids;
        runSearch(input.value);
      });
    });

    runSearch(initialQuery || "");
  }

  /* ---------------- compare ---------------- */

  function renderCompare(destId, srcId) {
    if (!destId && !srcId) {
      destId = CODES[0].id;
      srcId = CODES[1] ? CODES[1].id : CODES[0].id;
    }
    destId = destId && byId.has(destId) ? destId : (CODES[0] ? CODES[0].id : null);
    srcId = srcId && byId.has(srcId) ? srcId : (CODES[1] ? CODES[1].id : destId);

    const options = (selectedId) => CODES.map((c) =>
      `<option value="${escapeHtml(c.id)}" ${c.id === selectedId ? "selected" : ""}>${escapeHtml(c.name)}</option>`
    ).join("");

    app.innerHTML = `
      <div class="compare-picker">
        <div class="picker-field dest">
          <label for="dest-select">Destination &middot; needs this input</label>
          <select id="dest-select">${options(destId)}</select>
        </div>
        <button class="swap-btn" id="swap-btn" title="Swap destination and source" aria-label="Swap destination and source">&#8646;</button>
        <div class="picker-field src">
          <label for="src-select">Source &middot; produces this output</label>
          <select id="src-select">${options(srcId)}</select>
        </div>
      </div>
      <div id="compare-result"></div>
    `;

    const destSelect = document.getElementById("dest-select");
    const srcSelect = document.getElementById("src-select");

    function update(push) {
      const d = destSelect.value;
      const s = srcSelect.value;
      if (push) navigate(`/compare/${encodeURIComponent(d)}/${encodeURIComponent(s)}`);
      renderCompareResult(d, s);
    }

    destSelect.addEventListener("change", () => update(true));
    srcSelect.addEventListener("change", () => update(true));
    document.getElementById("swap-btn").addEventListener("click", () => {
      const d = destSelect.value;
      destSelect.value = srcSelect.value;
      srcSelect.value = d;
      update(true);
    });

    renderCompareResult(destId, srcId);
  }

  function renderCompareResult(destId, srcId) {
    const dest = byId.get(destId);
    const src = byId.get(srcId);
    const resultEl = document.getElementById("compare-result");
    if (!dest || !src) {
      resultEl.innerHTML = `<p class="empty-note">Pick two codes to compare.</p>`;
      return;
    }

    const outputSet = new Set(src.output_paths);
    const required = dest.input_paths;
    const matched = required.filter((p) => outputSet.has(p));
    const missing = required.filter((p) => !outputSet.has(p));
    const pct = required.length ? Math.round((matched.length / required.length) * 100) : 0;

    const grouped = groupByIds(required);
    const groupsHtml = grouped.map(([ids, items]) => {
      const missingCount = items.filter((p) => !outputSet.has(p)).length;
      return `
        <details class="compat-group" ${missingCount ? "open" : ""}>
          <summary>
            <span>${escapeHtml(ids)}</span>
            <span class="grp-count">${items.length - missingCount}/${items.length} connected</span>
          </summary>
          <ul class="compat-list">
            ${items.map((p) => {
              const ok = outputSet.has(p);
              return `<li class="${ok ? "ok" : "missing"}"><span class="plug ${ok ? "ok" : "missing"}"></span><span>${escapeHtml(restOf(p))}</span></li>`;
            }).join("")}
          </ul>
        </details>
      `;
    }).join("");

    const inputSet = new Set(dest.input_paths);
    const unused = src.output_paths.filter((p) => !inputSet.has(p));
    const unusedGrouped = groupByIds(unused);

    resultEl.innerHTML = `
      <div class="score-panel">
        <div class="score-readout">${matched.length}<span class="of">/${required.length}</span></div>
        <div class="score-meta">
          <div class="score-meta-label">${escapeHtml(dest.name)} input paths satisfied by ${escapeHtml(src.name)} output &middot; ${pct}%${missing.length ? ` &middot; ${missing.length} missing` : " &middot; fully compatible"}</div>
          <div class="score-bar"><div class="score-bar-fill" style="width:${pct}%"></div></div>
        </div>
      </div>

      ${required.length ? groupsHtml : `<p class="empty-note">${escapeHtml(dest.name)} declares no input paths.</p>`}

      ${unused.length ? `
        <details class="extra-toggle">
          <summary>${unused.length} output path${unused.length === 1 ? "" : "s"} produced by ${escapeHtml(src.name)} that ${escapeHtml(dest.name)} does not use &#9662;</summary>
          <div style="margin-top:10px">
            ${unusedGrouped.map(([ids, items]) => `
              <details class="ids-group">
                <summary><span>${escapeHtml(ids)}</span><span class="count">${items.length}</span></summary>
                <ul class="path-list">
                  ${items.map((p) => `<li><span class="jack out"></span><span>${escapeHtml(restOf(p))}</span></li>`).join("")}
                </ul>
              </details>
            `).join("")}
          </div>
        </details>
      ` : ""}
    `;
  }

  /* ---------------- check dataset ---------------- */

  function renderCheck(preselectedId) {
    const options = CODES.map((c) =>
      `<option value="${escapeHtml(c.id)}" ${c.id === preselectedId ? "selected" : ""}>${escapeHtml(c.name)}</option>`
    ).join("");

    app.innerHTML = `
      <div class="check-form">
        <div class="check-field">
          <label for="dataset-path">Dataset path</label>
          <input type="text" id="dataset-path" placeholder="/path/to/dataset.nc" autocomplete="off">
        </div>
        <div class="check-field">
          <label for="interface-select">Interface</label>
          <select id="interface-select">${options}</select>
        </div>
        <button class="pill-btn check-btn" id="check-btn">Check dataset</button>
      </div>
      <div id="check-result"></div>
    `;

    const pathInput = document.getElementById("dataset-path");
    const selectEl = document.getElementById("interface-select");
    const resultEl = document.getElementById("check-result");
    const btn = document.getElementById("check-btn");

    btn.addEventListener("click", async () => {
      const datasetPath = pathInput.value.trim();
      const interfaceId = selectEl.value;

      if (!datasetPath) {
        resultEl.innerHTML = `<p class="empty-note">Enter a dataset path.</p>`;
        return;
      }

      btn.disabled = true;
      btn.textContent = "Checking…";
      resultEl.innerHTML = `<p class="empty-note">Running check…</p>`;

      try {
        const resp = await fetch("/api/check_dataset", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ dataset_path: datasetPath, interface_id: interfaceId }),
        });
        const data = await resp.json();

        if (data.error) {
          resultEl.innerHTML = `<div class="validation-issues"><div class="validation-issues-head">Error</div><p style="margin:0;font-family:var(--font-mono);font-size:13px;color:var(--text)">${escapeHtml(data.error)}</p></div>`;
          return;
        }

        const missing = data.missing || [];
        const c = byId.get(interfaceId);
        const inputPaths = c ? c.input_paths : [];
        const total = inputPaths.length;
        const present = total - missing.length;
        const pct = total ? Math.round((present / total) * 100) : 100;
        const missingSet = new Set(missing);

        const grouped = groupByIds(inputPaths);
        const groupsHtml = grouped.map(([ids, items]) => {
          const missingCount = items.filter((p) => missingSet.has(p)).length;
          return `
            <details class="compat-group" ${missingCount ? "open" : ""}>
              <summary>
                <span>${escapeHtml(ids)}</span>
                <span class="grp-count">${items.length - missingCount}/${items.length} present</span>
              </summary>
              <ul class="compat-list">
                ${items.map((p) => {
                  const ok = !missingSet.has(p);
                  return `<li class="${ok ? "ok" : "missing"}"><span class="plug ${ok ? "ok" : "missing"}"></span><span>${escapeHtml(restOf(p))}</span></li>`;
                }).join("")}
              </ul>
            </details>
          `;
        }).join("");

        resultEl.innerHTML = `
          <div class="score-panel">
            <div class="score-readout">${present}<span class="of">/${total}</span></div>
            <div class="score-meta">
              <div class="score-meta-label">${escapeHtml(interfaceId)} input paths found in dataset &middot; ${pct}%${missing.length ? ` &middot; ${missing.length} missing` : " &middot; all present"}</div>
              <div class="score-bar"><div class="score-bar-fill" style="width:${pct}%"></div></div>
            </div>
          </div>
          ${groupsHtml}
        `;
      } catch (err) {
        resultEl.innerHTML = `<div class="validation-issues"><div class="validation-issues-head">Error</div><p style="margin:0;font-family:var(--font-mono);font-size:13px;color:var(--text)">${escapeHtml(err.message)}. Is the server running via <code>serve.py</code>?</p></div>`;
      } finally {
        btn.disabled = false;
        btn.textContent = "Check dataset";
      }
    });
  }

  route();
})();
