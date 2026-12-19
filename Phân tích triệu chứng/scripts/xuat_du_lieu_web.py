"""Xuất dữ liệu của chatbot (mo_hinh.npz, tu_dien.csv, dong_nghia.csv,
phan_loai_do_tuoi.csv) sang du_lieu_bot.js để trang HTML dùng đúng cùng dữ liệu.

Chạy lại file này mỗi khi bạn đổi mô hình / từ điển / đồng nghĩa / độ tuổi:
    python xuat_du_lieu_web.py
"""
import base64, csv, gzip, json, re
from pathlib import Path
import numpy as np

BASE = Path(__file__).resolve().parent.parent / 'data'  # đặt các file nguồn vào data/
OUT = BASE.parent / 'app' / 'static' / 'du_lieu_bot.js'
HE_SO = 8000  # P được nén uint16 rồi gzip để giảm dung lượng tải (sai số log < 0.0001)

NHOM = ['Toàn thân', 'Hô hấp', 'Tiêu hóa', 'Tiết niệu', 'Sinh dục & sản phụ khoa',
        'Cơ xương khớp', 'Tim mạch', 'Thần kinh', 'Nội tiết', 'Thị giác',
        'Tai mũi họng', 'Răng miệng', 'Trí nhớ', 'Da', 'Tâm lý & giấc ngủ',
        'Dấu hiệu nguy hiểm', 'Khác']

# Dấu hiệu cần đi khám/cấp cứu: khớp với phan_loai_canh_bao() trong bot.py
KHAN_CAP = ['fainting', 'seizures', 'focal weakness', 'slurring words', 'difficulty speaking']
CAN_DANH_GIA_SOM = ['shortness of breath', 'difficulty breathing', 'hurts to breath',
                    'sharp chest pain', 'burning chest pain', 'hemoptysis', 'vomiting blood']
# Cặp triệu chứng loại trừ nhau trên giao diện
XUNG_DOT = [['diarrhea', 'constipation'], ['weight gain', 'recent weight loss']]

QUY_TAC = [  # (nhóm, regex trên tên tiếng Anh); khớp đầu tiên thắng
    ('Dấu hiệu nguy hiểm', r'^(fainting|seizures|focal weakness|slurring words|difficulty speaking)$'),
    ('Trí nhớ', r'memory'),
    ('Tiết niệu', r'\burin|polyurin|bladder|kidney|bedwetting|polyuria|hesitancy|suprapubic'),
    ('Sinh dục & sản phụ khoa', r'vagin|menstru|pregnan|vulva|breast|nipple|uterine|pelvic|penis|penile|scrotum|testic|prostate|impotence|ejaculation|orgasm|sex drive|intercourse|infertility|menopause|hot flashes|postpartum|groin'),
    ('Tâm lý & giấc ngủ', r'anxiety|depress|insomnia|emotional|anger|hostile|antisocial|delusion|hysterical|fears|nightmare|sleepwalking|sleepiness|restlessness|obsession|temper|self-esteem|nailbiting|abusing|drug abuse|smoking|irritable infant|stutter'),
    ('Hô hấp', r'hoarse|cough|breath|wheez|sputum|apnea|hemoptysis|chest tightness|congestion in chest|breathing|shortness'),
    ('Tim mạch', r'chest pain|palpitation|heart(?!burn)|circulation|edema|fluid retention|lymphedema|flushing'),
    ('Tai mũi họng', r'facial pain|throat|tonsil|nose|nasal|nostril|sinus|\bear\b|ear\(s\)|\bears\b|hearing|nosebleed|smell|sneez|coryza|ringing|plugged|drainage|redness in or around nose'),
    ('Răng miệng', r'mouth|gum|tooth|tongue|\blips?\b|jaw'),
    ('Thị giác', r'eye|vision|pupils|blind|lacrimation|cross-eyed|spots or clouds'),
    ('Tiêu hóa', r'abdom|stomach|nausea|vomit|diarrhea|constipation|stool|anus|rectal|melena|heartburn|regurgitation|spitting up|swallow|\beating|difficulty eating|feeding|appetite|flatulence|bloating|belly|burning abdominal'),
    ('Nội tiết', r'^(lack of growth|excessive growth|weight gain|recent weight loss|underweight|thirst|excessive appetite)$'),
    ('Da', r'skin|acne|rash|mole|wart|hair|scalp|nail|wrinkle|bumps|pimples'),
    ('Thần kinh', r'dizziness|headache|involuntary|paresthesia|loss of sensation|problems with movement|pupils'),
    ('Cơ xương khớp', r'\b(arm|hand|finger|wrist|elbow|shoulder|knee|leg|foot|toe|ankle|hip|back|neck|joint|muscle|bones?|rib|side)\b|posture|bowlegged|feet turned|ache all over|stiffness all over|cramps and spasms|lower body'),
    ('Toàn thân', r'fever|chills|fatigue|weakness|feeling|sweating|pallor|jaundice|lymph|allergic|flu-like'),
]


