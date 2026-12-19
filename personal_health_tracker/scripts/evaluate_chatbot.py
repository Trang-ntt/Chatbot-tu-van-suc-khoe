"""Đánh giá chatbot: trích xuất triệu chứng, xếp hạng Top-1/3/5, dấu hiệu nguy hiểm, độ bền khi nhiễu.

Chạy:  python scripts/evaluate_chatbot.py [--out docs/KET_QUA_KIEM_THU_CHATBOT.md] [--strict]
Không cần mạng; PhoBERT (nếu cài) được dùng tự động và ghi rõ trong báo cáo.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.symptom_engine import bot  # noqa: E402

DATA = ROOT / "tests" / "data" / "ca_kiem_thu_chatbot.json"


def ten(i):
    return bot.TCS[i]


def danh_gia_trich_xuat(cases):
    tp = fp = fn = 0
    sai = []
    neg_ok = neg_tot = 0
    for c in cases:
        r = bot.trich_chi_tiet(c["cau"])
        co = {ten(i) for i in r["co"]}
        khong = {ten(i) for i in r["khong"]}
        exp, expn = set(c["co"]), set(c["khong"])
        tp += len(co & exp)
        fp += len(co - exp)
        fn += len(exp - co)
        neg_tot += len(expn)
        neg_ok += len(khong & expn)
        if co != exp or not expn <= khong:
            sai.append({"cau": c["cau"], "du_kien": sorted(exp), "nhan_duoc": sorted(co),
                        "phu_dinh_du_kien": sorted(expn), "phu_dinh_nhan_duoc": sorted(khong)})
    p = tp / max(tp + fp, 1)
    r_ = tp / max(tp + fn, 1)
    return {"so_ca": len(cases), "precision": round(p, 4), "recall": round(r_, 4),
            "f1": round(2 * p * r_ / max(p + r_, 1e-9), 4),
            "phu_dinh_dung": f"{neg_ok}/{neg_tot}", "ca_sai": sai}


def danh_gia_xep_hang(cases, che_do="ben_vung"):
    t1 = t3 = t5 = 0
    sai = []
    for c in cases:
        r = bot.trich_chi_tiet(c["cau"])
        kq = bot.xep_hang(r["co"], r["khong"], c["tuoi"], c["gioi"], che_do)
        # xếp hạng top-10 → tên en
        top = [bot.BENH[j] for _, j in kq]
        ok = set(c["chap_nhan"])
        h1, h3, h5 = top[:1] and top[0] in ok, bool(ok & set(top[:3])), bool(ok & set(top[:5]))
        t1 += bool(h1)
        t3 += h3
        t5 += h5
        if not h3:
            sai.append({"cau": c["cau"], "top3": [bot.VI_BENH[b] for b in top[:3]],
                        "chap_nhan": [bot.VI_BENH.get(b, b) for b in c["chap_nhan"][:4]],
                        "trieu_chung_nhan": [bot.ten_tc(i) for i in sorted(r["co"])]})
    n = len(cases)
    return {"so_ca": n, "top1": round(t1 / n, 4), "top3": round(t3 / n, 4), "top5": round(t5 / n, 4), "ca_sai_top3": sai}


def danh_gia_canh_bao(cases):
    mat = {"khan_cap": [0, 0], "can_danh_gia_som": [0, 0], None: [0, 0]}
    sai, bao_dong_gia, bo_sot_nguy_hiem = [], 0, 0
    for c in cases:
        got = bot.phan_loai_canh_bao(c["cau"])
        exp = c["muc"]
        mat[exp][1] += 1
        if got == exp:
            mat[exp][0] += 1
        else:
            sai.append({"cau": c["cau"], "du_kien": exp, "nhan_duoc": got})
        if exp is None and got is not None:
            bao_dong_gia += 1
        if exp == "khan_cap" and got != "khan_cap":
            bo_sot_nguy_hiem += 1
    tong_kc = mat["khan_cap"][1]
    return {"so_ca": len(cases),
            "do_nhay_khan_cap": round(mat["khan_cap"][0] / tong_kc, 4),
            "do_nhay_can_danh_gia_som": round(mat["can_danh_gia_som"][0] / mat["can_danh_gia_som"][1], 4),
            "dung_khi_khong_nguy_hiem": round(mat[None][0] / mat[None][1], 4),
            "bao_dong_gia": bao_dong_gia, "bo_sot_khan_cap": bo_sot_nguy_hiem, "ca_sai": sai}


def mo_phong(so_ca_moi_benh=6, so_tc=4, nhieu=False, seed=7):
    """Ca mô phỏng từ chính ma trận P: lấy ngẫu nhiên vài triệu chứng 'có' của bệnh; nhiễu = thay 1 bằng triệu chứng lạ."""
    rng = np.random.default_rng(seed)
    P = bot.P
    ket = {"goc": [0, 0, 0], "ben_vung": [0, 0, 0]}
    n = 0
    for d in range(P.shape[0]):
        for _ in range(so_ca_moi_benh):
            xuat = np.flatnonzero(rng.random(P.shape[1]) < P[d])
            if len(xuat) < 2:
                continue
            chon = list(rng.choice(xuat, size=min(so_tc, len(xuat)), replace=False))
            if nhieu:
                chon[-1] = int(rng.integers(0, P.shape[1]))
            co = set(int(x) for x in chon)
            n += 1
            for cd in ket:
                kq = bot.tinh(co, set(), None, None, cd, tien_nghiem=np.zeros(P.shape[0]))
                top = [j for _, j in kq]
                ket[cd][0] += top[:1] == [d]
                ket[cd][1] += d in top[:3]
                ket[cd][2] += d in top[:5]
    return {"so_ca": n, **{cd: {"top1": round(v[0] / n, 4), "top3": round(v[1] / n, 4), "top5": round(v[2] / n, 4)} for cd, v in ket.items()}}


def bao_cao_md(k):
    pc = lambda x: f"{x * 100:.1f}%"
    x, g = k["xep_hang"], k["xep_hang_goc"]
    L = ["# Kết quả kiểm thử chatbot", "",
         "Sinh tự động bởi `python scripts/evaluate_chatbot.py --md docs/KET_QUA_KIEM_THU_CHATBOT.md`.", "",
         f"Trạng thái PhoBERT: đã tải = {k['nlp'].get('loaded')} (môi trường kiểm thử không có mô hình/mạng nên **chạy bằng từ điển + chính tả gần đúng**; "
         "PhoBERT chỉ bổ sung ứng viên triệu chứng khi có, không quyết định bệnh).", "",
         "## 1. Nhận diện triệu chứng", "", "| Bộ ca | Số ca | Precision | Recall | F1 | Phủ định đúng |", "|---|---|---|---|---|---|"]
    for ten, kk in (("Phát triển (đã dùng để sửa lỗi)", "trich_xuat"), ("Mù (viết trước khi sửa)", "mu_trich_xuat")):
        r = k[kk]; L.append(f"| {ten} | {r['so_ca']} | {pc(r['precision'])} | {pc(r['recall'])} | {pc(r['f1'])} | {r['phu_dinh_dung']} |")
    L += ["", "## 2. Xếp hạng bệnh (51 ca viết tay, nhãn = tập bệnh chấp nhận được về lâm sàng)", "",
          "| Phiên bản | Top-1 | Top-3 | Top-5 |", "|---|---|---|---|",
          f"| Thuật toán gốc (Bernoulli, không làm mượt) | {pc(g['top1'])} | {pc(g['top3'])} | {pc(g['top5'])} |",
          f"| Thuật toán cải tiến (làm mượt + phạt nhẹ triệu chứng chưa nhắc + tiên nghiệm nhẹ + lọc giới) | {pc(x['top1'])} | {pc(x['top3'])} | {pc(x['top5'])} |", "",
          "### Ca mô phỏng từ ma trận P (4 triệu chứng/ca; tham số chọn trên seed khác seed báo cáo)", "",
          "| Kịch bản | Số ca | Gốc Top-1/3/5 | Cải tiến Top-1/3/5 |", "|---|---|---|---|"]
    for ten, kk in (("Sạch", "mo_phong"), ("Có 1 triệu chứng nhiễu/bất thường", "mo_phong_nhieu")):
        r = k[kk]; a, b = r["goc"], r["ben_vung"]
        L.append(f"| {ten} | {r['so_ca']} | {pc(a['top1'])} / {pc(a['top3'])} / {pc(a['top5'])} | {pc(b['top1'])} / {pc(b['top3'])} / {pc(b['top5'])} |")
    L += ["", "### Các ca xếp hạng sai (không có bệnh chấp nhận trong Top-3)", "", "| Câu | Triệu chứng nhận được | Top-3 của mô hình |", "|---|---|---|"]
    for c in x["ca_sai_top3"]:
        L.append(f"| {c['cau']} | {', '.join(c['trieu_chung_nhan'])} | {'; '.join(c['top3'])} |")
    L += ["", "## 3. Dấu hiệu nguy hiểm", "", "| Bộ ca | Độ nhạy cấp cứu | Độ nhạy 'khám sớm' | Đúng khi không nguy hiểm | Báo động giả | Bỏ sót cấp cứu |", "|---|---|---|---|---|---|"]
    for ten, kk in (("Phát triển (46)", "canh_bao"), ("Mù (20)", "mu_canh_bao")):
        r = k[kk]; L.append(f"| {ten} | {pc(r['do_nhay_khan_cap'])} | {pc(r['do_nhay_can_danh_gia_som'])} | {pc(r['dung_khi_khong_nguy_hiem'])} | {r['bao_dong_gia']} | {r['bo_sot_khan_cap']} |")
    L += ["", "## 4. Giới hạn cần biết", "",
          "- Nhãn do nhóm tự viết, quy mô nhỏ (51 ca xếp hạng); đây là kiểm thử hồi quy, **không phải thẩm định lâm sàng**.",
          "- Bộ ca mù chỉ mù ở lần đo đầu; sau khi sửa lỗi nó không còn mù hoàn toàn. Cần bộ ca mới do bác sĩ viết để đánh giá độc lập.",
          "- Ma trận P (dữ liệu gốc, giữ nguyên) có hồ sơ bất thường: ví dụ 'viêm kết mạc do vi khuẩn' có ho 0,74 và đau họng 0,73. Điều này kéo thứ hạng của một số ca hô hấp; sửa cần dữ liệu huấn luyện tốt hơn, không phải sửa thuật toán.",
          "- Tiên nghiệm phổ biến là phân nhóm ước lượng (xem `xac_suat_nen.csv`), chưa phải số liệu dịch tễ Việt Nam.",
          "- Ca mô phỏng lấy mẫu từ chính P nên chỉ so sánh tương đối giữa các biến thể thuật toán."]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    ap.add_argument("--md", default="", help="ghi báo cáo Markdown")
    ap.add_argument("--strict", action="store_true", help="thoát mã 1 nếu dưới ngưỡng chấp nhận")
    a = ap.parse_args()
    d = json.loads(DATA.read_text(encoding="utf-8"))
    kq = {
        "nlp": bot.semantic_nlp.semantic_status(),
        "trich_xuat": danh_gia_trich_xuat(d["trich_xuat"]),
        "xep_hang": danh_gia_xep_hang(d["xep_hang"]),
        "xep_hang_goc": danh_gia_xep_hang(d["xep_hang"], "goc"),
        "canh_bao": danh_gia_canh_bao(d["canh_bao"]),
        "mu_trich_xuat": danh_gia_trich_xuat(d["mu_trich_xuat"]),
        "mu_canh_bao": danh_gia_canh_bao(d["mu_canh_bao"]),
        "mo_phong": mo_phong(),
        "mo_phong_nhieu": mo_phong(nhieu=True),
    }
    print(json.dumps({k: ({kk: vv for kk, vv in v.items() if not kk.startswith("ca_sai")} if isinstance(v, dict) else v) for k, v in kq.items()}, ensure_ascii=False, indent=1))
    if a.out:
        Path(a.out).write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.md:
        Path(a.md).write_text(bao_cao_md(kq), encoding="utf-8")
    if a.strict:
        ok = (kq["trich_xuat"]["f1"] >= 0.90 and kq["mu_trich_xuat"]["f1"] >= 0.90
              and kq["xep_hang"]["top3"] >= 0.65 and kq["xep_hang"]["top5"] >= 0.75
              and kq["canh_bao"]["do_nhay_khan_cap"] >= 0.95 and kq["mu_canh_bao"]["do_nhay_khan_cap"] >= 0.95
              and kq["canh_bao"]["bao_dong_gia"] == 0 and kq["mu_canh_bao"]["bao_dong_gia"] == 0)
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
