"""Tạo app/symptom_engine/xac_suat_nen.csv: nhóm phổ biến của bệnh dùng làm tiên nghiệm NHẸ.

Ma trận huấn luyện không còn số lượng ca theo bệnh nên không thể suy ra xác suất nền từ dữ liệu.
Bảng này là PHÂN NHÓM ƯỚC LƯỢNG theo mức phổ biến chung trong dân số (thường gặp / ít gặp / hiếm),
không phải số liệu dịch tễ. Hệ số rất nhẹ (x2 / x1 / x0,5) và có thể tắt bằng CHATBOT_PRIOR=0.
Nếu có data_en.csv, nên thay bằng số ca thật (xem docs/CHATBOT_ALGORITHM_NOTES.md).
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.symptom_engine import bot  # noqa: E402

THUONG_GAP = """common cold|flu|acute bronchitis|pharyngitis|strep throat|tonsillitis|acute sinusitis|
seasonal allergies (hay fever)|allergy|conjunctivitis|conjunctivitis due to allergy|conjunctivitis due to virus|
conjunctivitis due to bacteria|urinary tract infection|cystitis|gastritis|infectious gastroenteritis|indigestion|
gastroesophageal reflux disease (gerd)|chronic constipation|irritable bowel syndrome|tension headache|migraine|
anxiety|depression|primary insomnia|acne|eczema|contact dermatitis|seborrheic dermatitis|
fungal infection of the skin|athlete's foot|sprain or strain|muscle spasm|lumbago|chronic back pain|
osteoarthritis|hemorrhoids|high blood pressure|diabetes|asthma|anemia|iron deficiency anemia|dental caries|
gum disease|acute otitis media|otitis externa (swimmer's ear)|vaginal yeast infection|vaginitis|
premenstrual tension syndrome|menopause|kidney stone|pneumonia|hypercholesterolemia|hyperlipidemia|obesity|
food allergy|insect bite|diaper rash|chickenpox|viral exanthem|aphthous ulcer|stye|dengue fever|
benign vaginal discharge (leukorrhea)|allergy to animals|tinnitus of unknown cause|dry eye of unknown cause|
vitamin d deficiency|lactose intolerance|dermatitis due to sun exposure|cold sore|impetigo|scabies|
ear wax impaction|nasal polyp|tendinitis|plantar fasciitis|dyshidrosis|vitamin b12 deficiency""".replace("\n", "").split("|")

HIEM_TU_KHOA = ("cancer", "carcinoma", "sarcoma", "leukemia", "lymphoma", "myeloma", "melanoma", "ependymoma",
                "meningioma", "adenoma", "syndrome of inappropriate", "congenital", "dislocation of the vertebra")
HIEM_RIENG = """down syndrome|edward syndrome|turner syndrome|vacterl syndrome|moyamoya disease|wilson disease|
friedrich ataxia|huntington disease|amyotrophic lateral sclerosis (als)|chronic inflammatory demyelinating polyneuropathy (cidp)|
amyloidosis|hemochromatosis|cystic fibrosis|spinocerebellar ataxia|tuberous sclerosis|neurofibromatosis|
pseudohypoparathyroidism|hirschsprung disease|spina bifida|fetal alcohol syndrome|carcinoid syndrome|
kaposi sarcoma|rocky mountain spotted fever|valley fever|histoplasmosis|sporotrichosis|cryptococcosis|aspergillosis|
trichinosis|cysticercosis|gas gangrene|granuloma inguinale|lymphogranuloma venereum|lyme disease|toxoplasmosis|
myasthenia gravis|guillain barre syndrome|multiple sclerosis|scleroderma|systemic lupus erythematosis (sle)|
sarcoidosis|pemphigus|polycythemia vera|primary thrombocythemia|myelodysplastic syndrome|aplastic anemia|
sickle cell anemia|sickle cell crisis|hemophilia|von willebrand disease|cardiac arrest|heart contusion|
lung contusion|hydatidiform mole|primary immunodeficiency|hypergammaglobulinemia|syringomyelia|
wernicke korsakoff syndrome|mucositis|pulmonary eosinophilia|pneumoconiosis|vitreous hemorrhage|
extrapyramidal effect of drugs|glucocorticoid deficiency|urethral valves|zenker diverticulum|meckel diverticulum|
atrophy of the corpus cavernosum|complex regional pain syndrome|erythema multiforme|tietze syndrome|
thoracic outlet syndrome|vacterl syndrome|asperger syndrome|g6pd enzyme deficiency""".replace("\n", "").split("|")


def main():
    thuong = set(THUONG_GAP)
    hiem = set(HIEM_RIENG)
    rows = []
    thieu = [b for b in thuong | hiem if b not in bot.BENH]
    for b in bot.BENH:
        if b in thuong:
            muc = "thuong_gap"
        elif b in hiem or any(k in b for k in HIEM_TU_KHOA):
            muc = "hiem"
        else:
            muc = "it_gap"
        rows.append({"benh_en": b, "benh_vi": bot.VI_BENH[b], "muc": muc,
                     "ghi_chu": "Phân nhóm ước lượng theo mức phổ biến chung; chưa phải số liệu dịch tễ"})
    out = ROOT / "app" / "symptom_engine" / "xac_suat_nen.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["benh_en", "benh_vi", "muc", "ghi_chu"])
        w.writeheader()
        w.writerows(rows)
    dem = {m: sum(r["muc"] == m for r in rows) for m in ("thuong_gap", "it_gap", "hiem")}
    print(dem, "| tên không khớp mô hình:", thieu)


if __name__ == "__main__":
    main()
