/* =========================================================
   PHÂN TÍCH TRIỆU CHỨNG - ĐỒNG BỘ VỚI CHATBOT
   Dữ liệu (triệu chứng, bệnh, tên tiếng Việt, đồng nghĩa, độ tuổi,
   ma trận xác suất) nằm trong du_lieu_bot.js, được sinh từ cùng các
   file mà bot.py dùng. Cách tính điểm giống hàm tinh() của bot.py.
========================================================= */

const D = DU_LIEU_BOT;
const SO_TC = D.soTrieuChung;
const SO_BENH = D.soBenh;
const SO_KET_QUA = 1; // Chỉ hiển thị bệnh có điểm phù hợp tương đối cao nhất

/* ---------- Giải mã ma trận P (bệnh x triệu chứng) ---------- */
let LOGP = null;
let LOGP_PROMISE = null;
async function napMaTranXacSuat() {
  if (LOGP !== null) return LOGP;
  if (LOGP_PROMISE !== null) return LOGP_PROMISE;
  LOGP_PROMISE = (async () => {
    // Ma trận được nén gzip để giảm dung lượng tải từ khoảng 777 KB xuống khoảng 33 KB.
    if (typeof DecompressionStream === "undefined") {
      throw new Error(
        "Trình duyệt chưa hỗ trợ giải nén dữ liệu. Hãy dùng Chrome hoặc Edge bản mới.",
      );
    }
    const bin = atob(D.Pz);
    const compressed = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) compressed[i] = bin.charCodeAt(i);
    const stream = new Blob([compressed])
      .stream()
      .pipeThrough(new DecompressionStream("gzip"));
    const buffer = await new Response(stream).arrayBuffer();
    const u16 = new Uint16Array(buffer);
    const out = new Float64Array(u16.length);
    for (let i = 0; i < u16.length; i++) out[i] = -u16[i] / D.heSo;
    LOGP = out;
    return LOGP;
  })();
  try {
    return await LOGP_PROMISE;
  } catch (error) {
    LOGP_PROMISE = null;
    throw error;
  }
}

/* ---------- Tiện ích ---------- */
// Giống norm() của bot.py: bỏ dấu, đ -> d, chữ thường
function norm(s) {
  return String(s)
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/đ/g, "d")
    .replace(/\s+/g, " ")
    .trim();
}

function escapeHtml(s) {
  return String(s).replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
}

const CHI_SO_TC = new Map(D.trieuChung.map((t, i) => [t.en, i]));

// Giống nhom_tuoi() của bot.py
function nhomTuoi(tuoi) {
  if (tuoi <= 5) return "Trẻ nhỏ (0–5 tuổi)";
  if (tuoi <= 12) return "Trẻ em (6–12 tuổi)";
  if (tuoi <= 17) return "Thanh thiếu niên (13–17 tuổi)";
  if (tuoi <= 39) return "Người trưởng thành trẻ (18–39 tuổi)";
  if (tuoi <= 59) return "Trung niên (40–59 tuổi)";
  return "Người cao tuổi (từ 60 tuổi)";
}

// Giống thong_tin_tuoi() của bot.py (chỉ để tham khảo, không đổi điểm)
function thongTinTuoi(benh, tuoi, gioi) {
  const r = benh.tuoi;
  if (!r) {
    return {
      nhom: "Chưa có dữ liệu tuổi đáng tin cậy",
      phuHop: "Chưa đủ dữ liệu",
      ghiChu: "Không dùng tuổi để loại trừ bệnh này.",
    };
  }
  if (r.gioi === "Nam / người có tuyến tiền liệt" && gioi === "nu") {
    return {
      nhom: r.nhom,
      phuHop: "Không áp dụng theo giới tính khai báo",
      ghiChu:
        "Bệnh này liên quan đến tuyến tiền liệt; không áp dụng cho người khai báo giới tính nữ.",
    };
  }
  let phuHop;
  if (r.loai === "Độ tuổi khởi phát") {
    phuHop = "Thông tin về tuổi khởi phát, không phải giới hạn tuổi hiện tại";
  } else {
    phuHop =
      tuoi >= r.min && tuoi <= r.max
        ? "Nằm trong khoảng tuổi thường gặp"
        : "Ngoài khoảng tuổi thường gặp";
  }
  return { nhom: r.nhom, phuHop, ghiChu: r.ghiChu };
}

