import csv
import json
import time
from datetime import datetime
from pathlib import Path

from LLM_Application.llm import MODEL
from LLM_Application.pipeline import GroundedQA, ask_llm_only

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
PAUSE = 6

with open(HERE / "questions.csv", encoding="utf-8", newline="") as fh:
    questions = list(csv.DictReader(fh))

qa = GroundedQA()
records = []
for q in questions:
    print(f"{q['id']}: {q['question']}")
    llm_only = ask_llm_only(q["question"])
    time.sleep(PAUSE)
    grounded = qa.ask(q["question"])
    time.sleep(PAUSE)
    records.append({
        "id": q["id"],
        "question": q["question"],
        "llm_only_answer": llm_only,
        "grounded_answer": grounded["answer"],
        "grounded_status": grounded["status"],
        "linked_entities": [e["iri"] for e in grounded["entities"]],
        "facts_retrieved": len(grounded["facts"]),
        "paths_retrieved": len(grounded["paths"]),
        "cited": grounded["cited"],
        "unknown_citations": grounded["unknown_citations"],
        "cited_evidence": [{"id": f["id"], "fact": f["text"], "knowledge": f["status"]}
                           for f in grounded["facts"] if f["id"] in grounded["cited"]]
                          + [{"id": p["id"], "fact": p["title"], "knowledge": p["status"]}
                             for p in grounded["paths"] if p["id"] in grounded["cited"]],
        "prompt": grounded["prompt"],
    })

OUT.mkdir(exist_ok=True)
run = {"model": MODEL, "temperature": 0, "same_model_and_settings_for_both": True,
       "run_at": datetime.now().isoformat(timespec="seconds"), "records": records}
(OUT / "answers.json").write_text(json.dumps(run, indent=2, ensure_ascii=False), encoding="utf-8")
with open(OUT / "answers.csv", "w", encoding="utf-8", newline="") as fh:
    writer = csv.writer(fh)
    writer.writerow(["id", "question", "llm_only_answer", "grounded_answer", "cited"])
    for r in records:
        writer.writerow([r["id"], r["question"], r["llm_only_answer"], r["grounded_answer"], " ".join(r["cited"])])
print(f"Saved {len(records)} question pairs to {OUT}")