def phan_nhom(en):
    for nhom, mau in QUY_TAC:
        if re.search(mau, en):
            return nhom
    return 'Khác'


def doc_csv(ten):
    p = BASE / ten
    if not p.exists():
        return []
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def main():
    z = np.load(BASE / 'mo_hinh.npz', allow_pickle=False)
    benh, tcs, P = z['benh'].astype(str).tolist(), z['tcs'].astype(str).tolist(), z['P']

    vi_tc, vi_benh = {}, {}
    for r in doc_csv('tu_dien.csv'):
        en, vi = (r.get('en') or '').strip(), (r.get('vi') or '').strip()
        if en and vi:
            (vi_tc if r.get('loai') == 'trieu_chung' else vi_benh)[en] = vi
    dong_nghia = {r['en'].strip(): [x.strip() for x in r['cach_noi'].split(';') if x.strip()]
                  for r in doc_csv('dong_nghia.csv')}
    do_tuoi = {r['benh_en'].strip(): {
        'min': int(r['tuoi_min_tham_khao']), 'max': int(r['tuoi_max_tham_khao']),
        'nhom': r['nhom_tuoi_thuong_gap'], 'ghiChu': r['ghi_chu_tuoi'],
        'gioi': r.get('gioi_tinh_ap_dung', ''), 'loai': r.get('loai_thong_tin', '')}
        for r in doc_csv('phan_loai_do_tuoi.csv')}

    trieu_chung = [{'en': t, 'vi': vi_tc.get(t, t), 'nhom': phan_nhom(t),
                    'dn': dong_nghia.get(t, [])} for t in tcs]
    benh_ds = [{'en': b, 'vi': vi_benh.get(b, b), **({'tuoi': do_tuoi[b]} if b in do_tuoi else {})}
               for b in benh]

    v = np.rint(-np.log(np.clip(P, 1e-9, 1)) * HE_SO)
    assert v.max() < 65536
    b64 = base64.b64encode(gzip.compress(v.astype('<u2').tobytes(), compresslevel=9, mtime=0)).decode('ascii')

    du_lieu = {
        'heSo': HE_SO, 'soBenh': len(benh), 'soTrieuChung': len(tcs),
        'nhom': NHOM, 'trieuChung': trieu_chung, 'benh': benh_ds,
        'khanCap': KHAN_CAP, 'canDanhGiaSom': CAN_DANH_GIA_SOM, 'xungDot': XUNG_DOT,
        'Pz': b64,
    }
    out = OUT
    out.write_text('// File tự sinh bởi xuat_du_lieu_web.py - KHÔNG sửa tay.\n'
                   'const DU_LIEU_BOT = ' + json.dumps(du_lieu, ensure_ascii=False, separators=(',', ':')) + ';\n',
                   encoding='utf-8')
    print(f'Đã ghi {out.name}: {len(benh)} bệnh, {len(tcs)} triệu chứng, {out.stat().st_size // 1024} KB')
    dem = {}
    for t in trieu_chung:
        dem[t['nhom']] = dem.get(t['nhom'], 0) + 1
    print(dem)


if __name__ == '__main__':
    main()
