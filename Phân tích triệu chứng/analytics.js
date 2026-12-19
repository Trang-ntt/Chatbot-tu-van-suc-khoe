/* Xử lý số liệu: cảnh báo, gộp theo kỳ, xu hướng, CSV.
   Không đụng tới giao diện. Cùng cách tính với app/analytics.py. */
(function (root) {
  "use strict";

  const MGDL_PER_MMOL = 18;
  const toMmol = (value, unit) =>
    unit === "mg/dL" ? value / MGDL_PER_MMOL : value;

  const METRICS = {
    blood_pressure: { label: "Huyết áp", unit: "mmHg" },
    weight: { label: "Cân nặng", unit: "kg", max: 500 },
    blood_glucose: { label: "Đường huyết", unit: "mmol/L" },
    heart_rate: { label: "Nhịp tim", unit: "lần/phút", max: 300 },
    sleep: { label: "Giấc ngủ", unit: "giờ", max: 24 },
  };

  // Nguồn của từng ngưỡng mặc định: xem docs/DATA_MODEL.md
  const DEFAULT_THRESHOLDS = {
    blood_pressure: {
      systolicMin: 90,
      systolicMax: 140,
      diastolicMin: 60,
      diastolicMax: 90,
      suddenEnabled: true,
      suddenPct: 20,
      source:
        "Bộ Y tế, QĐ 3192/QĐ-BYT (2010): từ 140/90 là cao; NHS: dưới 90/60 là thấp",
      context:
        "Người trưởng thành, đo tại cơ sở y tế. Tự đo tại nhà thì mức cao là từ 135/85.",
    },
    weight: {
      minVal: 40,
      maxVal: 120,
      suddenEnabled: true,
      suddenPct: 5,
      source: "Không có ngưỡng chuẩn chung, người dùng tự đặt",
      context: "Cân buổi sáng, trước ăn.",
    },
    blood_glucose: {
      unit: "mmol/L",
      fasting: { minVal: 3.9, maxVal: 5.6 },
      postprandial: { minVal: 3.9, maxVal: 7.8 },
      other: { minVal: 3.9, maxVal: 11 },
      suddenEnabled: true,
      suddenPct: 25,
      source:
        "ADA: đói dưới 100 mg/dL, 2 giờ dưới 140 mg/dL, hạ đường huyết dưới 70 mg/dL; NHS: sau ăn trên 11 mmol/L là quá cao",
      context: "So sánh các lần đo cùng bối cảnh.",
    },
    heart_rate: {
      minVal: 60,
      maxVal: 100,
      suddenEnabled: true,
      suddenPct: 25,
      source: "Mayo Clinic: nhịp tim nghỉ người trưởng thành 60-100",
      context: "Đo khi ngồi nghỉ. Vận động viên có thể thấp hơn.",
    },
    sleep: {
      minVal: 7,
      maxVal: 9,
      suddenEnabled: true,
      suddenPct: 25,
      source: "CDC: người lớn nên ngủ từ 7 giờ; mức trên 9 giờ do ứng dụng đặt",
      context: "Tổng thời gian ngủ trong 24 giờ.",
    },
  };

  const seriesOf = (r) =>
    r.metricType === "blood_pressure"
      ? [r.systolic, r.diastolic]
      : r.metricType === "blood_glucose"
        ? [toMmol(r.value, r.unit)]
        : [r.value];

  // Cũ trước, mới sau (theo thời điểm đo, không theo thứ tự nhập).
  const sortByTime = (records) =>
    [...records].sort(
      (a, b) => new Date(a.measuredAt) - new Date(b.measuredAt),
    );

  function findPrevious(records, rec) {
    const t = new Date(rec.measuredAt);
    return (
      sortByTime(records)
        .filter(
          (r) =>
            r !== rec &&
            (rec.id === undefined || r.id !== rec.id) &&
            r.metricType === rec.metricType &&
            (rec.metricType !== "blood_glucose" || r.context === rec.context) &&
            new Date(r.measuredAt) < t,
        )
        .pop() || null
    );
  }

  function limitsFor(cfg, rec) {
    if (rec.metricType === "blood_glucose") {
      const c = cfg[rec.context || "fasting"];
      return [
        { min: toMmol(c.minVal, cfg.unit), max: toMmol(c.maxVal, cfg.unit) },
      ];
    }
    if (rec.metricType === "blood_pressure") {
      return [
        { min: cfg.systolicMin, max: cfg.systolicMax },
        { min: cfg.diastolicMin, max: cfg.diastolicMax },
      ];
    }
    return [{ min: cfg.minVal, max: cfg.maxVal }];
  }

  // Mức nguy hiểm cố định, người dùng không chỉnh được.
  function dangerMessage(rec) {
    if (
      rec.metricType === "blood_pressure" &&
      (rec.systolic >= 180 || rec.diastolic >= 110)
    ) {
      return "Huyết áp ở mức rất cao (từ 180/110). Hãy đến cơ sở y tế sớm; nếu đau ngực, khó thở, yếu liệt hoặc lơ mơ, gọi 115 ngay.";
    }
    if (rec.metricType === "blood_glucose") {
      const v = toMmol(rec.value, rec.unit);
      if (v < 3)
        return "Đường huyết rất thấp (dưới 3,0 mmol/L). Cần xử trí ngay; nếu lơ mơ hoặc ngất, gọi 115.";
      if (v > 11)
        return "Đường huyết quá cao (trên 11 mmol/L). Hãy liên hệ cơ sở y tế; nếu nôn, thở nhanh hoặc lơ mơ, gọi 115.";
    }
    return null;
  }

  function evaluate(rec, records, cfg) {
    const warnings = [];
    const values = seriesOf(rec);
    const limits = limitsFor(cfg, rec);
    const names =
      rec.metricType === "blood_pressure"
        ? ["Huyết áp tâm thu", "Huyết áp tâm trương"]
        : [null];
    values.forEach((v, i) => {
      const { min, max } = limits[i];
      // Huyết áp: chạm ngưỡng trên đã là cao (>= 140/90)
      const high =
        rec.metricType === "blood_pressure" ? v >= max : v > max + 1e-9;
      if (high || v < min - 1e-9) {
        warnings.push({
          type: high ? "high" : "low",
          text: `${names[i] || "Chỉ số"} ${high ? "cao hơn" : "thấp hơn"} ngưỡng.`,
        });
      }
    });
    const prev = findPrevious(records, rec);
    if (prev && cfg.suddenEnabled) {
      const before = seriesOf(prev);
      const pct = Math.max(
        ...values.map((v, i) =>
          before[i] ? (Math.abs(v - before[i]) / before[i]) * 100 : 0,
        ),
      );
      if (pct >= cfg.suddenPct) {
        warnings.push({
          type: "sudden",
          text: `Thay đổi đột ngột ${pct.toFixed(1)}% so với lần đo trước.`,
        });
      }
    }
    const danger = dangerMessage(rec);
    if (danger) warnings.push({ type: "danger", text: danger });
    else if (
      rec.metricType === "heart_rate" &&
      warnings.some((w) => w.type === "high" || w.type === "low")
    ) {
      warnings.push({
        type: "advice",
        text: "Nếu kèm ngất, chóng mặt hoặc khó thở, hãy đi khám ngay.",
      });
    }
    return warnings;
  }

  const pad = (n) => String(n).padStart(2, "0");
  const dayKey = (d) =>
    `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

  function periodKey(measuredAt, period) {
    const d = new Date(measuredAt);
    if (period === "month") return dayKey(d).slice(0, 7);
    if (period === "week") d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); // thứ Hai
    return dayKey(d);
  }

  function aggregate(records, period) {
    const groups = new Map();
    for (const r of sortByTime(records)) {
      const key = periodKey(r.measuredAt, period);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(seriesOf(r));
    }
    return [...groups].map(([label, rows]) => ({
      label,
      values: rows[0].map(
        (_, i) => rows.reduce((s, v) => s + v[i], 0) / rows.length,
      ),
    }));
  }

  const mean = (a) => a.reduce((s, v) => s + v, 0) / a.length;

  const movingAverage = (values, window = 3) =>
    values.map((_, i) =>
      mean(values.slice(Math.max(0, i - window + 1), i + 1)),
    );

  function linearRegression(xs, ys) {
    const mx = mean(xs),
      my = mean(ys);
    const den = xs.reduce((s, x) => s + (x - mx) ** 2, 0);
    const slope = den
      ? xs.reduce((s, x, i) => s + (x - mx) * (ys[i] - my), 0) / den
      : 0;
    return { slope, intercept: my - slope * mx };
  }

  // Thay đổi ước tính trên cả khoảng >= 5% trung bình mới coi là tăng/giảm.
  function trend(records, index = 0) {
    const sorted = sortByTime(records);
    if (sorted.length < 3) return null;
    const t0 = new Date(sorted[0].measuredAt);
    const xs = sorted.map((r) => (new Date(r.measuredAt) - t0) / 86400000);
    const ys = sorted.map((r) => seriesOf(r)[index]);
    const span = xs[xs.length - 1];
    if (!span) return null;
    const { slope } = linearRegression(xs, ys);
    const changePct = ((slope * span) / mean(ys)) * 100;
    const direction =
      Math.abs(changePct) < 5 ? "stable" : changePct > 0 ? "up" : "down";
    return { slopePerWeek: slope * 7, changePct, direction };
  }

  // Điểm bất thường: |z| > 2.5, cần ít nhất 8 lần đo.
  function zScoreAnomalies(records, limit = 2.5) {
    if (records.length < 8) return [];
    const columns = records.map(seriesOf);
    const out = new Set();
    columns[0].forEach((_, i) => {
      const ys = columns.map((c) => c[i]);
      const m = mean(ys);
      const sd = Math.sqrt(mean(ys.map((y) => (y - m) ** 2)));
      if (sd)
        ys.forEach((y, k) => {
          if (Math.abs((y - m) / sd) > limit) out.add(k);
        });
    });
    return [...out].sort((a, b) => a - b).map((k) => records[k]);
  }

  // Kiểm tra một bản ghi; trả về thông báo lỗi hoặc null.
  function validate(rec, metrics = METRICS) {
    const info = metrics[rec.metricType];
    if (!info) return "Loại chỉ số không hợp lệ.";
    const t = new Date(rec.measuredAt);
    if (!rec.measuredAt || Number.isNaN(t.getTime()))
      return "Thời điểm đo không hợp lệ.";
    if (t > new Date(Date.now() + 5 * 60000))
      return "Thời điểm đo không được ở tương lai.";
    const ok = (v, max) => Number.isFinite(v) && v > 0 && v <= max;
    if (rec.metricType === "blood_pressure") {
      if (!ok(rec.systolic, 350) || !ok(rec.diastolic, 250))
        return "Huyết áp phải là số dương hợp lệ.";
      if (rec.systolic <= rec.diastolic)
        return "Tâm thu phải lớn hơn tâm trương.";
      return null;
    }
    if (rec.metricType === "blood_glucose") {
      if (!["mmol/L", "mg/dL"].includes(rec.unit))
        return "Đơn vị đường huyết phải là mmol/L hoặc mg/dL.";
      if (!["fasting", "postprandial", "other"].includes(rec.context))
        return "Bối cảnh đo không hợp lệ.";
      return ok(rec.value, rec.unit === "mmol/L" ? 60 : 1000)
        ? null
        : "Giá trị đường huyết không hợp lệ.";
    }
    return ok(rec.value, info.max || 100000)
      ? null
      : "Giá trị chỉ số không hợp lệ.";
  }

  // Cột trong file CSV: [tên trong chương trình, tên tiếng Việt]
  const CSV_COLUMNS = [
    ["metricType", "Loại chỉ số"],
    ["measuredAt", "Thời điểm đo"],
    ["value", "Giá trị"],
    ["systolic", "Tâm thu"],
    ["diastolic", "Tâm trương"],
    ["unit", "Đơn vị"],
    ["context", "Bối cảnh"],
    ["note", "Ghi chú"],
  ];
  const CONTEXTS = {
    fasting: "Lúc đói",
    postprandial: "Sau ăn 2 giờ",
    other: "Thời điểm khác",
  };

  // So khớp không phân biệt hoa thường và dấu
  const plain = (s) =>
    String(s ?? "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[đĐ]/g, "d")
      .toLowerCase()
      .replace(/\s+/g, " ")
      .trim();

  // Trả về mã tương ứng với tên tiếng Việt hoặc mã tiếng Anh
  function toCode(text, names) {
    const wanted = plain(text);
    const found = Object.entries(names).find(
      ([code, label]) => plain(code) === wanted || plain(label) === wanted,
    );
    return found ? found[0] : String(text ?? "").trim();
  }

  // Nhận 17/11/2026 07:00 (ngày/tháng/năm) hoặc 2026-11-17T07:00
  function toISOTime(text) {
    const s = String(text ?? "").trim();
    let m = s.match(
      /^(\d{1,2})[/-](\d{1,2})[/-](\d{4})(?:[ T]+(\d{1,2}):(\d{2})(?::\d{2})?)?$/,
    );
    let parts = m && [m[3], m[2], m[1], m[4], m[5]];
    if (!parts) {
      m = s.match(
        /^(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T]+(\d{1,2}):(\d{2})(?::\d{2})?)?$/,
      );
      parts = m && m.slice(1);
    }
    if (!parts) return "";
    const [y, mo, d, h, mi] = parts.map((v) => Number(v || 0));
    const date = new Date(y, mo - 1, d, h, mi);
    if (date.getMonth() !== mo - 1 || date.getDate() !== d || h > 23 || mi > 59)
      return "";
    return `${dayKey(date)}T${pad(h)}:${pad(mi)}`;
  }

  const metricNames = (metrics) =>
    Object.fromEntries(
      Object.entries(metrics).map(([code, info]) => [code, info.label]),
    );

  // Xuất tiếng Việt, ngăn cách bằng ";" để Excel tiếng Việt mở đúng cột
  function toCSV(records, metrics = METRICS) {
    const names = metricNames(metrics);
    const cell = (r, k) => {
      let v = r[k];
      if (v == null) return "";
      if (k === "metricType") v = names[v] || v;
      else if (k === "context") v = CONTEXTS[v] || v;
      else if (k === "measuredAt")
        v = String(v).replace(/^(\d{4})-(\d\d)-(\d\d)T/, "$3/$2/$1 ");
      else if (typeof v === "number") v = String(v).replace(".", ",");
      let s = String(v);
      if (/^[=+\-@]/.test(s)) s = "'" + s; // chặn công thức khi mở bằng Excel
      return /[";,\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    return [
      CSV_COLUMNS.map((c) => c[1]).join(";"),
      ...records.map((r) => CSV_COLUMNS.map(([k]) => cell(r, k)).join(";")),
    ].join("\r\n");
  }

  function parseCSV(text, metrics = METRICS) {
    const rows = [];
    let row = [],
      field = "",
      quoted = false;
    const s = text.replace(/^\uFEFF/, "");
    const first = s.split("\n")[0];
    const separator = [";", "\t", ","].find((c) => first.includes(c)) || ",";
    for (let i = 0; i < s.length; i++) {
      const c = s[i];
      if (quoted) {
        if (c !== '"') field += c;
        else if (s[i + 1] === '"') {
          field += '"';
          i++;
        } else quoted = false;
      } else if (c === '"') quoted = true;
      else if (c === separator) {
        row.push(field);
        field = "";
      } else if (c === "\n") {
        row.push(field.replace(/\r$/, ""));
        rows.push(row);
        row = [];
        field = "";
      } else field += c;
    }
    if (field || row.length) {
      row.push(field.replace(/\r$/, ""));
      rows.push(row);
    }
    const columnNames = Object.fromEntries(CSV_COLUMNS);
    const header = (rows.shift() || []).map((h) => toCode(h, columnNames));
    const names = metricNames(metrics);
    return rows
      .filter((r) => r.some((v) => v !== ""))
      .map((r) => {
        const o = Object.fromEntries(header.map((h, i) => [h, r[i] ?? ""]));
        o.metricType = toCode(o.metricType, names);
        o.context = toCode(o.context, CONTEXTS);
        o.measuredAt = toISOTime(o.measuredAt);
        for (const k of ["value", "systolic", "diastolic"]) {
          o[k] = o[k]
            ? Number(String(o[k]).trim().replace(",", "."))
            : undefined;
        }
        return o;
      });
  }

  const api = {
    METRICS,
    DEFAULT_THRESHOLDS,
    toMmol,
    seriesOf,
    sortByTime,
    findPrevious,
    limitsFor,
    dangerMessage,
    evaluate,
    periodKey,
    aggregate,
    movingAverage,
    linearRegression,
    trend,
    zScoreAnomalies,
    validate,
    toCSV,
    parseCSV,
  };
  if (typeof module !== "undefined") module.exports = api;
  else root.Analytics = api;
})(this);