/* ---------- Tính điểm: giống bot.tinh() ---------- */
// co: mảng chỉ số triệu chứng người dùng có. Trả về [{diem, j}] top n.
function tinhDiem(co, n) {
  if (co.length === 0) return [];
  const s = new Float64Array(SO_BENH);
  let max = -Infinity;
  for (let j = 0; j < SO_BENH; j++) {
    let t = 0;
    const base = j * SO_TC;
    for (const i of co) t += LOGP[base + i];
    s[j] = t;
    if (t > max) max = t;
  }
  let tong = 0;
  for (let j = 0; j < SO_BENH; j++) {
    s[j] = Math.exp(s[j] - max);
    tong += s[j];
  }
  const ds = [];
  for (let j = 0; j < SO_BENH; j++) ds.push({ diem: s[j] / tong, j });
  ds.sort((a, b) => b.diem - a.diem);
  return ds.slice(0, n);
}

/* ---------- Cảnh báo: tương ứng phan_loai_canh_bao() ---------- */
function phanLoaiCanhBao(chon) {
  const khan = chon.filter((en) => D.khanCap.includes(en));
  const som = chon.filter((en) => D.canDanhGiaSom.includes(en));
  if (khan.length) return { muc: "khan_cap", ds: khan };
  if (som.length) return { muc: "can_danh_gia_som", ds: som };
  return { muc: null, ds: [] };
}

const tenTC = (en) => D.trieuChung[CHI_SO_TC.get(en)].vi;

/* ---------- Giao diện chọn triệu chứng ---------- */
function dungDanhSachTrieuChung() {
  const list = document.getElementById("symptomsList");
  const frag = document.createDocumentFragment();
  D.trieuChung.forEach((t) => {
    const label = document.createElement("label");
    label.className = "symptom-card";
    label.dataset.category = t.nhom;
    // chuỗi tìm kiếm không dấu: tên Việt + tên Anh + đồng nghĩa của chatbot
    label.dataset.search = norm([t.vi, t.en, ...t.dn].join(" | "));
    const input = document.createElement("input");
    input.type = "checkbox";
    input.value = t.en;
    const span = document.createElement("span");
    span.textContent = t.vi;
    label.append(input, " ", span);
    frag.appendChild(label);
  });
  list.appendChild(frag);
}

function dungNhomLoc() {
  const box = document.getElementById("categoryFilters");
  const dem = {};
  D.trieuChung.forEach((t) => (dem[t.nhom] = (dem[t.nhom] || 0) + 1));
  ["Tất cả", ...D.nhom.filter((n) => dem[n])].forEach((ten, k) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "category-chip" + (k === 0 ? " active" : "");
    b.dataset.category = ten;
    b.textContent = ten;
    box.appendChild(b);
  });
}

// Triệu chứng loại trừ nhau (diarrhea/constipation...)
function xuLyXungDot() {
  const hop = (en) =>
    document.querySelector(`.symptoms input[value="${CSS.escape(en)}"]`);
  document
    .querySelectorAll('.symptoms input[type="checkbox"]')
    .forEach((cb) => {
      cb.addEventListener("change", () => {
        D.xungDot.forEach(([a, b]) => {
          if (cb.value !== a && cb.value !== b) return;
          const doi = hop(cb.value === a ? b : a);
          if (!doi) return;
          doi.disabled = cb.checked;
          doi.parentElement.classList.toggle("disabled-symptom", cb.checked);
          if (cb.checked) doi.checked = false;
        });
      });
    });
}

function getSelectedSymptoms() {
  return [
    ...document.querySelectorAll('.symptoms input[type="checkbox"]:checked'),
  ].map((cb) => cb.value);
}

function thongBao(msg) {
  const result = document.getElementById("result");
  result.style.display = "block";
  result.innerHTML = `<h2>Thông báo</h2><p>${msg}</p>`;
  result.scrollIntoView({ behavior: "smooth", block: "start" });
}

