import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"


def read(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


questions = {q["id"]: q for q in read(HERE / "questions.csv")}
answers = {r["id"]: r for r in json.loads((OUT / "answers.json").read_text(encoding="utf-8"))["records"]}
judgments = read(HERE / "judgments.csv")

with open(OUT / "comparison_table.csv", "w", encoding="utf-8", newline="") as fh:
    writer = csv.writer(fh)
    writer.writerow(["CQ / question", "Expected answer", "LLM only", "KG-grounded", "Correct? A / B", "Evidence available? A / B"])
    for j in judgments:
        q, a = questions[j["id"]], answers[j["id"]]
        writer.writerow([f"{q['id']} ({q['original_cq']}): {q['question']}", q["expected_answer"], a["llm_only_answer"],
                         a["grounded_answer"], f"{j['correct_llm_only']} / {j['correct_grounded']}",
                         f"{j['evidence_llm_only']} / {j['evidence_grounded']}"])

summary = {
    "questions": len(judgments),
    "correct_llm_only": sum(j["correct_llm_only"] == "Yes" for j in judgments),
    "correct_grounded": sum(j["correct_grounded"] == "Yes" for j in judgments),
    "key_facts_total": sum(int(j["key_facts_total"]) for j in judgments),
    "key_facts_llm_only": sum(int(j["key_facts_llm_only"]) for j in judgments),
    "key_facts_grounded": sum(int(j["key_facts_grounded"]) for j in judgments),
    "unsupported_claims_llm_only": sum(int(j["unsupported_claims_llm_only"]) for j in judgments),
    "unsupported_claims_grounded": sum(int(j["unsupported_claims_grounded"]) for j in judgments),
    "evidence_llm_only": sum(j["evidence_llm_only"] == "Yes" for j in judgments),
    "evidence_grounded": sum(j["evidence_grounded"] == "Yes" for j in judgments),
}
with open(OUT / "summary.csv", "w", encoding="utf-8", newline="") as fh:
    writer = csv.writer(fh)
    writer.writerow(["measure", "value"])
    writer.writerows(summary.items())
for name, value in summary.items():
    print(f"{name:30s} {value}")
