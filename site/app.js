(function () {
  "use strict";

  const app = document.getElementById("app");
  const byId = new Map(CODES.map((c) => [c.id, c]));
  const allIds = [...new Set(CODES.flatMap((c) =>
    [...c.all_input_paths, ...c.all_output_paths].map(idsOf)
  ))].sort();

  const GROUPING_KEYS = new Set(["all_of", "any_of", "all_or_none"]);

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
  function extractPath(item) {
    if (typeof item === "string") return item;
    if (typeof item === "object" && item !== null) {
      const keys = Object.keys(item);
      if (keys.length === 1 && !GROUPING_KEYS.has(keys[0])) return keys[0];
    }
    return null;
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

  /* -- Build a lookup of all interface files for the check-dataset picker -- */
  const ALL_INTERFACES = CODES.flatMap((c) => [
    ...c.input_interfaces.map((i) => ({
      rel_path: i.rel_path,
      label: `${c.code_name} — ${i.file}`,
      code_id: c.id,
      direction: "input",
    })),
    ...c.output_interfaces.map((i) => ({
      rel_path: i.rel_path,
      label: `${c.code_name} — ${i.file}`,
      code_id: c.id,
      direction: "output",
    })),
  ]);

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
        <span class="code-card-name">${escapeHtml(c.code_name)}</span>
        <span class="code-card-meta">DD ${escapeHtml(c.dd_version || "—")} &middot; ${escapeHtml(c.code_version || "—")}</span>
        <span class="led-row">
          <span class="led led-in">
            <span class="led-label">IN</span>
            <span class="led-value">${c.all_input_paths.length}</span>
          </span>
          <span class="led led-out">
            <span class="led-label">OUT</span>
            <span class="led-value">${c.all_output_paths.length}</span>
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

  function renderPathItem(item, direction, invalidSet, depth) {
    const path = extractPath(item);
    if (path !== null) {
      const bad = invalidSet && invalidSet.has(path);
      const ids = idsOf(path);
      const rest = restOf(path);
      let annotation = "";
      if (typeof item === "object" && item !== null) {
        const ann = item[path];
        if (ann && typeof ann === "object") {
          const parts = [];
          if (ann.allowed_values) parts.push(`allowed: [${ann.allowed_values.join(", ")}]`);
          if (ann.value_range) parts.push(`range: ${ann.value_range}`);
          if (ann.same_shape_as) parts.push(`same_shape_as: ${ann.same_shape_as}`);
          if (parts.length) annotation = ` <span class="annotation">${escapeHtml(parts.join("; "))}</span>`;
        }
      }
      return `<li${bad ? ' class="invalid-path"' : ""}><span class="jack ${direction}${bad ? " invalid" : ""}"></span><span class="ids-part">${escapeHtml(ids)}</span><span class="rest-part">/${escapeHtml(rest)}</span>${annotation}${bad ? ' <em class="invalid-label">invalid path</em>' : ""}</li>`;
    }

    if (typeof item === "object" && item !== null) {
      const key = Object.keys(item).find((k) => GROUPING_KEYS.has(k));
      if (key) {
        return renderGroup(key, item[key], direction, invalidSet, depth);
      }
    }
    return "";
  }

  function renderGroup(groupType, items, direction, invalidSet, depth) {
    if (!Array.isArray(items)) return "";

    const label = groupType.replace(/_/g, " ");
    const cls = `group-${groupType.replace(/_/g, "-")}`;
    const innerHtml = items.map((item, i) => {
      const rendered = renderPathItem(item, direction, invalidSet, depth + 1);
      if (groupType === "any_of" && depth > 0) {
        return `<li class="any-of-option"><span class="option-label">option ${i + 1}</span><ul class="path-list nested">${rendered}</ul></li>`;
      }
      return rendered;
    }).join("");

    if (depth === 0) {
      const count = items.length;
      const badCount = invalidSet ? countInvalid(items, invalidSet) : 0;
      return `
        <details class="ids-group ${cls}${badCount ? " has-invalid" : ""}" open>
          <summary>
            <span class="group-label">${escapeHtml(label)}</span>
            <span class="count">${count} path${count !== 1 ? "s" : ""}${badCount ? ` <span class="count-invalid">${badCount} invalid</span>` : ""}</span>
          </summary>
          <ul class="path-list">${innerHtml}</ul>
        </details>
      `;
    }

    if (groupType === "any_of") {
      return `
        <li class="nested-group">
          <span class="nested-group-label">${escapeHtml(label)}</span>
          <ul class="path-list nested any-of-list">${items.map((item, i) =>
            `<li class="any-of-option"><span class="option-label">option ${i + 1}</span><ul class="path-list nested">${renderPathItem(item, direction, invalidSet, depth + 1)}</ul></li>`
          ).join("")}</ul>
        </li>
      `;
    }

    return `
      <li class="nested-group">
        <span class="nested-group-label">${escapeHtml(label)}</span>
        <ul class="path-list nested">${innerHtml}</ul>
      </li>
    `;
  }

  function countInvalid(items, invalidSet) {
    let count = 0;
    for (const item of items) {
      const path = extractPath(item);
      if (path !== null) {
        if (invalidSet.has(path)) count++;
      } else if (typeof item === "object" && item !== null) {
        const key = Object.keys(item).find((k) => GROUPING_KEYS.has(k));
        if (key && Array.isArray(item[key])) {
          count += countInvalid(item[key], invalidSet);
        }
      }
    }
    return count;
  }

  function renderInterfaceFile(iface, direction) {
    const invalidSet = new Set(iface.invalid_paths || []);
    const structuralErrors = iface.structural_errors || [];
    const pathsStructure = iface.paths_structure || [];

    const execName = iface.executable_name
      ? (Array.isArray(iface.executable_name) ? iface.executable_name.join(", ") : iface.executable_name)
      : null;

    const structuralHtml = structuralErrors.length ? `
      <div class="validation-issues">
        <div class="validation-issues-head">Validation issues</div>
        <ul>${structuralErrors.map((e) => `<li>${escapeHtml(e)}</li>`).join("")}</ul>
      </div>
    ` : "";

    const groupsHtml = pathsStructure.map((group) => {
      if (typeof group !== "object") return "";
      const key = Object.keys(group).find((k) => GROUPING_KEYS.has(k));
      if (!key) return "";
      return renderGroup(key, group[key], direction, invalidSet, 0);
    }).join("");

    return `
      <div class="interface-file">
        <div class="interface-file-head ${direction}">
          <span class="interface-file-name">${escapeHtml(iface.file)}</span>
          ${execName ? `<span class="interface-file-exec">${escapeHtml(execName)}</span>` : ""}
          <span class="interface-file-count">${iface.flat_paths.length} paths</span>
        </div>
        ${structuralHtml}
        ${groupsHtml || '<p class="empty-note">No paths</p>'}
      </div>
    `;
  }

  function renderDetail(id) {
    const c = byId.get(id);
    if (!c) {
      app.innerHTML = `<p class="empty-note">Unknown code &ldquo;${escapeHtml(id)}&rdquo;.</p>`;
      return;
    }

    const inputHtml = c.input_interfaces.length
      ? c.input_interfaces.map((i) => renderInterfaceFile(i, "in")).join("")
      : '<p class="empty-note">No input interfaces</p>';

    const outputHtml = c.output_interfaces.length
      ? c.output_interfaces.map((i) => renderInterfaceFile(i, "out")).join("")
      : '<p class="empty-note">No output interfaces</p>';

    app.innerHTML = `
      <button class="back-link" data-nav="/overview">&#9668; overview</button>
      <div class="detail-head">
        <h1 class="detail-title">${escapeHtml(c.code_name)}</h1>
        <div class="detail-actions">
          <button class="pill-btn amber" data-nav="/compare/${encodeURIComponent(c.id)}">Compare as destination (input)</button>
          <button class="pill-btn cyan" data-nav="/compare//${encodeURIComponent(c.id)}">Compare as source (output)</button>
        </div>
      </div>

      <dl class="spec-plate">
        <dt>Repository</dt><dd>${c.url ? `<a href="${escapeHtml(c.url.trim())}" target="_blank" rel="noopener">${escapeHtml(c.url.trim())}</a>` : "—"}</dd>
        <dt>Version</dt><dd>${escapeHtml(c.code_version || "—")}</dd>
        <dt>DD version</dt><dd>${escapeHtml(c.dd_version || "—")}</dd>
        <dt>Schema</dt><dd>${escapeHtml(c.schema_version || "—")}</dd>
      </dl>

      <div class="io-columns">
        <div>
          <div class="io-col-head in"><span>Input</span><span>${c.all_input_paths.length}</span></div>
          ${inputHtml}
        </div>
        <div>
          <div class="io-col-head out"><span>Output</span><span>${c.all_output_paths.length}</span></div>
          ${outputHtml}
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

      const matches = new Map();
      for (const c of CODES) {
        for (const p of c.all_input_paths) {
          if (p.toLowerCase().includes(q)) {
            if (!matches.has(p)) matches.set(p, { in: [], out: [] });
            matches.get(p).in.push(c);
          }
        }
        for (const p of c.all_output_paths) {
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
              ...inCodes.map((c) => `<span class="tag in" data-nav="/detail/${encodeURIComponent(c.id)}" title="Used as input by ${escapeHtml(c.code_name)}">IN &middot; ${escapeHtml(c.code_name)}</span>`),
              ...outCodes.map((c) => `<span class="tag out" data-nav="/detail/${encodeURIComponent(c.id)}" title="Produced as output by ${escapeHtml(c.code_name)}">OUT &middot; ${escapeHtml(c.code_name)}</span>`),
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

  function buildFileOptions(interfaces, allLabel) {
    if (interfaces.length <= 1) return "";
    return `<option value="__all__">${escapeHtml(allLabel)}</option>` +
      interfaces.map((iface) =>
        `<option value="${escapeHtml(iface.file)}">${escapeHtml(iface.file)}</option>`
      ).join("");
  }

  function renderCompare(destId, srcId) {
    if (!destId && !srcId) {
      destId = CODES[0].id;
      srcId = CODES[1] ? CODES[1].id : CODES[0].id;
    }
    destId = destId && byId.has(destId) ? destId : (CODES[0] ? CODES[0].id : null);
    srcId = srcId && byId.has(srcId) ? srcId : (CODES[1] ? CODES[1].id : destId);

    const options = (selectedId) => CODES.map((c) =>
      `<option value="${escapeHtml(c.id)}" ${c.id === selectedId ? "selected" : ""}>${escapeHtml(c.code_name)}</option>`
    ).join("");

    app.innerHTML = `
      <div class="compare-picker">
        <div class="picker-field dest">
          <label for="dest-select">Destination &middot; needs this input</label>
          <select id="dest-select">${options(destId)}</select>
          <div id="dest-file-wrap"></div>
        </div>
        <button class="swap-btn" id="swap-btn" title="Swap destination and source" aria-label="Swap destination and source">&#8646;</button>
        <div class="picker-field src">
          <label for="src-select">Source &middot; produces this output</label>
          <select id="src-select">${options(srcId)}</select>
          <div id="src-file-wrap"></div>
        </div>
      </div>
      <div id="compare-result"></div>
    `;

    const destSelect = document.getElementById("dest-select");
    const srcSelect = document.getElementById("src-select");
    const destFileWrap = document.getElementById("dest-file-wrap");
    const srcFileWrap = document.getElementById("src-file-wrap");

    function populateFileDropdown(wrap, interfaces, allLabel, id) {
      if (interfaces.length <= 1) {
        wrap.innerHTML = "";
        return;
      }
      wrap.innerHTML = `<select id="${id}" class="file-sub-select">${buildFileOptions(interfaces, allLabel)}</select>`;
      document.getElementById(id).addEventListener("change", () => update(false));
    }

    function refreshFileDropdowns() {
      const dest = byId.get(destSelect.value);
      const src = byId.get(srcSelect.value);
      populateFileDropdown(destFileWrap, dest ? dest.input_interfaces : [], "All input interfaces", "dest-file-select");
      populateFileDropdown(srcFileWrap, src ? src.output_interfaces : [], "All output interfaces", "src-file-select");
    }

    function getSelectedPaths() {
      const dest = byId.get(destSelect.value);
      const src = byId.get(srcSelect.value);
      let inputPaths = dest ? dest.all_input_paths : [];
      let outputPaths = src ? src.all_output_paths : [];

      const destFileSel = document.getElementById("dest-file-select");
      if (destFileSel && destFileSel.value !== "__all__" && dest) {
        const iface = dest.input_interfaces.find((i) => i.file === destFileSel.value);
        if (iface) inputPaths = iface.flat_paths;
      }

      const srcFileSel = document.getElementById("src-file-select");
      if (srcFileSel && srcFileSel.value !== "__all__" && src) {
        const iface = src.output_interfaces.find((i) => i.file === srcFileSel.value);
        if (iface) outputPaths = iface.flat_paths;
      }

      return { inputPaths, outputPaths };
    }

    function update(codeChanged) {
      const d = destSelect.value;
      const s = srcSelect.value;
      if (codeChanged) refreshFileDropdowns();
      const { inputPaths, outputPaths } = getSelectedPaths();
      renderCompareResult(d, s, inputPaths, outputPaths);
    }

    destSelect.addEventListener("change", () => update(true));
    srcSelect.addEventListener("change", () => update(true));
    document.getElementById("swap-btn").addEventListener("click", () => {
      const d = destSelect.value;
      destSelect.value = srcSelect.value;
      srcSelect.value = d;
      update(true);
    });

    refreshFileDropdowns();
    const { inputPaths, outputPaths } = getSelectedPaths();
    renderCompareResult(destId, srcId, inputPaths, outputPaths);
  }

  function renderCompareResult(destId, srcId, inputPaths, outputPaths) {
    const dest = byId.get(destId);
    const src = byId.get(srcId);
    const resultEl = document.getElementById("compare-result");
    if (!dest || !src) {
      resultEl.innerHTML = `<p class="empty-note">Pick two codes to compare.</p>`;
      return;
    }

    const outputSet = new Set(outputPaths);
    const required = inputPaths;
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

    const inputSet = new Set(required);
    const unused = outputPaths.filter((p) => !inputSet.has(p));
    const unusedGrouped = groupByIds(unused);

    resultEl.innerHTML = `
      <div class="score-panel">
        <div class="score-readout">${matched.length}<span class="of">/${required.length}</span></div>
        <div class="score-meta">
          <div class="score-meta-label">${escapeHtml(dest.code_name)} input paths satisfied by ${escapeHtml(src.code_name)} output &middot; ${pct}%${missing.length ? ` &middot; ${missing.length} missing` : " &middot; fully compatible"}</div>
          <div class="score-bar"><div class="score-bar-fill" style="width:${pct}%"></div></div>
        </div>
      </div>

      ${required.length ? groupsHtml : `<p class="empty-note">${escapeHtml(dest.code_name)} declares no input paths.</p>`}

      ${unused.length ? `
        <details class="extra-toggle">
          <summary>${unused.length} output path${unused.length === 1 ? "" : "s"} produced by ${escapeHtml(src.code_name)} that ${escapeHtml(dest.code_name)} does not use &#9662;</summary>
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
    const options = ALL_INTERFACES.map((i) =>
      `<option value="${escapeHtml(i.rel_path)}" ${i.rel_path === preselectedId ? "selected" : ""}>${escapeHtml(i.label)}</option>`
    ).join("");

    app.innerHTML = `
      <div class="check-form">
        <div class="check-field">
          <label for="dataset-path">Dataset path</label>
          <input type="text" id="dataset-path" placeholder="/path/to/dataset.nc" autocomplete="off">
        </div>
        <div class="check-field">
          <label for="interface-select">Interface file</label>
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
      const interfaceRelPath = selectEl.value;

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
          body: JSON.stringify({ dataset_path: datasetPath, interface_rel_path: interfaceRelPath }),
        });
        const data = await resp.json();

        if (data.error) {
          resultEl.innerHTML = `<div class="validation-issues"><div class="validation-issues-head">Error</div><p style="margin:0;font-family:var(--font-mono);font-size:13px;color:var(--text)">${escapeHtml(data.error)}</p></div>`;
          return;
        }

        const messages = data.missing || [];
        const plainMissing = messages.filter((m) => !m.startsWith("any_of") && !m.startsWith("all_or_none"));
        const groupMessages = messages.filter((m) => m.startsWith("any_of") || m.startsWith("all_or_none"));

        const iface = ALL_INTERFACES.find((i) => i.rel_path === interfaceRelPath);
        const code = iface ? byId.get(iface.code_id) : null;
        const allIfaceFiles = code
          ? (iface.direction === "input" ? code.input_interfaces : code.output_interfaces)
          : [];
        const ifaceData = allIfaceFiles.find((f) => f.rel_path === interfaceRelPath);
        const totalPaths = ifaceData ? ifaceData.flat_paths.length : 0;
        const present = totalPaths - plainMissing.length;
        const pct = totalPaths ? Math.round((present / totalPaths) * 100) : 100;

        const missingGrouped = groupByIds(plainMissing);
        const groupsHtml = missingGrouped.map(([ids, items]) => `
          <details class="compat-group" open>
            <summary>
              <span>${escapeHtml(ids)}</span>
              <span class="grp-count">${items.length} missing</span>
            </summary>
            <ul class="compat-list">
              ${items.map((p) => `<li class="missing"><span class="plug missing"></span><span>${escapeHtml(p)}</span></li>`).join("")}
            </ul>
          </details>
        `).join("");

        const groupMsgHtml = groupMessages.length ? `
          <div class="validation-issues" style="border-color:var(--amber);background:var(--amber-soft)">
            <div class="validation-issues-head" style="color:var(--amber)">Unsatisfied groups</div>
            <ul>${groupMessages.map((m) => `<li>${escapeHtml(m)}</li>`).join("")}</ul>
          </div>
        ` : "";

        resultEl.innerHTML = `
          <div class="score-panel">
            <div class="score-readout">${present}<span class="of">/${totalPaths}</span></div>
            <div class="score-meta">
              <div class="score-meta-label">paths found in dataset &middot; ${pct}%${messages.length ? ` &middot; ${messages.length} issue${messages.length !== 1 ? "s" : ""}` : " &middot; all satisfied"}</div>
              <div class="score-bar"><div class="score-bar-fill" style="width:${pct}%"></div></div>
            </div>
          </div>
          ${groupMsgHtml}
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