/* ---------- Phân tích ---------- */
async function analyzeSymptoms() {
  const ageInput = document.getElementById("age");
  const gioi = document.getElementById("gender").value;
  const duration = Number(document.getElementById("duration").value);
  const severity = document.getElementById("severity").value;
  const result = document.getElementById("result");
  const chon = getSelectedSymptoms();

  const age = Number(ageInput.value);
  // Giống app.py: tuổi nguyên từ 1 đến 119
  if (
    ageInput.value.trim() === "" ||
    !Number.isInteger(age) ||
    age < 1 ||
    age > 119
  ) {
    return thongBao("Vui lòng nhập tuổi hợp lệ từ 1 đến 119.");
  }
  if (gioi !== "nam" && gioi !== "nu") {
    return thongBao("Vui lòng chọn giới tính nam hoặc nữ.");
  }
  if (chon.length === 0)
    return thongBao("Vui lòng chọn ít nhất một triệu chứng.");

  try {
    await napMaTranXacSuat();
  } catch (error) {
    console.error(error);
    return thongBao(
      "Không thể tải ma trận dữ liệu. Vui lòng mở trang bằng Live Server trên Chrome hoặc Edge bản mới.",
    );
  }
  const idx = chon.map((en) => CHI_SO_TC.get(en)).sort((a, b) => a - b);
  const top = tinhDiem(idx, SO_KET_QUA);
  const canhBao = phanLoaiCanhBao(chon);

  let html = `
    <h2>Kết quả phân tích sơ bộ</h2>
    <p><strong>Tuổi:</strong> ${age} (${nhomTuoi(age)}) &nbsp;|&nbsp;
       <strong>Giới tính:</strong> ${gioi === "nam" ? "Nam" : "Nữ"}</p>
    <p><strong>Triệu chứng đã chọn:</strong>
       ${escapeHtml(chon.map(tenTC).join(", "))}</p>
    <p>Điểm là mức độ phù hợp tương đối trong nhóm ${SO_BENH} bệnh của mô hình,
       không phải xác suất mắc bệnh thực tế hay chẩn đoán.</p>`;

  if (canhBao.muc === "khan_cap") {
    html += `<div class="warning"><strong>Cảnh báo khẩn:</strong>
      Bạn đã chọn dấu hiệu ${escapeHtml(canhBao.ds.map(tenTC).join(", "))}.
      Nếu dấu hiệu xuất hiện đột ngột hoặc nghiêm trọng, hãy gọi cấp cứu
      hoặc đến cơ sở y tế ngay. Không chờ kết quả từ ứng dụng.</div>`;
  } else if (canhBao.muc === "can_danh_gia_som") {
    html += `<div class="warning"><strong>Lưu ý:</strong>
      Triệu chứng ${escapeHtml(canhBao.ds.map(tenTC).join(", "))}
      cần được nhân viên y tế đánh giá sớm, nhất là khi nặng lên
      hoặc xuất hiện đột ngột.</div>`;
  }

  html += `<h3>Bệnh có mức độ phù hợp tương đối cao nhất</h3>`;
  top.forEach(({ diem, j }, k) => {
    const b = D.benh[j];
    const t = thongTinTuoi(b, age, gioi);
    const pct = Math.round(diem * 10000) / 100;
    const chiTiet = idx
      .map((i) => {
        const p = Math.exp(LOGP[j * SO_TC + i]);
        return `${escapeHtml(D.trieuChung[i].vi)} (${Math.round(p * 100)}%)`;
      })
      .join(", ");
    html += `
      <div class="disease-result">
        <h3>${k + 1}. ${escapeHtml(b.vi)}
          <span class="en-name">${escapeHtml(b.en)}</span></h3>
        <p><strong>Điểm phù hợp tương đối:</strong> ${pct}%</p>
        <div class="score-bar"><i style="width:${Math.min(100, pct)}%"></i></div>
        <p class="small-note"><strong>Tỷ lệ triệu chứng bạn chọn xuất hiện ở bệnh này
          (trong dữ liệu):</strong> ${chiTiet}</p>
        <p><strong>Nhóm tuổi thường gặp:</strong> ${escapeHtml(t.nhom)}</p>
        <p><strong>Đối chiếu tuổi:</strong> ${escapeHtml(t.phuHop)}</p>
        <p class="small-note">${escapeHtml(t.ghiChu)}</p>
      </div>`;
  });

  if (severity === "nặng" || duration >= 8) {
    html += `<div class="warning">Triệu chứng được đánh giá là nặng hoặc kéo dài
      trên 7 ngày. Bạn nên được nhân viên y tế đánh giá.</div>`;
  }

  html += `
    <div class="warning">Điểm là mức độ phù hợp tương đối trong nhóm bệnh của mô
      hình, không phải xác suất mắc bệnh thực tế hay chẩn đoán. Hãy liên hệ cơ sở
      y tế để được thăm khám.</div>
    <button id="reloadBtn" class="reload" type="button">Tải lại để nhập mới</button>`;

  result.innerHTML = html;
  result.style.display = "block";
  result.scrollIntoView({ behavior: "smooth", block: "start" });

  document.getElementById("reloadBtn").addEventListener("click", () => {
    document.getElementById("clearSelected").click();
    ageInput.value = "";
    document.getElementById("gender").selectedIndex = 0;
    document.getElementById("duration").selectedIndex = 0;
    document.getElementById("severity").selectedIndex = 0;
    result.innerHTML = "";
    result.style.display = "none";
  });
}

