"""Lõi phân tích triệu chứng tiếng Việt.

Phân vai rõ ràng:
  * Trích xuất triệu chứng (từ điển + đồng nghĩa + gần đúng chính tả + PhoBERT tùy chọn)
    chỉ trả về MÃ TRIỆU CHỨNG; không PhoBERT nào được quyết định bệnh.
  * Xếp hạng bệnh bằng Naive Bayes Bernoulli trên ma trận P (773 bệnh x 377 triệu chứng, dữ liệu gốc
    giữ nguyên), có làm mượt để một triệu chứng bất thường không loại bỏ cả bệnh.
  * Câu hỏi tiếp theo chọn theo độ giảm bất định (information gain) giữa các bệnh đang đứng đầu.
  * Đánh giá khẩn cấp chạy TRƯỚC mọi phép xếp hạng bệnh.
"""
import csv
import difflib
import os
import re
import unicodedata
from pathlib import Path

import numpy as np

from . import semantic_nlp

try:
    from .du_lieu import nap_csv
except ImportError:  # chạy trực tiếp ngoài package
    from du_lieu import nap_csv

BASE = Path(__file__).resolve().parent


# ----------------------------------------------------------------------------------------------
# Chuẩn hóa văn bản
# ----------------------------------------------------------------------------------------------
def _nfc_lower(s):
    return unicodedata.normalize("NFC", str(s or "")).lower()


