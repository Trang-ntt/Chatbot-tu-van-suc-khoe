/* =========================================================
   GIAO DIỆN: NHẬP CHỈ SỐ, NGƯỠNG CẢNH BÁO, XU HƯỚNG
   Lưu riêng theo từng tài khoản. Phép tính nằm trong analytics.js.
========================================================= */
(() => {
  const A = Analytics;
  const $ = (id) => document.getElementById(id);
  const CONTEXT = { fasting: "Lúc đói", postprandial: "Sau ăn 2 giờ", other: "Thời điểm khác" };
  const COLORS = ["#1769aa", "#16a6a1"];

  let editingId = null;

  const esc = (s) =>
    String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const userId = () => $("trackerUserId").value.trim() || "user_default";
  const key = (kind) => `health_metrics_${kind}_${userId()}`;

  function load(kind, fallback) {
    try {
      return JSON.parse(localStorage.getItem(key(kind))) ?? fallback;
    } catch {
      return fallback;
    }
  }
  const save = (kind, value) => localStorage.setItem(key(kind), JSON.stringify(value));
  const loadRecords = () => load("records", []);

  // Các chỉ số có sẵn + chỉ số người dùng tự thêm
  function metrics() {
    const all = { ...A.METRICS };
    for (const t of load("types", [])) all[t.id] = { label: t.label, unit: t.unit, custom: t };
    return all;
  }

  function threshold(type) {
    const custom = metrics()[type].custom;
    const base = structuredClone(A.DEFAULT_THRESHOLDS[type] || {
      minVal: custom.minVal, maxVal: custom.maxVal, suddenEnabled: true, suddenPct: 20,
      source: "Người dùng tự đặt", context: "Chỉ số tự thêm",
    });
    const saved = load("thresholds", {})[type] || {};
    const cfg = { ...base, ...saved };
    if (type === "blood_glucose") {
      for (const k of Object.keys(CONTEXT)) cfg[k] = { ...base[k], ...saved[k] };
    }
    return cfg;
  }

  function banner(kind, html) {
    const box = $("trackerAlertBox");
    box.hidden = false;
    box.className = `tracker-alert ${kind}`;
    box.innerHTML = html;
    box.scrollIntoView({ block: "nearest" });
  }

  function formatDate(iso) {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "";
    const p = (n) => String(n).padStart(2, "0");
    return `${p(d.getDate())}/${p(d.getMonth() + 1)}/${d.getFullYear()} ${p(d.getHours())}:${p(d.getMinutes())}`;
  }
  const localISO = (d) =>
    new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);

  function setMeasuredAt(value) {
    $("metricMeasuredAt").value = value;
    $("metricDatePreview").textContent = `Hiển thị chuẩn: ${formatDate(value)}`;
  }

  const field = (id, label, value, attrs = 'type="number" step="any" min="0"') =>
    `<div class="tracker-field"><label for="${id}">${esc(label)}</label><input id="${id}" ${attrs} value="${esc(value)}" /></div>`;
  const select = (id, label, options, current) =>
    `<div class="tracker-field"><label for="${id}">${label}</label><select id="${id}">${Object.entries(options)
      .map(([v, t]) => `<option value="${v}" ${v === current ? "selected" : ""}>${t}</option>`).join("")}</select></div>`;
  const UNITS = { "mmol/L": "mmol/L", "mg/dL": "mg/dL" };

  /* ---------- Nhập chỉ số ---------- */
  function renderMetricFields(preset = {}) {
    const type = $("metricTypeSelect").value;
    const info = metrics()[type];
    let html;
    if (type === "blood_pressure") {
      html = `<div class="tracker-row-2">${field("bpSystolic", "Tâm thu (mmHg)", preset.systolic ?? "")}${field("bpDiastolic", "Tâm trương (mmHg)", preset.diastolic ?? "")}</div>`;
    } else if (type === "blood_glucose") {
      html = `<div class="tracker-row-2">${field("metricSingleValue", "Giá trị đường huyết", preset.value ?? "")}${select("glucoseUnitSelect", "Đơn vị", UNITS, preset.unit || "mmol/L")}</div>${select("glucoseContextSelect", "Bối cảnh đo", CONTEXT, preset.context || "fasting")}`;
    } else {
      html = field("metricSingleValue", `${info.label} (${info.unit})`, preset.value ?? "");
    }
    $("dynamicMetricInputs").innerHTML = html;
  }

  function resetForm() {
    editingId = null;
    $("saveMetricBtn").textContent = "Lưu chỉ số";
    $("metricNoteInput").value = "";
    renderMetricFields();
    setMeasuredAt(localISO(new Date()));
  }

  function readForm() {
    const type = $("metricTypeSelect").value;
    const rec = {
      id: editingId || `rec_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
      metricType: type,
      measuredAt: $("metricMeasuredAt").value,
      note: $("metricNoteInput").value.trim(),
      unit: metrics()[type].unit,
    };
    if (type === "blood_pressure") {
      rec.systolic = Number($("bpSystolic").value);
      rec.diastolic = Number($("bpDiastolic").value);
    } else {
      rec.value = Number($("metricSingleValue").value);
      if (type === "blood_glucose") {
        rec.unit = $("glucoseUnitSelect").value;
        rec.context = $("glucoseContextSelect").value;
      }
    }
    return rec;
  }

  const valueText = (r) =>
    r.metricType === "blood_pressure"
      ? `${r.systolic}/${r.diastolic} mmHg`
      : `${r.value} ${r.unit}${r.context ? ` (${CONTEXT[r.context]})` : ""}`;

  function renderHistory() {
    const filter = $("historyFilterSelect").value;
    const all = loadRecords();
    const info = metrics();
    const list = A.sortByTime(all)
      .reverse()
      .filter((r) => info[r.metricType] && (filter === "all" || r.metricType === filter));
    const box = $("metricHistoryList");
    if (!list.length) {
      box.innerHTML = `<p class="tracker-hint">Chưa có chỉ số nào được lưu cho tài khoản <strong>${esc(userId())}</strong>.</p>`;
      return;
    }
    box.innerHTML = list.map((r) => {
      const warnings = A.evaluate(r, all, threshold(r.metricType));
      const danger = warnings.some((w) => w.type === "danger");
      const badge = danger ? ["danger", "Nguy hiểm"] : warnings.length ? ["alert", "Cảnh báo"] : ["normal", "Bình thường"];
      return `<div class="tracker-item">
        <div class="tracker-item-head">
          <strong>${esc(info[r.metricType].label)}: ${esc(valueText(r))}</strong>
          <span class="tracker-badge ${badge[0]}">${badge[1]}</span>
        </div>
        <div class="tracker-hint">Thời điểm: ${formatDate(r.measuredAt)}${r.note ? ` • Ghi chú: ${esc(r.note)}` : ""}</div>
        ${warnings.map((w) => `<div class="tracker-hint tracker-note-danger">${esc(w.text)}</div>`).join("")}
        <div class="tracker-actions">
          <button type="button" class="tracker-btn-sm" data-edit="${esc(r.id)}">Sửa</button>
          <button type="button" class="tracker-btn-sm danger" data-del="${esc(r.id)}">Xóa</button>
        </div>
      </div>`;
    }).join("");
  }

  /* ---------- Ngưỡng ---------- */
  function renderThresholdFields() {
    const type = $("thresholdMetricSelect").value;
    const info = metrics()[type];
    const cfg = threshold(type);
    $("suddenChangeEnabled").value = String(cfg.suddenEnabled);
    $("suddenChangePercent").value = cfg.suddenPct;
    $("thresholdSourceInput").value = cfg.source;
    $("thresholdContextInput").value = cfg.context;

    const pair = (title, minId, min, maxId, max) =>
      `<div class="tracker-subcard"><h4>${esc(title)}</h4><div class="tracker-row-2">${field(minId, "Ngưỡng dưới", min)}${field(maxId, "Ngưỡng trên", max)}</div></div>`;
    let html, goals;
    if (type === "blood_pressure") {
      html = pair("Tâm thu (mmHg)", "thSysMin", cfg.systolicMin, "thSysMax", cfg.systolicMax) +
        pair("Tâm trương (mmHg)", "thDiaMin", cfg.diastolicMin, "thDiaMax", cfg.diastolicMax);
      goals = field("goal0", "Mục tiêu tâm thu (tùy chọn)", cfg.goal?.[0] ?? "") +
        field("goal1", "Mục tiêu tâm trương (tùy chọn)", cfg.goal?.[1] ?? "");
    } else if (type === "blood_glucose") {
      html = select("thGlucoseUnit", "Đơn vị áp dụng", UNITS, cfg.unit) +
        Object.entries(CONTEXT).map(([k, t]) => pair(t, `th_${k}_min`, cfg[k].minVal, `th_${k}_max`, cfg[k].maxVal)).join("");
      // mục tiêu lưu theo mmol/L, hiển thị theo đơn vị đang chọn
      const goal = cfg.goal?.[0];
      goals = field("goal0", "Mục tiêu (tùy chọn)", goal == null ? "" : +(goal * (cfg.unit === "mg/dL" ? 18 : 1)).toFixed(1));
    } else {
      html = pair(`${info.label} (${info.unit})`, "thSingleMin", cfg.minVal, "thSingleMax", cfg.maxVal);
      goals = field("goal0", "Mục tiêu (tùy chọn)", cfg.goal?.[0] ?? "");
    }
    $("dynamicThresholdInputs").innerHTML = html;
    $("goalInputs").innerHTML = goals;

    // Đổi đơn vị thì quy đổi luôn các con số đang hiển thị
    const unitSelect = $("thGlucoseUnit");
    if (unitSelect) {
      unitSelect.onchange = () => {
        const toMg = unitSelect.value === "mg/dL";
        document.querySelectorAll('#dynamicThresholdInputs input, #goalInputs input').forEach((i) => {
          if (i.value) i.value = +(toMg ? i.value * 18 : i.value / 18).toFixed(toMg ? 0 : 1);
        });
      };
    }
  }

  function readThreshold(type) {
    const pct = Number($("suddenChangePercent").value);
    const cfg = {
      suddenEnabled: $("suddenChangeEnabled").value === "true",
      suddenPct: pct,
      source: $("thresholdSourceInput").value.trim(),
      context: $("thresholdContextInput").value.trim(),
    };
    if (!(pct > 0)) return "Mức thay đổi đột ngột (%) phải lớn hơn 0.";
    if (!cfg.source || !cfg.context) return "Vui lòng nhập nguồn tham khảo và bối cảnh áp dụng.";
    const range = (minId, maxId) => {
      const min = Number($(minId).value), max = Number($(maxId).value);
      return min > 0 && max > min ? { min, max } : null;
    };
    const bad = "Ngưỡng phải là số dương và ngưỡng dưới nhỏ hơn ngưỡng trên.";
    if (type === "blood_pressure") {
      const s = range("thSysMin", "thSysMax"), d = range("thDiaMin", "thDiaMax");
      if (!s || !d) return bad;
      Object.assign(cfg, { systolicMin: s.min, systolicMax: s.max, diastolicMin: d.min, diastolicMax: d.max });
    } else if (type === "blood_glucose") {
      cfg.unit = $("thGlucoseUnit").value;
      for (const k of Object.keys(CONTEXT)) {
        const r = range(`th_${k}_min`, `th_${k}_max`);
        if (!r) return bad;
        cfg[k] = { minVal: r.min, maxVal: r.max };
      }
    } else {
      const r = range("thSingleMin", "thSingleMax");
      if (!r) return bad;
      Object.assign(cfg, { minVal: r.min, maxVal: r.max });
    }
    const goal = [...$("goalInputs").querySelectorAll("input")].map((i) =>
      i.value === "" ? null : A.toMmol(Number(i.value), cfg.unit));
    if (goal.some((g) => g !== null && !(g > 0))) return "Mục tiêu phải là số dương.";
    cfg.goal = goal;
    return cfg;
  }

  function renderSavedThresholds() {
    $("savedThresholdsList").innerHTML = Object.entries(metrics()).map(([type, info]) => {
      const c = threshold(type);
      const range = type === "blood_pressure"
        ? `Tâm thu: ${c.systolicMin} - ${c.systolicMax} • Tâm trương: ${c.diastolicMin} - ${c.diastolicMax} mmHg`
        : type === "blood_glucose"
          ? Object.entries(CONTEXT).map(([k, t]) => `${t}: ${c[k].minVal} - ${c[k].maxVal}`).join(" • ") + ` ${c.unit}`
          : `${c.minVal} - ${c.maxVal} ${info.unit}`;
      return `<div class="tracker-item">
        <div class="tracker-item-head"><strong>${esc(info.label)}</strong>
          <span class="tracker-hint">Đột ngột: ${c.suddenEnabled ? `≥ ${c.suddenPct}%` : "Tắt"}</span></div>
        <div style="font-size:13px;margin-top:4px">${esc(range)}</div>
        <div class="tracker-hint">Nguồn: ${esc(c.source)}</div>
        <div class="tracker-hint">Bối cảnh: ${esc(c.context)}</div>
      </div>`;
    }).join("");
  }

  /* ---------- Xu hướng ---------- */
  function chart(points, lines, anomalyLabels) {
    const W = 900, H = 340, L = 52, R = 20, T = 16, B = 34;
    const n = points[0].values.length;
    const average = Array.from({ length: n }, (_, s) => A.movingAverage(points.map((p) => p.values[s])));
    const all = points.flatMap((p) => p.values).concat(lines.map((l) => l.value));
    let min = Math.min(...all), max = Math.max(...all);
    const pad = (max - min) * 0.1 || 1;
    min -= pad; max += pad;
    const x = (i) => (points.length === 1 ? (L + W - R) / 2 : L + (i * (W - L - R)) / (points.length - 1));
    const y = (v) => T + ((max - v) / (max - min)) * (H - T - B);
    const text = (tx, ty, s, anchor = "middle", color = "#64748b") =>
      `<text x="${tx}" y="${ty}" font-size="12" text-anchor="${anchor}" fill="${color}">${esc(s)}</text>`;
    const line = (vals, color, extra = "") =>
      `<polyline points="${vals.map((v, i) => `${x(i)},${y(v)}`).join(" ")}" fill="none" stroke="${color}" stroke-width="2.5" ${extra}/>`;

    let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Biểu đồ xu hướng">`;
    for (let i = 0; i <= 4; i++) {
      const v = min + ((max - min) * i) / 4;
      svg += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="#e2e8f0"/>` + text(L - 8, y(v) + 4, v.toFixed(1), "end");
    }
    for (const l of lines) {
      svg += `<line class="${l.kind}" x1="${L}" x2="${W - R}" y1="${y(l.value)}" y2="${y(l.value)}" stroke="${l.color}" stroke-width="1.5" stroke-dasharray="${l.kind === "goal" ? "2 4" : "8 5"}"/>`;
      svg += text(W - R, y(l.value) - 5, `${l.label}: ${+l.value.toFixed(1)}`, "end", l.color);
    }
    for (let s = 0; s < n; s++) {
      svg += line(points.map((p) => p.values[s]), COLORS[s]);
      svg += line(average[s], "#f2617a", 'class="average" stroke-dasharray="5 5"');
      points.forEach((p, i) => {
        const odd = anomalyLabels.has(p.label);
        svg += `<circle cx="${x(i)}" cy="${y(p.values[s])}" r="${odd ? 6 : 3.5}" fill="${odd ? "#d9480f" : COLORS[s]}"><title>${esc(p.label)}: ${+p.values[s].toFixed(1)}</title></circle>`;
      });
    }
    const step = Math.ceil(points.length / 7);
    points.forEach((p, i) => {
      if (i % step === 0) svg += text(x(i), H - 10, p.label.length > 7 ? p.label.slice(5).split("-").reverse().join("/") : p.label);
    });
    return svg + "</svg>";
  }

  function renderTrend() {
    const type = $("trendMetric").value;
    const info = metrics()[type];
    const cfg = threshold(type);
    const context = $("trendContext").value;
    const days = Number($("trendRange").value);
    $("trendContext").hidden = type !== "blood_glucose";

    let records = loadRecords().filter((r) => r.metricType === type &&
      (type !== "blood_glucose" || context === "all" || r.context === context));
    if (days) {
      const from = new Date();
      from.setHours(0, 0, 0, 0);
      from.setDate(from.getDate() - days + 1);
      records = records.filter((r) => new Date(r.measuredAt) >= from);
    }
    records = A.sortByTime(records);
    if (!records.length) {
      $("trendLegend").innerHTML = "";
      $("trendChart").innerHTML = `<p class="tracker-hint">Chưa có dữ liệu trong khoảng này. Nhập chỉ số hoặc bấm “Nạp dữ liệu giả lập”.</p>`;
      $("trendSummary").textContent = "Cần ít nhất 3 lần đo để phân tích xu hướng.";
      return;
    }

    const lines = [];
    const add = (value, label, kind = "threshold") => {
      if (value != null) lines.push({ value, label, kind, color: kind === "goal" ? "#16803c" : "#d9480f" });
    };
    if (type === "blood_pressure") {
      add(cfg.systolicMax, "Ngưỡng tâm thu"); add(cfg.diastolicMax, "Ngưỡng tâm trương");
      add(cfg.goal?.[0], "Mục tiêu tâm thu", "goal"); add(cfg.goal?.[1], "Mục tiêu tâm trương", "goal");
    } else if (type !== "blood_glucose" || context !== "all") {
      const [{ min, max }] = A.limitsFor(cfg, { metricType: type, context });
      add(max, "Ngưỡng trên"); add(min, "Ngưỡng dưới"); add(cfg.goal?.[0], "Mục tiêu", "goal");
    }

    const period = $("trendPeriod").value;
    const points = A.aggregate(records, period);
    const anomalies = A.zScoreAnomalies(records);
    const names = type === "blood_pressure" ? ["Tâm thu", "Tâm trương"] : [info.label];
    const unit = type === "blood_glucose" ? "mmol/L" : info.unit;
    $("trendLegend").innerHTML = names.map((n, i) => `<span><i style="border-color:${COLORS[i]}"></i>${esc(n)} (${esc(unit)})</span>`).join("") +
      `<span><i style="border-color:#f2617a;border-top-style:dashed"></i>Trung bình trượt 3 kỳ</span>`;
    $("trendChart").innerHTML = chart(points, lines, new Set(anomalies.map((r) => A.periodKey(r.measuredAt, period))));

    const WORD = { up: "tăng", down: "giảm", stable: "tương đối ổn định" };
    const parts = names.map((name, i) => {
      const t = A.trend(records, i);
      if (!t) return `${name}: cần ít nhất 3 lần đo ở các thời điểm khác nhau.`;
      const sign = t.slopePerWeek >= 0 ? "+" : "";
      return `${name}: xu hướng ${WORD[t.direction]} (${sign}${t.slopePerWeek.toFixed(2)} ${unit}/tuần).`;
    });
    const latest = points[points.length - 1];
    latest.values.forEach((v, i) => {
      const goal = cfg.goal?.[i];
      if (goal != null && (type !== "blood_glucose" || context !== "all")) {
        const diff = v - goal;
        parts.push(`Kỳ gần nhất ${Math.abs(diff) < 0.05 ? "đạt" : diff > 0 ? `cao hơn ${diff.toFixed(1)} ${unit} so với` : `thấp hơn ${(-diff).toFixed(1)} ${unit} so với`} mục tiêu.`);
      }
    });
    if (anomalies.length) parts.push(`${anomalies.length} lần đo bất thường so với các lần khác (chấm cam, theo Z-score).`);
    const warned = records.filter((r) => A.evaluate(r, records, cfg).some((w) => w.type !== "sudden")).length;
    parts.push(warned
      ? `${warned}/${records.length} lần đo vượt ngưỡng. Nên đo lại đúng điều kiện và trao đổi với bác sĩ nếu lặp lại.`
      : "Các lần đo đều trong ngưỡng. Tiếp tục ghi nhận đều đặn.");
    $("trendSummary").innerHTML = parts.map(esc).join("<br>") +
      `<br><small>Phân tích tự động bằng trung bình trượt, hồi quy tuyến tính và Z-score; chỉ để tham khảo, không phải chẩn đoán hay lời khuyên điều trị.</small>`;
  }

  /* ---------- Chung ---------- */
  function fillSelects() {
    const options = Object.entries(metrics()).map(([v, i]) => `<option value="${v}">${esc(i.label)}</option>`).join("");
    for (const id of ["metricTypeSelect", "thresholdMetricSelect", "trendMetric", "historyFilterSelect"]) {
      const el = $(id), current = el.value;
      el.innerHTML = (id === "historyFilterSelect" ? '<option value="all">Tất cả chỉ số</option>' : "") + options;
      if ([...el.options].some((o) => o.value === current)) el.value = current;
    }
  }

  const refresh = () => { renderHistory(); renderTrend(); };

  function refreshAll() {
    fillSelects();
    resetForm();
    renderThresholdFields();
    renderSavedThresholds();
    refresh();
  }

  // Thêm nhiều bản ghi, bỏ dòng lỗi và dòng trùng
  function importRecords(rows) {
    const list = loadRecords();
    const info = metrics();
    const sig = (r) => [r.metricType, r.measuredAt, r.context || ""].join("|");
    const seen = new Set(list.map(sig));
    let added = 0;
    const errors = [];
    rows.forEach((row, i) => {
      const rec = { ...row, id: `rec_${Date.now()}_${i}`, note: row.note || "" };
      if (rec.metricType !== "blood_glucose") { delete rec.context; rec.unit = info[rec.metricType]?.unit; }
      const error = A.validate(rec, info);
      if (error) return errors.push(`Dòng ${i + 2}: ${error}`);
      if (seen.has(sig(rec))) return;
      seen.add(sig(rec));
      list.push(rec);
      added++;
    });
    save("records", list);
    refresh();
    banner(errors.length ? "warn" : "ok",
      `Đã thêm ${added} bản ghi, bỏ qua ${rows.length - added} dòng trùng hoặc lỗi.` +
      (errors.length ? "<br>" + errors.slice(0, 5).map(esc).join("<br>") : ""));
  }

  function sampleRows() {
    const rows = [];
    for (let i = 29; i >= 0; i--) {
      const d = new Date();
      d.setDate(d.getDate() - i - 1);
      d.setHours(7, 0, 0, 0);
      const measuredAt = localISO(d), k = 29 - i, note = "Dữ liệu giả lập";
      const r1 = (v) => Math.round(v * 10) / 10;
      rows.push(
        { metricType: "blood_pressure", measuredAt, note, systolic: Math.round(118 + k * 0.6 + 4 * Math.sin(k)), diastolic: Math.round(76 + k * 0.2 + 3 * Math.cos(k)) },
        { metricType: "weight", measuredAt, note, value: r1(60 + k * 0.08) },
        { metricType: "blood_glucose", measuredAt, note, value: k === 20 ? 8.9 : r1(5.1 + 0.3 * Math.sin(k / 2)), unit: "mmol/L", context: "fasting" },
        { metricType: "heart_rate", measuredAt, note, value: Math.round(74 + 6 * Math.sin(k / 3)) },
        { metricType: "sleep", measuredAt, note, value: r1(7.4 + 0.9 * Math.sin(k / 2.5)) },
      );
    }
    return rows;
  }

  function openTab(id) {
    document.querySelectorAll(".tracker-tab").forEach((b) => b.classList.toggle("active", b.dataset.trackerTab === id));
    document.querySelectorAll(".tracker-panel").forEach((p) => p.classList.toggle("active", p.id === id));
  }
  document.querySelectorAll(".tracker-tab").forEach((b) => (b.onclick = () => openTab(b.dataset.trackerTab)));
  document.querySelectorAll("[data-open-tab]").forEach((a) => (a.onclick = () => openTab(a.dataset.openTab)));

  $("metricTypeSelect").onchange = () => renderMetricFields();
  $("thresholdMetricSelect").onchange = renderThresholdFields;
  $("metricMeasuredAt").onchange = (e) => setMeasuredAt(e.target.value);
  $("historyFilterSelect").onchange = renderHistory;
  for (const id of ["trendMetric", "trendContext", "trendPeriod", "trendRange"]) $(id).onchange = renderTrend;

  $("trackerUserId").onchange = () => {
    refreshAll();
    banner("ok", `Đã chuyển sang dữ liệu của tài khoản <strong>${esc(userId())}</strong>.`);
  };

  $("healthMetricForm").onsubmit = (e) => {
    e.preventDefault();
    const rec = readForm();
    const error = A.validate(rec, metrics());
    if (error) return banner("err", esc(error));
    const list = loadRecords().filter((r) => r.id !== rec.id);
    list.push(rec);
    save("records", list);
    resetForm();
    refresh();
    const warnings = A.evaluate(rec, list, threshold(rec.metricType));
    if (!warnings.length) return banner("ok", "Đã lưu chỉ số. Chỉ số nằm trong ngưỡng.");
    banner(warnings.some((w) => w.type === "danger") ? "err" : "warn",
      `<strong>Đã lưu chỉ số. Phát hiện cảnh báo:</strong><br>• ${warnings.map((w) => esc(w.text)).join("<br>• ")}`);
  };

  $("metricHistoryList").onclick = (e) => {
    const { del, edit } = e.target.dataset;
    if (del) {
      if (!confirm("Xóa bản ghi này?")) return;
      save("records", loadRecords().filter((r) => r.id !== del));
      if (editingId === del) resetForm();
      refresh();
    } else if (edit) {
      const rec = loadRecords().find((r) => r.id === edit);
      if (!rec) return;
      editingId = rec.id;
      $("metricTypeSelect").value = rec.metricType;
      renderMetricFields(rec);
      setMeasuredAt(rec.measuredAt);
      $("metricNoteInput").value = rec.note || "";
      $("saveMetricBtn").textContent = "Cập nhật chỉ số";
      $("healthMetricForm").scrollIntoView({ block: "nearest" });
    }
  };

  $("thresholdConfigForm").onsubmit = (e) => {
    e.preventDefault();
    const type = $("thresholdMetricSelect").value;
    const cfg = readThreshold(type);
    if (typeof cfg === "string") return banner("err", cfg);
    save("thresholds", { ...load("thresholds", {}), [type]: cfg });
    renderSavedThresholds();
    refresh();
    banner("ok", `Đã lưu ngưỡng cho <strong>${esc(metrics()[type].label)}</strong>.`);
  };

  $("resetThreshold").onclick = () => {
    const all = load("thresholds", {});
    delete all[$("thresholdMetricSelect").value];
    save("thresholds", all);
    renderThresholdFields();
    renderSavedThresholds();
    refresh();
    banner("ok", "Đã khôi phục ngưỡng mặc định.");
  };

  $("customTypeForm").onsubmit = (e) => {
    e.preventDefault();
    const label = $("ctName").value.trim(), unit = $("ctUnit").value.trim();
    const minVal = Number($("ctMin").value), maxVal = Number($("ctMax").value);
    if (!label || !unit || !(minVal > 0) || !(maxVal > minVal)) {
      return banner("err", "Nhập đủ tên, đơn vị, ngưỡng dưới và ngưỡng trên hợp lệ.");
    }
    save("types", [...load("types", []), { id: `custom_${Date.now()}`, label, unit, minVal, maxVal }]);
    e.target.reset();
    fillSelects();
    renderSavedThresholds();
    banner("ok", `Đã thêm chỉ số <strong>${esc(label)}</strong>.`);
  };

  $("csvFile").onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    if (file.size > 1_000_000) return banner("err", "File quá lớn (tối đa 1 MB).");
    importRecords(A.parseCSV(await file.text(), metrics()));
    e.target.value = "";
  };

  $("exportCsv").onclick = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\uFEFF" + A.toCSV(A.sortByTime(loadRecords()), metrics())], { type: "text/csv" }));
    a.download = "chi_so_suc_khoe.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };

  $("deleteAll").onclick = () => {
    const count = loadRecords().length;
    if (!count) return banner("warn", "Không có chỉ số nào để xóa.");
    if (!confirm(`Xóa tất cả ${count} chỉ số đã lưu của tài khoản "${userId()}"? Không thể hoàn tác.`)) return;
    save("records", []);
    resetForm();
    refresh();
    banner("ok", `Đã xóa ${count} chỉ số.`);
  };

  $("loadSample").onclick = () => importRecords(sampleRows());

  refreshAll();
})();