/* ---------- Tìm kiếm, lọc nhóm, danh sách đã chọn ---------- */
function setupSymptomPicker() {
  const searchInput = document.getElementById("symptomSearch");
  const filters = () => document.querySelectorAll(".category-chip");
  const cards = [...document.querySelectorAll(".symptom-card")];
  const countLabel = document.getElementById("selectedCount");
  const selectedTags = document.getElementById("selectedTags");
  const noResults = document.getElementById("noSymptomsFound");
  let activeCategory = "Tất cả";

  function updateVisibility() {
    const query = norm(searchInput.value);
    let visible = 0;
    cards.forEach((card) => {
      const show =
        (activeCategory === "Tất cả" ||
          card.dataset.category === activeCategory) &&
        card.dataset.search.includes(query);
      card.hidden = !show;
      if (show) visible++;
    });
    noResults.hidden = visible !== 0;
  }

  function updateSelected() {
    const checked = cards
      .map((c) => c.querySelector("input"))
      .filter((i) => i.checked);
    countLabel.textContent = `Đã chọn ${checked.length} triệu chứng`;
    selectedTags.replaceChildren();
    checked.forEach((checkbox) => {
      const ten = tenTC(checkbox.value);
      const tag = document.createElement("button");
      tag.type = "button";
      tag.className = "selected-tag";
      tag.textContent = `${ten} ×`;
      tag.title = `Bỏ chọn ${ten}`;
      tag.addEventListener("click", () => {
        checkbox.checked = false;
        checkbox.dispatchEvent(new Event("change", { bubbles: true }));
      });
      selectedTags.appendChild(tag);
    });
  }

  searchInput.addEventListener("input", updateVisibility);
  filters().forEach((button) =>
    button.addEventListener("click", () => {
      activeCategory = button.dataset.category;
      filters().forEach((item) =>
        item.classList.toggle("active", item === button),
      );
      updateVisibility();
    }),
  );
  cards.forEach((card) =>
    card.querySelector("input").addEventListener("change", updateSelected),
  );
  document.getElementById("clearFilters").addEventListener("click", () => {
    searchInput.value = "";
    activeCategory = "Tất cả";
    filters().forEach((item) =>
      item.classList.toggle("active", item.dataset.category === activeCategory),
    );
    updateVisibility();
  });
  document.getElementById("clearSelected").addEventListener("click", () => {
    cards.forEach((card) => {
      const cb = card.querySelector("input");
      cb.checked = false;
      cb.disabled = false;
      card.classList.remove("disabled-symptom");
    });
    updateSelected();
  });
  updateVisibility();
  updateSelected();
}

document.addEventListener("DOMContentLoaded", () => {
  dungNhomLoc();
  dungDanhSachTrieuChung();
  xuLyXungDot();
  setupSymptomPicker();
  document
    .getElementById("analyzeButton")
    .addEventListener("click", analyzeSymptoms);
});