def norm(s):
    s = unicodedata.normalize("NFD", str(s).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").replace("đ", "d")
    return re.sub(r"\s+", " ", s).strip()


def _bo_dau_giu_do_dai(s):
    """Bỏ dấu nhưng giữ nguyên độ dài chuỗi (đầu vào đã NFC) để đối chiếu vị trí với bản có dấu."""
    out = []
    for ch in s:
        d = unicodedata.normalize("NFD", ch)
        d = "".join(c for c in d if unicodedata.category(c) != "Mn").replace("đ", "d")
        out.append(d[:1] if d else ch)
    return "".join(out)


# ----------------------------------------------------------------------------------------------
# Nạp dữ liệu
# ----------------------------------------------------------------------------------------------
def nap_tu_dien():
    tc, benh = {}, {}
    with (BASE / "tu_dien.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            en = (r.get("en") or "").strip()
            vi = (r.get("vi") or "").strip()
            if en and vi:
                (tc if r.get("loai") == "trieu_chung" else benh)[en] = vi
    return tc, benh


def nap_dong_nghia():
    d = {}
    p = BASE / "dong_nghia.csv"
    if p.exists():
        with p.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                d.setdefault(r["en"].strip(), []).extend(
                    x.strip() for x in r["cach_noi"].split(";") if x.strip())
    return d


def _nap_csv_don(ten, khoa):
    p = BASE / ten
    if not p.exists():
        return {}
    with p.open(encoding="utf-8-sig", newline="") as f:
        return {r[khoa].strip(): r for r in csv.DictReader(f)}


def xay_mo_hinh():
    cache = BASE / "mo_hinh.npz"
    if cache.exists():
        z = np.load(cache, allow_pickle=False)
        return z["benh"].astype(str).tolist(), z["tcs"].astype(str).tolist(), z["P"]
    print("Dang xay mo hinh tu data_en.csv, lan dau co the mat vai phut...")
    df, nhan, tcs = nap_csv(BASE / "data_en.csv")
    grouped = df.groupby(nhan, sort=True)[tcs]
    tong, n = grouped.sum(), grouped.size()
    P_ = (tong.to_numpy(dtype=np.float64) + 0.5) / (n.to_numpy(dtype=np.float64)[:, None] + 1.0)
    benh = list(tong.index.astype(str))
    np.savez_compressed(cache, benh=np.array(benh, dtype=str), tcs=np.array(tcs, dtype=str), P=P_)
    return benh, tcs, P_


VI_TC, VI_BENH = nap_tu_dien()
DONG_NGHIA = nap_dong_nghia()
DO_TUOI = _nap_csv_don("phan_loai_do_tuoi.csv", "benh_en")
MO_TA = {k: v["mo_ta"].strip() for k, v in _nap_csv_don("mo_ta_benh.csv", "benh_en").items()}
BENH, TCS, P = xay_mo_hinh()
BENH_LOWER = [norm(x) for x in BENH]

# ----------------------------------------------------------------------------------------------
# Mô hình xếp hạng
# ----------------------------------------------------------------------------------------------
# Làm mượt: P_hieu_dung = (1-EPS)*P + EPS*nen. 'nen' là tần suất trung bình của triệu chứng trên mọi bệnh.
# Nhờ đó một triệu chứng hiếm gặp với bệnh X không đẩy điểm X về gần 0 (tránh 1 triệu chứng chi phối).
EPS = float(os.getenv("CHATBOT_EPS", "0.15"))
# Tiên nghiệm phổ biến (ước lượng nhóm, nhẹ). 0 = tắt, 1 = bình thường.
TRONG_SO_NEN = float(os.getenv("CHATBOT_PRIOR", "1.0"))
NHIET_DO = float(os.getenv("CHATBOT_TEMP", "2.0"))  # làm mềm phân bố để tránh tự tin quá mức
# Triệu chứng điển hình của bệnh mà người dùng CHƯA nhắc tới bị phạt nhẹ (chưa nhắc ≠ không có, nên hệ số nhỏ).
# Không có hệ số này, bệnh có hồ sơ triệu chứng rộng (tăng huyết áp, đái tháo đường) lấn át khi người dùng chỉ kể vài triệu chứng.
TRONG_SO_CHUA_NHAC = float(os.getenv("CHATBOT_UNREPORTED", "0.2"))


def _nap_tien_nghiem():
    d = _nap_csv_don("xac_suat_nen.csv", "benh_en")
    heso = {"thuong_gap": np.log(2.0), "it_gap": 0.0, "hiem": np.log(0.5)}
    v = np.zeros(len(BENH))
    for i, b in enumerate(BENH):
        r = d.get(b)
        if r:
            v[i] = heso.get(r["muc"].strip(), 0.0)
    return v


LOG_PRIOR = _nap_tien_nghiem()


def _dung_ma_tran(P_):
    nen = P_.mean(axis=0)
    pe = (1 - EPS) * P_ + EPS * nen
    return np.log(np.clip(pe, 1e-9, 1)), np.log(np.clip(1 - pe, 1e-9, 1))


LOGP, LOG1P = _dung_ma_tran(P)
TONG_LOG1P = LOG1P.sum(axis=1)
# Phiên bản gốc (không làm mượt) để so sánh trong benchmark.
LOGP_GOC = np.log(np.clip(P, 1e-9, 1))
LOG1P_GOC = np.log(np.clip(1 - P, 1e-9, 1))


def tinh(co, khong, tuoi=None, gioi=None, che_do="ben_vung", tien_nghiem=None):
    """Trả về [(điểm tương đối, chỉ số bệnh)] top 10. Tuổi/giới không đổi điểm (xem docs)."""
    if not co:
        return []
    if che_do == "goc":
        lp, l1p, prior = LOGP_GOC, LOG1P_GOC, 0.0
    else:
        lp, l1p = LOGP, LOG1P
        prior = LOG_PRIOR * TRONG_SO_NEN if tien_nghiem is None else tien_nghiem
    s = np.zeros(len(BENH), dtype=np.float64) + prior
    s += lp[:, sorted(co)].sum(axis=1)
    if khong:
        s += l1p[:, sorted(khong)].sum(axis=1)
    if che_do != "goc" and TRONG_SO_CHUA_NHAC > 0:
        chua = l1p.sum(axis=1) - l1p[:, sorted(co)].sum(axis=1)
        if khong:
            chua -= l1p[:, sorted(khong)].sum(axis=1)
        s += TRONG_SO_CHUA_NHAC * chua
    s = s / (NHIET_DO if che_do != "goc" else 1.0)
    s -= s.max()
    e = np.exp(s)
    e /= e.sum()
    order = np.argsort(-e)[:10]
    return [(float(e[j]), int(j)) for j in order]


# Bệnh/triệu chứng gắn với giới: dùng để không hỏi/không liệt kê thứ chắc chắn không áp dụng.
_TU_NU = ("vagin", "vulv", "menstru", "pregnan", "menopaus", "uterine", "nipple", "postpartum",
          "premenstrual", "intermenstrual", "orgasm")
_TU_NAM = ("scrotum", "testic", "penis", "penile", "prostate", "impotence", "ejaculation", "erect")
_BENH_NU = ("pregnan", "placenta", "ectopic", "abortion", "uterine", "endometri", "cervic", "vagin",
            "vulv", "ovarian", "menstru", "menopaus", "hydatidiform", "amniotic", "postpartum",
            "hyperemesis", "mittelschmerz", "pelvic inflammatory", "preeclampsia", "female",
            "polycystic ovarian", "premenstrual", "pelvic organ prolapse", "gestational",
            "mastitis", "turner", "threatened pregnancy", "galactorrhea")
_BENH_NAM = ("prostat", "testic", "scrot", "penis", "penile", "balanitis", "phimosis", "priapism",
             "peyronie", "epididym", "cryptorchid", "spermatocele", "varicocele", "hydrocele",
             "erectile", "male genitalia", "corpus cavernosum", "gynecomastia")


def _khop(ten, tu_khoa):
    t = ten.lower()
    return any(k in t for k in tu_khoa)


TC_NU = {i for i, t in enumerate(TCS) if _khop(t, _TU_NU)}
TC_NAM = {i for i, t in enumerate(TCS) if _khop(t, _TU_NAM)}
BENH_NU = {i for i, b in enumerate(BENH) if _khop(b, _BENH_NU)}
BENH_NAM = {i for i, b in enumerate(BENH) if _khop(b, _BENH_NAM)}


def khong_ap_dung(gioi, tuoi=None):
    """Tập (triệu chứng, bệnh) không áp dụng theo giới đã khai báo; giới 'không rõ' thì không loại gì."""
    if gioi == "nam":
        return TC_NU, BENH_NU
    if gioi == "nu":
        return TC_NAM, BENH_NAM
    return set(), set()


def xep_hang(co, khong, tuoi=None, gioi=None, che_do="ben_vung"):
    """Xếp hạng có lọc theo giới khi giới đã khai báo (chỉ loại bệnh gắn rõ với giới còn lại)."""
    _, loai = khong_ap_dung(gioi, tuoi)
    if not loai:
        return tinh(co, khong, tuoi, gioi, che_do)
    prior = (LOG_PRIOR * TRONG_SO_NEN).copy()
    prior[sorted(loai)] = -50.0
    return tinh(co, khong, tuoi, gioi, che_do, tien_nghiem=prior)


# ----------------------------------------------------------------------------------------------
# Bộ nhận diện triệu chứng
# ----------------------------------------------------------------------------------------------
_DAU_VI_NGU = ("sung", "dau", "te", "nhuc", "ngua", "com", "do", "cung", "yeu", "chay mau", "ngat")


def bien_the_dao_tu(phrase):
    """'sưng môi' → 'môi sưng', 'đau họng' → 'họng đau': người Việt hay đảo trật tự vị ngữ."""
    w = phrase.split()
    if 2 <= len(w) <= 4 and w[0] in _DAU_VI_NGU[:-1] and len(w[-1]) >= 2:
        return " ".join(w[1:] + [w[0]])
    return None


# Cụm quá chung chung: chưa biết là vị trí nào → hỏi làm rõ thay vì gán tất cả.
_NHOM_MO_HO = {
    "dau bung": ("abdominal", ["sharp abdominal pain", "lower abdominal pain", "upper abdominal pain"]),
    "dau nguc": ("chest", ["sharp chest pain", "chest tightness", "burning chest pain"]),
    "dau lung": ("back", ["back pain", "low back pain"]),
}
NHOM_MO_HO = {k: (nhan, [TCS.index(x) for x in ds if x in TCS]) for k, (nhan, ds) in _NHOM_MO_HO.items()}
_CAU_HOI_NHOM = {
    "abdominal": "Bạn đau bụng ở vị trí nào: phía trên rốn (dạ dày), phía dưới rốn, hay đau quặn dữ dội từng cơn?",
    "chest": "Bạn đau ngực kiểu nào: đau nhói, tức nặng như bị đè, hay nóng rát sau xương ức?",
    "back": "Bạn đau ở lưng trên hay vùng thắt lưng (lưng dưới)?",
}

_PHRASE_IDX = {}
for _i, _tc in enumerate(TCS):
    _dang = {norm(_tc), norm(VI_TC.get(_tc, ""))}
    _dang.update(norm(x) for x in DONG_NGHIA.get(_tc, []))
    for _p in _dang:
        if _p and len(_p) >= 2:
            _PHRASE_IDX.setdefault(_p, set()).add(_i)
for _p, _s in list(_PHRASE_IDX.items()):
    _r = bien_the_dao_tu(_p)
    if _r and _r not in _PHRASE_IDX:
        _PHRASE_IDX[_r] = set(_s)
# Cụm mơ hồ không nằm trong bảng thường
for _k in NHOM_MO_HO:
    _PHRASE_IDX.pop(_k, None)

# Danh sách phẳng (phrase, idx) giữ tương thích với semantic_nlp và test cũ.
CUM = sorted(((p, i) for p, s in _PHRASE_IDX.items() for i in sorted(s)), key=lambda x: len(x[0]), reverse=True)
_CUM_NHOM = sorted(_PHRASE_IDX.items(), key=lambda x: len(x[0]), reverse=True)
# Dạng có dấu để phân biệt các cụm trùng khi bỏ dấu (họ/ho, hông/họng, mù/mụ...).
_BG = P.mean(axis=0)
_XUNG_DOT = {}
for _i, _tc in enumerate(TCS):
    for _raw in [VI_TC.get(_tc, "")] + DONG_NGHIA.get(_tc, []):
        _n = norm(_raw)
        if _n:
            _XUNG_DOT.setdefault(_n, {}).setdefault(_nfc_lower(_raw).strip(), set()).add(_i)
_XUNG_DOT = {k: v for k, v in _XUNG_DOT.items() if len(v) >= 2 or len(k) <= 4}


def _chon_pho_bien(idxs):
    """Một cụm có nhiều mã (vd. 'khó thở' có 2 cột) chỉ lấy mã phổ biến nhất để tránh tính trùng bằng chứng."""
    return {max(idxs, key=lambda i: _BG[i])}


_CUE_PHU_DINH = {"khong", "ko", "chua", "het", "hok", "chang", "cha", "k"}
_TU_NOI = {"bi", "co", "thay", "cam", "giac", "gap", "he", "nua", "con", "hay", "hoac", "va", "ca",
           "cung", "lan", "bat", "ky", "gi", "nao", "nhung", "dang", "toi", "minh", "em"}
_RANH_GIOI = re.compile(r"[,;.!?:]|\b(?:nhung|tuy nhien|ma|song|thi|con)\b(?! (?:bi|co|thay))")
_TU_LIEN_KET = {"hay", "hoac", "va", "ca", "cung", "lan", "bi", "co", "thay", "cam", "giac", "nua", "con"}


def _quet_cum(t_norm, t_acc=None):
    """Tìm các cụm triệu chứng không chồng lấn, ưu tiên cụm dài. Trả [(start,end,idxs)]."""
    chiem = bytearray(len(t_norm))
    ket_qua = []
    co_dau = t_acc is not None and t_acc != t_norm
    for phrase, idxs in _CUM_NHOM:
        if phrase not in t_norm:
            continue
        for m in re.finditer(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", t_norm):
            a, b = m.start(), m.end()
            if any(chiem[a:b]):
                continue
            chon = None
            dang = _XUNG_DOT.get(phrase)
            if dang:
                if co_dau:
                    chon = dang.get(t_acc[a:b])
                    if chon is None:
                        continue  # "họ" (they) ≠ "ho" (cough); "đau hông" ≠ "đau họng"
                else:
                    chon = set().union(*dang.values())
            idxs_chon = _chon_pho_bien(chon or idxs)
            chiem[a:b] = b"\x01" * (b - a)
            ket_qua.append((a, b, idxs_chon))
    ket_qua.sort()
    return ket_qua, chiem


def _quet_nhom_mo_ho(t_norm, chiem):
    kq = []
    for phrase, (nhan, idxs) in NHOM_MO_HO.items():
        for m in re.finditer(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", t_norm):
            a, b = m.start(), m.end()
            if any(chiem[a:b]):
                continue
            kq.append((a, b, nhan, idxs))
    return kq


def _phu_dinh_theo_vi_tri(t_norm, spans):
    """Với mỗi span, trả True nếu bị phủ định theo ngữ cảnh. Phạm vi: cue + tối đa 2 từ đệm,
    hoặc nối bằng hay/hoặc/và với cụm bị phủ định liền trước. Dấu câu/‘nhưng’ ngắt phạm vi."""
    ketqua = []
    pos = 0
    neg = False
    for a, b in spans:
        gap = t_norm[pos:a]
        if _RANH_GIOI.search(gap):
            neg = False
            gap = _RANH_GIOI.split(gap)[-1]
        tu = gap.split()
        cue_cuoi = -1
        for k, w in enumerate(tu):
            if w in _CUE_PHU_DINH:
                cue_cuoi = k
        if cue_cuoi >= 0:
            sau = tu[cue_cuoi + 1:]
            neg = len([w for w in sau if w not in _TU_NOI]) <= 1
        elif neg:
            neg = all(w in _TU_LIEN_KET for w in tu)
        ketqua.append(neg)
        pos = b
    return ketqua


_TU_DUNG = {"va", "bi", "co", "la", "o", "khi", "hay", "rat", "voi", "nhung", "thi", "ma", "sau", "truoc", "nay", "do", "cua",
            "toi", "minh", "em", "anh", "chi", "bao", "nen", "de", "den", "tu", "cho", "mot", "cac", "nhieu", "it", "hom", "may"}
_PHRASE_THEO_TU = {}
for _p in _PHRASE_IDX:
    if len(_p) >= 6:
        _PHRASE_THEO_TU.setdefault(len(_p.split()), []).append(_p)


def _gan_dung(t_con_lai):
    """Sửa lỗi chính tả nhẹ cho phần còn lại (đau đàu → đau đầu). Chỉ khi rất giống, cùng số từ,
    và từng từ đều gần giống từ tương ứng."""
    tu = t_con_lai.split()
    if len(tu) < 2 or len(t_con_lai) > 320:
        return set()
    kq = set()
    thu = 0
    for n in (3, 2):
        ung_vien = _PHRASE_THEO_TU.get(n, [])
        for k in range(len(tu) - n + 1):
            cua_so = tu[k:k + n]
            w = " ".join(cua_so)
            if len(w) < 6 or thu > 40 or any(x in _TU_DUNG for x in cua_so):
                continue
            thu += 1
            gan = difflib.get_close_matches(w, ung_vien, n=1, cutoff=0.9)
            if gan:
                dung = gan[0].split()
                if all((x == y) if len(y) <= 3 else (difflib.SequenceMatcher(None, x, y).ratio() >= 0.8 and x[0] == y[0])
                       for x, y in zip(cua_so, dung)):
                    kq.update(_chon_pho_bien(_PHRASE_IDX[gan[0]]))
    return kq


def trich_chi_tiet(text):
    """Trả về dict: co, khong (set chỉ số), thu_tu (danh sách theo thứ tự xuất hiện), mo_ho (nhóm cần làm rõ)."""
    t_acc = " " + _bo_dau_giu_do_dai(_nfc_lower(text)) + " "
    goc = " " + _nfc_lower(text) + " "
    t = _bo_dau_giu_do_dai(goc)
    # Đồng bộ độ dài giữa bản có dấu và bản không dấu (đúng cho NFC)
    co_dau_goc = goc if len(goc) == len(t) else None
    spans, chiem = _quet_cum(t, co_dau_goc)
    mo_ho = _quet_nhom_mo_ho(t, chiem)
    for a, b, _n, _i in mo_ho:
        chiem[a:b] = b"\x01" * (b - a)
    tat_ca = sorted([(a, b) for a, b, _ in spans] + [(a, b) for a, b, _, _ in mo_ho])
    phu_dinh = dict(zip(tat_ca, _phu_dinh_theo_vi_tri(t, tat_ca)))
    co, khong, thu_tu = set(), set(), []
    for a, b, idxs in spans:
        if phu_dinh[(a, b)]:
            khong.update(idxs)
        else:
            for i in sorted(idxs):
                co.add(i)
                if i not in thu_tu:
                    thu_tu.append(i)
    nhom_can_hoi = []
    for a, b, nhan, idxs in mo_ho:
        if phu_dinh[(a, b)]:
            khong.update(idxs)
        else:
            nhom_can_hoi.append((nhan, idxs))
    # phần còn lại: chính tả gần đúng, rồi ngữ nghĩa PhoBERT (nếu có)
    con_lai = "".join(" " if chiem[i] else c for i, c in enumerate(t))
    con_lai = re.sub(r"[^a-z0-9 ]", " ", con_lai)
    con_lai = re.sub(r"\s+", " ", con_lai).strip()
    if con_lai:
        xap_xi = _gan_dung(con_lai)
        co.update(xap_xi - khong)
        for i in sorted(xap_xi - khong):
            if i not in thu_tu:
                thu_tu.append(i)
    sem_co, sem_khong = semantic_nlp.extract_semantic(text, CUM)
    # Cụm đau bụng/ngực/lưng chung chung phải được làm rõ trước;
    # không để PhoBERT tự gán một vị trí cụ thể khi người dùng chưa nêu.
    if nhom_can_hoi:
        cac_ma_mo_ho = {
            i
            for _, idxs in nhom_can_hoi
            for i in idxs
        }
        sem_co = set(sem_co) - cac_ma_mo_ho
        # Loại cả kết quả đã được nhận diện từ khớp gần đúng trước đó.
        # Nếu không, câu "Tôi bị đau bụng" vẫn có thể giữ mã "đau bụng trên".
        co.difference_update(cac_ma_mo_ho)
    for i in sorted(sem_co):
        if i not in thu_tu:
            thu_tu.append(i)
    co.update(sem_co)
    khong.update(sem_khong)
    co -= khong
    thu_tu = [i for i in thu_tu if i in co]
    return {"co": co, "khong": khong, "thu_tu": thu_tu, "mo_ho": nhom_can_hoi}


def trich(text):
    """API cũ: (co, khong). PhoBERT chỉ bổ sung ứng viên triệu chứng."""
    r = trich_chi_tiet(text)
    # Cụm mơ hồ (đau bụng...) chưa làm rõ: gán triệu chứng tổng quát nhất để không bỏ sót ý người dùng.
    co = set(r["co"])
    for nhan, idxs in r["mo_ho"]:
        if idxs and not (co & set(idxs)):
            co.add(idxs[0])
    return co, r["khong"]


# ----------------------------------------------------------------------------------------------
# Thông tin tiếp nhận: thời gian, mức độ, bệnh nền
# ----------------------------------------------------------------------------------------------
_BENH_NEN = [
    (r"(?:tieu duong|dai thao duong)", "Đái tháo đường"),
    (r"(?:cao huyet ap|tang huyet ap)", "Tăng huyết áp"),
    (r"\bhen\b|hen suyen|hen phe quan", "Hen phế quản"),
    (r"\bcopd\b|phoi tac nghen", "Bệnh phổi tắc nghẽn mạn tính"),
    (r"benh tim|suy tim|tim mach|nhoi mau co tim|dat stent|bat nhip", "Bệnh tim mạch"),
    (r"suy than|benh than|loc mau|chay than", "Bệnh thận"),
    (r"xo gan|viem gan|benh gan|gan nhiem mo", "Bệnh gan"),
    (r"ung thu|hoa tri|xa tri", "Ung thư/đang điều trị ung thư"),
    (r"\bhiv\b|suy giam mien dich|ghep tang|corticoid|thuoc uc che mien dich", "Suy giảm miễn dịch"),
    (r"mang thai|co bau|dang bau|thai nghen|co thai", "Đang mang thai"),
    (r"hut thuoc|nghien thuoc la|nghien thuoc", "Hút thuốc"),
    (r"tung bi dot quy|tien su dot quy|tai bien mach mau nao", "Tiền sử đột quỵ"),
    (r"chong dong|roi loan dong mau|may khong dong|benh mau khong dong", "Rối loạn đông máu/thuốc chống đông"),
    (r"di ung thuoc", "Dị ứng thuốc"),
    (r"loet da day|viem loet da day|loet ta trang", "Loét dạ dày – tá tràng"),
    (r"loang xuong", "Loãng xương"),
    (r"benh gout|bi gout|\bgout\b|\bgut\b", "Bệnh gút"),
]
_KHONG_BENH_NEN = re.compile(r"(?:khong|chua|ko)\s+(?:co\s+|bi\s+)?(?:benh\s+nen|benh\s+man\s+tinh|tien\s+su\s+benh)|khoe\s+manh|khong\s+benh\s+gi")
_DON_VI = {"gio": "giờ", "tieng": "giờ", "ngay": "ngày", "hom": "ngày", "tuan": "tuần", "thang": "tháng", "nam": "năm"}
_SO_CHU = {"mot": 1, "hai": 2, "ba": 3, "bon": 4, "nam": 5, "sau": 6, "bay": 7, "tam": 8, "chin": 9, "muoi": 10}


def trich_thong_tin(text):
    """Rút thời gian, kiểu khởi phát, mức độ và bệnh nền từ câu tự nhiên (quy tắc, có thể thiếu)."""
    t = norm(text)
    kq = {}
    m = re.search(r"(\d+|mot|hai|ba|bon|sau|bay|tam|chin|muoi|vai|may)\s*(?:\w+\s+)?(gio|tieng|ngay|tuan|thang|nam)\b", t)
    if m:
        so, dv = m.group(1), m.group(2)
        if dv == "nam" and m.group(1) == "nam":
            m = None
    if m:
        so = {"vai": "vài", "may": "vài"}.get(so, so if so.isdigit() else _SO_CHU.get(so, so))
        kq["thoi_gian"] = f"{so} {_DON_VI[dv]}"
        try:
            n = int(so) if str(so).isdigit() else 3
            kq["thoi_gian_ngay"] = n * {"giờ": 1 / 24, "ngày": 1, "tuần": 7, "tháng": 30, "năm": 365}[_DON_VI[dv]]
        except ValueError:
            pass
    elif re.search(r"\bhom nay\b|tu sang|tu trua|moi bi|vua moi|moi xuat hien|nua ngay", t):
        kq["thoi_gian"], kq["thoi_gian_ngay"] = "trong ngày hôm nay", 0.5
    elif re.search(r"\bhom qua\b|tu toi qua", t):
        kq["thoi_gian"], kq["thoi_gian_ngay"] = "từ hôm qua", 1
    elif re.search(r"may hom|vai hom|vai ngay|may ngay", t):
        kq["thoi_gian"], kq["thoi_gian_ngay"] = "vài ngày", 3
    elif re.search(r"lau roi|keo dai|man tinh|tu lau|nhieu thang|nhieu nam", t):
        kq["thoi_gian"], kq["thoi_gian_ngay"] = "đã lâu", 60
    if re.search(r"dot ngot|bong nhien|thinh linh|dang di bong|dang ngoi bong", t):
        kq["khoi_phat"] = "đột ngột"
    elif re.search(r"tu tu|dan dan|am i keo dai", t):
        kq["khoi_phat"] = "từ từ"
    x10 = re.search(r"\b(\d{1,2})\s*/\s*10\b", t)
    if x10:
        v = int(x10.group(1))
        kq["muc_do"] = "nang" if v >= 7 else ("vua" if v >= 4 else "nhe")
    elif re.search(r"du doi|khong chiu noi|chiu khong noi|cuc ky|nang|nghiem trong|khong the (?:di|dung|noi|an|ngu)|ngat di", t) and not re.search(r"khong nang|khong qua nang|khong bi nang", t):
        kq["muc_do"] = "nang"
    elif re.search(r"trung binh|vua phai|kha nhieu|kha dau|tam duoc", t):
        kq["muc_do"] = "vua"
    elif re.search(r"\bnhe\b|hoi hoi|chut it|am i|khong dang ke|thoang qua|khong nhieu", t):
        kq["muc_do"] = "nhe"
    ben = []
    for pat, ten in _BENH_NEN:
        for mm in re.finditer(pat, t):
            truoc = t[max(0, mm.start() - 14):mm.start()]
            if not re.search(r"(?:khong|chua|ko)\s+(?:co\s+|bi\s+)?$", truoc):
                ben.append(ten)
                break
    if ben:
        kq["benh_nen"] = ben
    if _KHONG_BENH_NEN.search(t):
        kq["khong_benh_nen"] = True
    return kq


def hop_nhat_thong_tin(cu, moi):
    """Gộp thông tin mới vào cũ (không xóa thông tin đã có; bệnh nền cộng dồn)."""
    kq = dict(cu or {})
    for k, v in (moi or {}).items():
        if k == "benh_nen":
            kq[k] = sorted(set(kq.get(k, [])) | set(v))
            kq.pop("khong_benh_nen", None)
        elif k == "khong_benh_nen":
            if not kq.get("benh_nen"):
                kq[k] = True
        else:
            kq[k] = v
    return kq


# ----------------------------------------------------------------------------------------------
# Câu hỏi tiếp theo: độ giảm bất định giữa các bệnh đang đứng đầu
# ----------------------------------------------------------------------------------------------
def _entropy(w):
    w = w[w > 0]
    return float(-(w * np.log(w)).sum())


def do_loi_thong_tin(kq, so_benh=8):
    """Trả về mảng IG (nats) cho mọi triệu chứng, đo trên phân bố của các bệnh đứng đầu."""
    top = kq[:so_benh]
    w = np.array([p for p, _ in top], dtype=float)
    if w.sum() <= 0:
        return np.zeros(P.shape[1])
    w = w / w.sum()
    sub = P[[j for _, j in top]]                    # k x s
    mix = w @ sub                                   # xác suất triệu chứng "có" trong hỗn hợp
    h0 = _entropy(w)
    ig = np.zeros(P.shape[1])
    for s in range(P.shape[1]):
        py = mix[s]
        if py <= 1e-6 or py >= 1 - 1e-6:
            continue
        wy = w * sub[:, s]
        wy /= wy.sum()
        wn = w * (1 - sub[:, s])
        wn /= wn.sum()
        ig[s] = h0 - (py * _entropy(wy) + (1 - py) * _entropy(wn))
    return ig


# Nhãn triệu chứng chung chung: người dùng không trả lời được có/không nên không dùng làm câu hỏi.
_MO_HO_TIEN_TO = ("symptoms of", "abnormal appearing", "irregular appearing", "problems with", "emotional symptoms",
                  "unusual", "changes in", "problem", "abnormal movement", "abnormal size", "abnormal involuntary",
                  "excessive growth", "irregular belly", "skin growth", "lack of growth", "posture", "smoking problems",
                  "fluid retention", "depressive or psychotic", "feeling ill", "weakness")
TC_MO_HO = {i for i, t in enumerate(TCS) if any(t.lower().startswith(x) or x in t.lower() for x in _MO_HO_TIEN_TO)}


def cau_hoi_tiep(kq, da_hoi, trieu_chung_chinh=None, gioi=None, tuoi=None):
    """Chọn triệu chứng giúp phân biệt tốt nhất các bệnh đang xếp đầu và liên quan triệu chứng chính."""
    if len(kq) < 2:
        return None
    ig = do_loi_thong_tin(kq)
    if da_hoi:
        ig[list(da_hoi)] = 0
    tc_loai, _ = khong_ap_dung(gioi, tuoi)
    if tc_loai:
        ig[list(tc_loai)] = 0
    ig[[i for i in TC_MO_HO if i < len(ig)]] = 0
    if tuoi is not None and tuoi < 14:
        for i, t in enumerate(TCS):
            if _khop(t, ("intercourse", "sex drive", "orgasm", "ejaculation", "impotence", "menopause", "infertility")):
                ig[i] = 0
    # Ưu tiên nhẹ các triệu chứng thường đi kèm triệu chứng chính (liên quan lâm sàng, dễ trả lời)
    if trieu_chung_chinh is not None and 0 <= trieu_chung_chinh < P.shape[1]:
        cot = P[:, trieu_chung_chinh]
        lien_quan = (cot @ P) / max(float(cot.sum()), 1e-9)
        lien_quan = lien_quan / max(float(lien_quan.max()), 1e-9)
        ig = ig * (1.0 + 0.5 * lien_quan)
    i = int(ig.argmax())
    return i if ig[i] > 0.005 else None


def giai_thich_cau_hoi(kq, symptom_index):
    """Giải thích vì sao câu hỏi được chọn, nêu bệnh nào gặp nhiều/ít hơn với triệu chứng đó."""
    top = kq[:6]
    if len(top) < 2:
        return "Câu hỏi tiếp theo giúp xác nhận thêm triệu chứng."
    values = [(idx, float(P[idx, symptom_index])) for _, idx in top]
    high = sorted(values, key=lambda item: item[1], reverse=True)[:2]
    low = sorted(values, key=lambda item: item[1])[:2]
    ten = lambda j: VI_BENH.get(BENH[j], BENH[j])
    return ("Câu hỏi này được chọn vì triệu chứng đó giúp phân biệt các khả năng đang đứng đầu: "
            f"gặp nhiều hơn ở {', '.join(ten(i) for i, _ in high)}; "
            f"ít gặp hơn ở {', '.join(ten(i) for i, _ in low)}. "
            "Câu trả lời của bạn giúp thu hẹp khả năng, không tự xác nhận bệnh.")


def tra_loi_co_khong(text):
    t = norm(text)
    speaker = r"(?:(?:da|vang|minh|toi|em|anh|chi)\s+)?"
    positive = speaker + r"(?:co|dung|roi|yes|y|ok|uh|co bi|co chu|dung roi|co a)(?:\s+(?:nhe|a|roi|day|ne))?"
    negative = speaker + r"(?:khong|ko|chua|no|n|hok|khong co|khong bi|khong thay|chua thay)(?:\s+(?:co|nhe|a|dau|he|ne))?"
    if re.fullmatch(positive, t):
        return True
    if re.fullmatch(negative, t):
        return False
    return None


def tra_loi_khong_chac(text):
    t = norm(text)
    return bool(re.fullmatch(
        r"(?:da\s+|minh\s+|toi\s+)?(?:khong chac|khong ro|chua chac|khong biet|hmm+|cung khong biet|bo qua|khong nho|khong chac lam)(?:\s+(?:a|nhe|ne))?", t))


def hoi_lam_ro_nhom(nhom):
    return _CAU_HOI_NHOM.get(nhom, "Bạn có thể nói rõ hơn vị trí và tính chất của triệu chứng không?")


# ----------------------------------------------------------------------------------------------
# Đánh giá mức độ khẩn cấp (chạy trước khi đưa danh sách bệnh)
# ----------------------------------------------------------------------------------------------
# Mỗi luật: (mức, nhóm, lý do, [nhóm cụm bắt buộc]) ; mỗi nhóm cụm là tuple các cách nói tương đương.
_L = lambda *x: tuple(x)
LUAT_KHAN_CAP = [
    ("khan_cap", "ho_hap", "Khó thở nặng", [_L("kho tho nang", "rat kho tho", "kho tho du doi", "khong the tho", "khong tho duoc",
        "khong lay duoc hoi", "ngat tho", "tho khong ra hoi", "kho tho khi nghi", "tho rat nhanh", "khong the noi het cau",
        "khong noi duoc thanh cau", "kho tho tang nhanh", "tho hap hoi", "ngop tho")]),
    ("khan_cap", "ho_hap", "Tím tái", [_L("tim tai", "moi tim", "tim moi", "tim dau ngon tay")]),
    ("khan_cap", "tim_mach", "Đau ngực kiểu nhồi máu/đè ép", [_L("dau nguc du doi", "nguc dau nhu bi de", "nguc dau du doi", "nguc nhu bi de nang", "dau nguc nhu bi de ep", "dau nguc nhu bi bop", "nguc nhu bi de",
        "dau nguc lan ra tay", "dau nguc lan len ham", "dau nguc lan ra vai", "dau nguc keo dai", "dau nguc lan xuong tay",
        "dau nguc nhu da dap", "nguc bi ep chat", "tuc nguc du doi", "dau nguc va toat mo hoi", "dau nguc kem kho tho")]),
    ("khan_cap", "tim_mach", "Đau ngực kèm vã mồ hôi/khó thở", [_L("dau nguc", "tuc nguc", "nang nguc", "nguc dau", "nguc tuc", "nguc nang", "nguc bi de", "nguc nhu bi de"), _L("va mo hoi", "toat mo hoi", "mo hoi lanh", "kho tho", "buon non", "lan ra tay", "lan len ham")]),
    ("khan_cap", "tim_mach", "Tim đập rất nhanh kèm choáng/ngất", [_L("tim dap rat nhanh", "tim dap nhanh bat thuong", "tim dap loan", "hoi hop du doi"), _L("ngat", "xiu", "choang", "kho tho", "dau nguc", "tuc nguc")]),
    ("khan_cap", "than_kinh", "Dấu hiệu đột quỵ", [_L("meo mieng", "lech mieng", "meo mat", "te liet mat dot ngot", "mieng bi lech", "xe mat", "mat bi xe", "mat bi lech")]),
    ("khan_cap", "than_kinh", "Dấu hiệu đột quỵ", [_L("liet nua nguoi", "yeu liet dot ngot mot ben", "te yeu nua nguoi", "yeu nua nguoi dot ngot", "liet mot ben", "yeu mot ben dot ngot",
        "te mot ben dot ngot", "te mot ben mat", "mat thi luc dot ngot", "mu dot ngot", "noi kho dot ngot", "noi ngong dot ngot", "noi khong ro dot ngot",
        "khong noi duoc", "khong noi chuyen duoc", "tay chan yeu dot ngot", "te nua nguoi", "yeu tay chan mot ben", "yeu nua nguoi")]),
    ("khan_cap", "than_kinh", "Đau đầu dữ dội đột ngột", [_L("dau dau du doi dot ngot", "dau dau nhu bua bo", "dau dau chua tung co", "dau dau tu dua", "dau dau dau doi trong doi",
        "dau dau nhu set danh", "dau dau thunderclap", "dau dau kem co cung", "dau dau kem non voi", "dau dau kem lu lan", "dau dau kem co giat", "dau dau nhat tu truoc den gio")]),
    ("khan_cap", "than_kinh", "Co giật/mất ý thức", [_L("co giat", "len con giat", "bat tinh", "hon me", "mat y thuc", "ngat xiu", "ngat di", "khong tinh", "khong goi duoc", "lim di", "lu lan dot ngot", "ngu li bi khong goi day", "sui bot mep", "ngat")]),
    ("khan_cap", "than_kinh", "Cứng cổ + sốt + đau đầu (nghi viêm màng não)", [_L("cung co", "cung gay", "co cung", "gay cung"), _L("sot"), _L("dau dau", "non", "so anh sang", "ngai anh sang")]),
    ("khan_cap", "chay_mau", "Chảy máu nhiều", [_L("non ra mau", "non mau", "oi ra mau", "ho ra mau nhieu", "non ra mau nhieu", "chay mau khong cam", "mat nhieu mau", "chay mau o at", "phan den nhu bua", "di ngoai ra mau nhieu", "di cau ra mau nhieu",
        "chay mau cam khong ngung", "mau cam khong cam", "ra mau am dao o at", "bang huyet")]),
    ("khan_cap", "di_ung", "Dị ứng nặng/phản vệ", [_L("phan ve", "soc phan ve", "sung moi luoi", "sung hong", "sung luoi", "sung moi")  , _L("kho tho", "kho nuot", "kho noi", "nghen hong", "tuc co hong", "hong nghen")]),
    ("khan_cap", "di_ung", "Dị ứng nặng/phản vệ", [_L("phan ve", "soc phan ve")]),
    ("khan_cap", "di_ung", "Nổi mề đay toàn thân + khó thở", [_L("noi me day", "noi ban toan than", "noi man toan than", "phat ban toan than"), _L("kho tho", "tuc ngực", "nghen hong", "choang", "ngat")]),
    ("khan_cap", "tam_ly", "Có ý nghĩ/hành vi tự hại", [_L("tu sat", "muon tu tu", "y dinh tu sat", "co y dinh tu sat", "tu lam hai ban than", "tu lam dau ban than", "muon chet", "khong muon song nua", "khong muon song", "ket thuc cuoc song", "cat tay", "uong thuoc de chet", "chan doi qua muon chet", "nghi den chuyen chet", "y dinh tu tu", "nhay lau", "treo co", "muon bien mat vinh vien", "nghi den tu tu", "co y dinh tu tu", "chet di cho roi")]),
    ("khan_cap", "ngo_doc", "Nghi ngộ độc/uống nhầm/quá liều", [_L("uong nham thuoc", "uong qua lieu", "ngo doc", "nuot nham", "uong nham hoa chat", "uong thuoc ngu qua nhieu", "uong qua nhieu thuoc", "nuot nham thuoc", "uong nham", "nuot phai", "an nham", "bi ngo doc")]),
    ("khan_cap", "ngo_doc", "Ngộ độc khí CO/khói", [_L("ngo doc khi", "ngo doc khi co", "ngo doc khoi", "hit phai khoi", "ngat do khoi", "ngat do khi than", "bi ngat khi dot than")]),
    ("khan_cap", "san_khoa", "Ra máu âm đạo nhiều khi mang thai / đau bụng dữ dội", [_L("mang thai", "co thai", "co bau", "dang bau", "thai nghen", "thai ky"), _L("chay mau am dao nhieu", "ra nhieu mau am dao", "dau bung du doi", "dau bung ngat", "chay mau nhieu", "ra mau nhieu", "bang huyet", "vo oi", "ra nuoc am dao", "hoa mat chong mat nang", "thai khong cu dong", "thai ngung dap", "khong thay thai may", "thai khong dap", "co giat", "dau dau du doi", "nhin mo", "phu nhieu", "dau bung va chay mau")]),
    ("khan_cap", "tre_em", "Trẻ nhỏ sốt kèm li bì/co giật/khó thở", [_L("be", "tre", "con toi", "con em", "chau", "con minh", "em be"), _L("li bi", "bo bu", "khong chiu bu", "tim tai", "co giat", "kho tho rut lom nguc", "kho tho nang", "khong tinh", "khoc ngat", "mem nhu bun", "lo mo", "thoi thop", "thoi thop")]),
    ("khan_cap", "tre_em", "Sốt ở trẻ rất nhỏ (<3 tháng)", [_L("be 1 thang", "be 2 thang", "tre so sinh", "be so sinh", "be duoi 3 thang", "tre duoi 3 thang", "con moi sinh", "be moi sinh", "be vai tuan tuoi", "be hai thang"), _L("sot", "nong nguoi", "noi sot", "sot cao", "sot nhe")]),
    ("khan_cap", "bung", "Đau bụng dữ dội kèm bụng cứng/nôn", [_L("dau bung du doi", "dau bung quan thang", "dau bung nhu dao dam", "dau bung nhu dao cat", "dau bung khong chiu noi", "dau bung nhu ngat"), _L("bung cung", "bung cung nhu go", "bung cung nhu van", "non ra mat", "non ra mau", "khong dai tien duoc", "khong trung tien", "bung chuong cung", "chuong bung cung", "khong dai tien va khong trung tien", "non ra dich xanh", "non dich xanh", "non phan", "bung co cung", "sot cao", "tim tai", "toat mo hoi lanh", "va mo hoi", "ngat")]),
    ("khan_cap", "bung", "Bụng cứng như gỗ", [_L("bung cung nhu go", "bung cung nhu van", "bung cung nhu mieng go")]),
    ("khan_cap", "chan_thuong", "Chấn thương nặng", [_L("tai nan giao thong", "tai nan xe", "te xe", "ngã tu cao", "nga tu cao", "nga tu tren cao", "nga tu thang", "tai nan lao dong", "tai nan nang", "chan thuong dau nang", "bi dam", "bi chem", "bi ban", "chay mau nhieu o dau", "bi dap vao dau", "dap dau", "bi vat dap", "bi xe dam", "nga ngua nga xe", "chan thuong so nao", "nga dap dau", "dap dau xuong dat", "dap dau xuong nen"), _L("non", "buon ngu", "li bi", "lu lan", "ngat", "chay mau tai", "chay mau mui", "chay dich trong tai", "chay dich trong mui", "mat y thuc", "chay mau nhieu", "dau dau du doi", "khong cu dong duoc", "te chan tay", "liet", "yeu liet", "chan tay khong cu dong", "chan khong cu dong", "tay khong cu dong", "te liet", "kho tho", "dau nguc", "dau bung du doi", "nhin mo", "chay mau tai", "mat tri nho", "khong nho gi")]),
    ("khan_cap", "chan_thuong", "Bỏng nặng", [_L("bong nang", "bong dien", "bong hoa chat", "bong lua nhieu", "bong rong", "bong do nuoc soi toan than", "bong nuoc soi nhieu", "bong lan rong", "bong ca nguoi", "bong do", "bong sau", "bong do xang", "bong do lua", "bong nhieu", "bong rat nang", "bong do dien", "bong do khi", "bong do ro ri khi", "bong mat", "bong duong tho", "bong duong ho hap", "bong do hoa chat", "bong mat va mui", "bong dau mat"), _L("rong", "toan than", "nhieu", "mat", "bong lan rong", "mat va mui", "lan rong", "bong tay chan", "bong sau", "bong ca nguoi", "nhieu cho", "nang", "kho tho", "trang bech", "khong dau")]),
    ("khan_cap", "noi_tiet", "Đái tháo đường: thở nhanh sâu, lú lẫn, nôn", [_L("tieu duong", "dai thao duong", "duong huyet cao", "duong huyet rat cao", "duong huyet tren 20", "duong huyet 25", "duong huyet 30"), _L("tho nhanh", "tho sau", "tho cap", "hoi tho co mui tao", "hoi tho mui tao", "lu lan", "li bi", "non lien tuc", "buon ngu", "mat nuoc nang", "kho tho", "mat y thuc", "ngat", "non nhieu", "khat nuoc di tieu nhieu va non")]),
    ("khan_cap", "noi_tiet", "Hạ đường huyết nặng", [_L("ha duong huyet", "duong huyet thap", "duong huyet duoi 3", "duong huyet duoi 54", "duong huyet duoi 50", "duong huyet duoi 40"), _L("lu lan", "li bi", "co giat", "ngat", "bat tinh", "mat y thuc", "ngu li bi", "tay run", "toat mo hoi", "khong tinh", "noi nhang", "khong noi duoc")]),
]
LUAT_SOM = [
    ("can_danh_gia_som", "ho_hap", "Khó thở", [_L("kho tho", "hut hoi", "tho dac", "tho gap", "tho khi khi", "khi khe", "tho khe khe", "khe khe", "tho rit", "ngop", "tho hon hen", "tho khong ra hoi", "tho kho khan")]),
    ("can_danh_gia_som", "tim_mach", "Đau ngực", [_L("dau nguc", "tuc nguc", "nang nguc", "nhoi nguc", "dau nhoi nguc", "that nguc", "nguc dau", "nguc nhoi", "nguc bi bo chat", "nguc nang")]),
    ("can_danh_gia_som", "tim_mach", "Nhịp tim bất thường", [_L("tim dap rat nhanh", "tim dap nhanh bat thuong", "tim dap khong deu", "loan nhip", "tim lo nhip", "tim dap loan", "hoi hop keo dai", "hoi hop nhieu", "tim dap nhanh", "tim dap manh", "bo nhip", "tim dap hon loan")]),
    ("can_danh_gia_som", "chay_mau", "Chảy máu bất thường", [_L("ho ra mau", "non ra mau", "oi ra mau", "chay mau bat thuong", "tieu ra mau", "tieu mau", "di tieu ra mau", "nuoc tieu co mau", "di ngoai ra mau", "phan den", "phan co mau", "phan co mau tuoi", "ra mau truc trang", "chay mau truc trang", "chay mau hau mon", "chay mau am dao bat thuong", "ra mau sau man kinh", "ra mau giua ky kinh", "kinh nguyet ra nhieu bat thuong", "mau trong phan", "mau trong nuoc tieu", "chay mau cam keo dai", "chay mau mui keo dai", "chay mau mui nhieu", "bam tim", "xuat huyet duoi da", "bam tim bat thuong", "chay mau chan rang nhieu")]),
    ("can_danh_gia_som", "di_ung", "Sưng môi/lưỡi/họng", [_L("sung moi", "sung luoi", "sung hong")]),
    ("can_danh_gia_som", "than_kinh", "Yếu/tê một bên hoặc nói khó", [_L("te yeu mot ben", "yeu mot ben", "te mot ben", "yeu tay chan", "noi ngong", "noi kho", "noi lap bap", "yeu nua nguoi", "te nua nguoi", "te tay chan", "te mat", "te moi", "te mot ben mat", "te mot ben tay", "te mot ben chan", "te mot ben nguoi", "te mat mot ben", "te mieng", "te long", "te long mieng", "te long mat")]),
    ("can_danh_gia_som", "than_kinh", "Đau đầu bất thường", [_L("dau dau du doi", "dau dau tang dan", "dau dau keo dai khong het", "dau dau nang", "dau dau chua tung co", "dau dau nhieu", "dau dau khong thuyen giam", "dau dau khong het", "dau dau va non", "dau dau va sot", "dau dau kem non", "dau dau khong giam", "dau dau khong khoi", "dau dau tang nhanh", "dau dau luc ngu day", "dau dau khi ho", "dau dau nhat", "dau dau sau chan thuong", "dau dau dot ngot", "dau dau cuc ky")]),
    ("can_danh_gia_som", "mat", "Mắt: mất thị lực/đau mắt nặng", [_L("mat thi luc", "nhin mo dot ngot", "mu mot mat", "mu dot ngot", "mat dau du doi", "mat dau nhieu va do", "nhin thay chop sang", "thay ruoi bay nhieu dot ngot", "man den truoc mat", "thay man den truoc mat", "mat nhu bi che man", "nhin thay man che", "nhin thay bong den", "mo dot ngot", "mat dau va do dot ngot", "chan thuong mat", "hoa chat vao mat", "mat bi hoa chat", "mat bi vat nhon", "mat dau va mo", "mat bi do va mo", "mat bi sung va do", "mat bi sung va dau", "mat dau va sung", "dau mat kem non", "dau mat du doi")]),
    ("can_danh_gia_som", "chung", "Sốt cao hoặc sốt kéo dài", [_L("sot cao", "sot 40", "sot tren 39", "sot 39", "sot cao lien tuc", "sot cao khong ha", "sot keo dai", "sot khong ha", "sot hon 3 ngay", "sot tren 3 ngay", "sot 3 ngay", "sot 4 ngay", "sot 5 ngay", "sot 7 ngay", "sot mot tuan", "sot 1 tuan", "sot ca tuan", "sot nhieu ngay", "sot lien tuc", "sot cao tren 39", "sot 41", "sot cao 40")]),
    ("can_danh_gia_som", "tieu_hoa", "Mất nước/nôn không giữ được nước", [_L("non lien tuc", "non khong ngung", "khong giu duoc nuoc", "khong uong duoc nuoc", "khong an uong duoc", "non het moi thu", "non het", "non nhieu lan", "non rat nhieu", "tieu chay nhieu lan", "tieu chay du doi", "tieu chay keo dai", "tieu chay nhieu ngay", "non va tieu chay nhieu", "mat nuoc", "khat nuoc di tieu it", "khong di tieu", "di tieu rat it", "mieng kho lo mat", "mat tru lom", "khoc khong co nuoc mat", "khong tieu 8 gio", "khong tieu 12 gio", "khong di tieu 8 gio", "tieu rat it nuoc", "it nuoc tieu", "nuoc tieu sam mau nhieu", "mieng kho", "khat nuoc nhieu")]),
    ("can_danh_gia_som", "san_khoa", "Mang thai kèm ra máu/đau bụng", [_L("mang thai", "co thai", "co bau", "dang bau", "thai nghen", "thai ky"), _L("ra mau", "chay mau", "dau bung", "dau bung duoi", "ra huyet", "ra nuoc am dao", "sot", "phu", "nhuc dau", "nhin mo", "non nhieu", "non nhieu khong an duoc", "thai may giam", "it cu dong thai", "co that bung", "gò bung nhieu", "go bung nhieu", "gò tu cung", "dau dau", "choang", "xay xam", "tieu buot", "tieu rat", "tieu ra mau", "khi hu co mui", "khi hu hoi", "khi hu xanh", "khi hu vang", "ngua am dao", "ngua vung kin", "sung chan", "phu chan", "phu mat")]),
    ("can_danh_gia_som", "tam_ly", "Suy nghĩ/hành vi nguy hiểm tinh thần", [_L("tram cam nang", "tuyet vong", "khong con hy vong", "khong thay loi thoat", "khong co ai giup", "tu day", "tu ghet ban than", "tu ghet minh", "muon bien mat", "muon tu bo", "tu bo tat ca", "khong con y nghia", "khong can thiet nua", "vo nghia", "cuoc song vo nghia", "sap suy sup", "kiet que", "kiet suc tinh than", "mat kiem soat", "khong kiem soat duoc ban than", "hoang loan", "con hoang loan", "hoang so", "ao giac", "nghe tieng noi", "nghe thay tieng noi", "hoang tuong", "nghe giong noi", "bi theo doi", "bi hai", "co ai do muon hai", "ai do muon hai", "co nguoi muon hai", "cam thay nguy hiem", "khong kiem soat duoc hanh vi", "khong kiem soat duoc con gian", "muon danh nguoi", "muon hai nguoi", "muon giet", "muon giet nguoi", "y nghi hai nguoi", "co y nghi hai nguoi", "dang bi hai", "bi nguoi khac hai")]),
]
LUAT_SOM = [r for r in LUAT_SOM if True]
# Tiền xử lý: nhiều biến thể ở trên chỉ phục vụ độ phủ; có thể trùng lặp.

_NEG_CHUNG = r"(?:khong|ko|chua|het|chang|hok)(?:\s+(?:he|bi|co|gap|thay|con|bao gio))*(?:\s+(?:cam giac|cam thay))?\s+"
_MOD_PHU = r"(?:\s+(?:nang|du doi|rat nhieu|lam|qua|nhieu|dot ngot|keo dai))*"


def _xoa_cum_bi_phu_dinh(t, cac_cum):
    """Bỏ các cụm (kèm từ bổ nghĩa) bị phủ định trực tiếp, vd. 'không khó thở nặng' → ''. Giữ an toàn: chỉ
    phủ định cụm đứng sát sau từ phủ định (và các cụm nối bằng 'hay/hoặc')."""
    cum_sx = sorted(set(cac_cum), key=len, reverse=True)
    if not cum_sx:
        return t
    cum_re = "(?:" + "|".join(re.escape(c) for c in cum_sx) + ")"
    mau = re.compile(r"\b" + _NEG_CHUNG + cum_re + _MOD_PHU + r"(?:\s+(?:hay|hoac|,)\s+" + cum_re + _MOD_PHU + r")*")
    return mau.sub(" ", t)


def _chuan_hoa_van_ban(text):
    t = " " + norm(text) + " "
    t = re.sub(r"[,;.!?]", " , ", t)
    return re.sub(r"\s+", " ", t)


def _co_cum(t, cum):
    return re.search(r"(?<![a-z0-9])" + re.escape(cum) + r"(?![a-z0-9])", t) is not None


def _dat_luat(t, luat):
    muc, nhom, ly_do, cac_nhom = luat
    return all(any(_co_cum(t, c) for c in nhomc) for nhomc in cac_nhom)


def _them_bien_the(luat_ds):
    kq = []
    for muc, nhom, ly_do, cac_nhom in luat_ds:
        moi = []
        for ng in cac_nhom:
            ds = list(ng)
            for c in ng:
                r = bien_the_dao_tu(c)
                if r and r not in ds:
                    ds.append(r)
            moi.append(tuple(ds))
        kq.append((muc, nhom, ly_do, moi))
    return kq


LUAT_KHAN_CAP = _them_bien_the(LUAT_KHAN_CAP)
LUAT_SOM = _them_bien_the(LUAT_SOM)
_TAT_CA_CUM = {c for L in (LUAT_KHAN_CAP + LUAT_SOM) for ng in L[3] for c in ng}


def phan_loai_canh_bao_chi_tiet(text):
    """Trả về dict {muc, nhom, ly_do} hoặc None. Ưu tiên dấu hiệu cấp cứu; phủ định được loại trước."""
    t = _chuan_hoa_van_ban(text)
    t = _xoa_cum_bi_phu_dinh(t, _TAT_CA_CUM)
    # 'ngat' đứng riêng là ngất, nhưng 'ngat mui' là nghẹt mũi.
    t_ngat = re.sub(r"(?<![a-z0-9])ngat mui(?![a-z0-9])", " ", t)
    t_cap_cuu = t_ngat
    for luat in LUAT_KHAN_CAP:
        if luat[1] == "than_kinh" and luat[2] == "Co giật/mất ý thức":
            # Ngất đứng riêng: chỉ tính khi không phải 'ngạt mũi'
            if _dat_luat(t_cap_cuu, luat):
                return {"muc": luat[0], "nhom": luat[1], "ly_do": luat[2]}
            continue
        if _dat_luat(t, luat):
            return {"muc": luat[0], "nhom": luat[1], "ly_do": luat[2]}
    for luat in LUAT_SOM:
        if _dat_luat(t, luat):
            return {"muc": luat[0], "nhom": luat[1], "ly_do": luat[2]}
    return None


def phan_loai_canh_bao(text):
    r = phan_loai_canh_bao_chi_tiet(text)
    return r["muc"] if r else None


def canh_bao(co, text):
    return phan_loai_canh_bao(text) == "khan_cap"


def ten_tc(i):
    return VI_TC.get(TCS[i], TCS[i])


# Bệnh cần loại trừ sớm nếu nằm trong nhóm đầu, dù điểm không cao.
BENH_CAN_LOAI_TRU_SOM = {
    "heart attack", "stroke", "pulmonary embolism", "appendicitis", "ectopic pregnancy", "meningitis",
    "sepsis", "subarachnoid hemorrhage", "intracerebral hemorrhage", "intracranial hemorrhage",
    "epidural hemorrhage", "subdural hemorrhage", "abdominal aortic aneurysm", "thoracic aortic aneurysm",
    "testicular torsion", "ovarian torsion", "intestinal obstruction", "volvulus", "intussusception",
    "peritonitis", "acute pancreatitis", "diabetic ketoacidosis", "hyperosmotic hyperketotic state",
    "carbon monoxide poisoning", "heat stroke", "cardiac arrest", "pneumothorax", "acute glaucoma",
    "retinal detachment", "placental abruption", "preeclampsia", "acute kidney injury", "encephalitis",
    "hepatic encephalopathy", "ascending cholangitis", "necrotizing fasciitis", "gas gangrene",
    "malignant hypertension", "transient ischemic attack", "gastrointestinal hemorrhage",
    "ischemia of the bowel", "esophageal varices", "acute respiratory distress syndrome (ards)",
    "endocarditis", "myocarditis", "orbital cellulitis", "endophthalmitis", "peritonsillar abscess",
    "rhabdomyolysis", "sickle cell crisis", "cerebral edema", "angina", "hypoglycemia",
    "acute fatty liver of pregnancy", "central retinal artery or vein occlusion",
}


def danh_gia_muc_do(co_text_canh_bao, tuoi, thong_tin, trieu_chung_co, xep_hang_benh):
    """Hợp nhất tín hiệu thành 3 mức: khan_cap / can_danh_gia_som / theo_doi, kèm lý do dễ hiểu."""
    thong_tin = thong_tin or {}
    ly_do = []
    ten_co = {TCS[i] for i in trieu_chung_co}
    if co_text_canh_bao and co_text_canh_bao.get("muc") == "khan_cap":
        return {"muc": "khan_cap", "ly_do": [co_text_canh_bao["ly_do"]]}
    muc = "theo_doi"
    if co_text_canh_bao and co_text_canh_bao.get("muc") == "can_danh_gia_som":
        muc = "can_danh_gia_som"
        ly_do.append(co_text_canh_bao["ly_do"])
    if thong_tin.get("muc_do") == "nang":
        muc = "can_danh_gia_som"
        ly_do.append("Bạn mô tả triệu chứng ở mức nặng")
    if thong_tin.get("khoi_phat") == "đột ngột" and (ten_co & {"headache", "dizziness", "fainting", "blindness", "diminished vision", "difficulty speaking", "slurring words", "sharp chest pain", "chest tightness", "shortness of breath", "difficulty breathing", "sharp abdominal pain", "focal weakness", "loss of sensation"}):
        muc = "can_danh_gia_som"
        ly_do.append("Triệu chứng khởi phát đột ngột")
    ngay = thong_tin.get("thoi_gian_ngay")
    if ngay is not None:
        if "fever" in ten_co and ngay >= 3:
            muc = "can_danh_gia_som"
            ly_do.append("Sốt kéo dài từ 3 ngày trở lên")
        elif "cough" in ten_co and ngay >= 21:
            muc = "can_danh_gia_som"
            ly_do.append("Ho kéo dài từ 3 tuần trở lên")
        elif ngay >= 14 and ten_co:
            muc = "can_danh_gia_som"
            ly_do.append("Triệu chứng kéo dài từ 2 tuần trở lên")
    nhom_nguy_co = tuoi is not None and (tuoi < 5 or tuoi >= 65)
    benh_nen = set(thong_tin.get("benh_nen", []))
    if "fever" in ten_co and nhom_nguy_co:
        muc = "can_danh_gia_som"
        ly_do.append("Sốt ở trẻ nhỏ hoặc người từ 65 tuổi trở lên")
    nguy_co_cao = {"Suy giảm miễn dịch", "Ung thư/đang điều trị ung thư", "Đang mang thai", "Bệnh tim mạch", "Bệnh thận", "Rối loạn đông máu/thuốc chống đông", "Bệnh phổi tắc nghẽn mạn tính"}
    if benh_nen & nguy_co_cao and ten_co & {"fever", "shortness of breath", "difficulty breathing", "vomiting", "sharp abdominal pain", "chills", "blood in stool", "blood in urine", "dizziness"}:
        muc = "can_danh_gia_som"
        ly_do.append("Có bệnh nền làm tăng nguy cơ biến chứng: " + ", ".join(sorted(benh_nen & nguy_co_cao)))
    if "Đái tháo đường" in benh_nen and ten_co & {"vomiting", "thirst", "polyuria", "fever", "blurry vision", "diminished vision", "fatigue"} and len(ten_co & {"vomiting", "thirst", "polyuria", "fever"}) >= 2:
        muc = "can_danh_gia_som"
        ly_do.append("Đái tháo đường kèm triệu chứng có thể liên quan đường huyết/mất nước")
    if xep_hang_benh:
        goc = [BENH[j] for _, j in xep_hang_benh[:3]]
        trung = [VI_BENH.get(b, b) for b in goc if b in BENH_CAN_LOAI_TRU_SOM]
        if trung and (xep_hang_benh[0][0] >= 0.12 or len(trung) >= 1):
            if len(ten_co) >= 2:
                muc = "can_danh_gia_som"
                ly_do.append("Trong nhóm khả năng đứng đầu có bệnh cần loại trừ sớm: " + ", ".join(trung))
    return {"muc": muc, "ly_do": list(dict.fromkeys(ly_do))}


# ----------------------------------------------------------------------------------------------
# Giải thích kết quả, độ tuổi, mô tả
# ----------------------------------------------------------------------------------------------
def nhom_tuoi(tuoi):
    if tuoi <= 5:
        return "Trẻ nhỏ (0–5 tuổi)"
    if tuoi <= 12:
        return "Trẻ em (6–12 tuổi)"
    if tuoi <= 17:
        return "Thanh thiếu niên (13–17 tuổi)"
    if tuoi <= 39:
        return "Người trưởng thành trẻ (18–39 tuổi)"
    if tuoi <= 59:
        return "Trung niên (40–59 tuổi)"
    return "Người cao tuổi (từ 60 tuổi)"


def thong_tin_tuoi(benh, tuoi, gioi=None):
    r = DO_TUOI.get(benh)
    if not r:
        return {"nhom_tuoi_thuong_gap": "Chưa có dữ liệu tuổi đáng tin cậy",
                "phu_hop_tuoi": "Chưa đủ dữ liệu",
                "ghi_chu_tuoi": "Không dùng tuổi để loại trừ bệnh này."}
    if r.get("gioi_tinh_ap_dung") == "Nam / người có tuyến tiền liệt" and gioi == "nu":
        return {"nhom_tuoi_thuong_gap": r["nhom_tuoi_thuong_gap"],
                "phu_hop_tuoi": "Không áp dụng theo giới tính khai báo",
                "ghi_chu_tuoi": "Bệnh này liên quan đến tuyến tiền liệt; không áp dụng cho người khai báo giới tính nữ."}
    lo, hi = int(r["tuoi_min_tham_khao"]), int(r["tuoi_max_tham_khao"])
    if r.get("loai_thong_tin") == "Độ tuổi khởi phát":
        phu_hop = "Thông tin về tuổi khởi phát, không phải giới hạn tuổi hiện tại"
    else:
        phu_hop = "Nằm trong khoảng tuổi thường gặp" if lo <= tuoi <= hi else "Ngoài khoảng tuổi thường gặp"
    return {"nhom_tuoi_thuong_gap": r["nhom_tuoi_thuong_gap"], "phu_hop_tuoi": phu_hop, "ghi_chu_tuoi": r["ghi_chu_tuoi"]}


def mo_ta_benh(benh_en):
    return MO_TA.get(benh_en, "")


def giai_thich_benh(benh_index, trieu_chung_co, trieu_chung_khong):
    """Giải thích bằng tần suất có điều kiện trong dữ liệu; nêu thêm triệu chứng điển hình còn thiếu."""
    present = sorted(set(trieu_chung_co), key=lambda i: P[benh_index, i], reverse=True)
    absent = sorted(set(trieu_chung_khong), key=lambda i: P[benh_index, i], reverse=True)
    supporting = [{"ten": ten_tc(i), "tan_suat_trong_du_lieu": round(float(P[benh_index, i]) * 100, 1)} for i in present[:5]]
    conflicting = [{"ten": ten_tc(i), "tan_suat_trong_du_lieu": round(float(P[benh_index, i]) * 100, 1)} for i in absent[:3]]
    bat_thuong = [ten_tc(i) for i in present if P[benh_index, i] < 0.05][:2]
    tipical = [i for i in np.argsort(-P[benh_index])[:6] if i not in set(trieu_chung_co) | set(trieu_chung_khong) and P[benh_index, i] >= 0.3]
    thieu = [{"ten": ten_tc(int(i)), "tan_suat_trong_du_lieu": round(float(P[benh_index, i]) * 100, 1)} for i in tipical[:3]]
    if supporting:
        reason = ("Các triệu chứng bạn xác nhận có xuất hiện trong dữ liệu huấn luyện của nhóm bệnh này: "
                  + ", ".join(x["ten"] for x in supporting) + ".")
    else:
        reason = "Chưa có triệu chứng xác nhận để giải thích kết quả."
    if bat_thuong:
        reason += " Lưu ý: " + ", ".join(bat_thuong) + " ít gặp ở nhóm bệnh này nên làm giảm mức phù hợp."
    if conflicting:
        reason += " Các triệu chứng bạn phủ nhận cũng được mô hình đối chiếu: " + ", ".join(x["ten"] for x in conflicting) + "."
    if thieu:
        reason += " Triệu chứng thường gặp của bệnh này mà bạn chưa nhắc tới: " + ", ".join(x["ten"] for x in thieu) + "."
    return {"trieu_chung_phu_hop": supporting, "trieu_chung_vang_mat": conflicting,
            "trieu_chung_dien_hinh_chua_hoi": thieu, "giai_thich": reason}
