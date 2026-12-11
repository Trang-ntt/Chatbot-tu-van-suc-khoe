"""Audit all model disease/symptom labels against Vietnamese dictionary values."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.symptom_engine import bot

ALLOWED_SYMPTOM_LOANWORDS = set("""
protein vitamin insulin cocaine heroin methamphetamine hiv aids hpv covid virus bacterial viral
fungal fungus parasite polyp sarcoma lichen herpes herpangina cholesteatoma achalasia tic stress
folate glucocorticoid hormone hormones dopamine serotonin cholesterol creatinine bilirubin
hemoglobin hematocrit
""".split())
ENGLISH_FUNCTION_WORDS = set("and or the of with due to after before from in on at for by as is are was were".split())


def audit():
    errors = []
    for source, translated in bot.VI_TC.items():
        if not translated.strip() or translated.casefold() == source.casefold():
            errors.append(("symptom-empty-or-English", source, translated))
            continue
        src = set(re.findall(r"[a-z]{3,}", source.casefold()))
        dst = set(re.findall(r"[a-z]{3,}", translated.casefold()))
        leftovers = (src & dst) - ALLOWED_SYMPTOM_LOANWORDS
        if leftovers:
            errors.append(("symptom-English-leftover", source, translated, sorted(leftovers)))
    for source, translated in bot.VI_BENH.items():
        if not translated.strip() or translated.casefold() == source.casefold():
            errors.append(("disease-empty-or-English", source, translated))
            continue
        src = set(re.findall(r"[a-z]{2,}", source.casefold()))
        dst = set(re.findall(r"[a-z]{2,}", translated.casefold()))
        leftovers = (src & dst) & ENGLISH_FUNCTION_WORDS
        if leftovers:
            errors.append(("disease-English-function-word", source, translated, sorted(leftovers)))
    if set(bot.TCS) != set(bot.VI_TC):
        errors.append(("symptom-coverage", len(bot.TCS), len(bot.VI_TC)))
    if set(bot.BENH) != set(bot.VI_BENH):
        errors.append(("disease-coverage", len(bot.BENH), len(bot.VI_BENH)))
    print(f"Diseases: {len(bot.BENH)}; symptoms: {len(bot.TCS)}; errors: {len(errors)}")
    for error in errors:
        print(error)
    return not errors


if __name__ == "__main__":
    raise SystemExit(0 if audit() else 1)
