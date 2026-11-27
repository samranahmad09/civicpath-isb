import csv
import io
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
QUERIES = ROOT / "SPARQL_Queries"
RESULTS = ROOT / "Results"
ENDPOINT = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:7200/repositories/civicpath-isb"
INFERENCE_DEPENDENT = {"Q02_idp_prerequisite_chain", "Q03_idp_chain_offices", "Q14_inferred_service_classes", "Q15_24x7_driving_test"}


def run(query, infer):
    response = requests.post(
        ENDPOINT,
        data={"query": query, "infer": "true" if infer else "false"},
        headers={"Accept": "text/csv"},
        timeout=60,
    )
    response.raise_for_status()
    return response.content.decode("utf-8")


def count_rows(text):
    return max(len(list(csv.reader(io.StringIO(text)))) - 1, 0)


RESULTS.mkdir(exist_ok=True)
summary = []
files = (sorted(QUERIES.glob("Q*.rq")) + sorted((QUERIES / "inference").glob("*.rq"))
         + sorted((QUERIES / "rules").glob("*.rq")) + sorted((QUERIES / "checks").glob("*.rq")))
for path in files:
    query = path.read_text(encoding="utf-8")
    name = path.stem
    with_inference = run(query, True)
    (RESULTS / f"{name}.csv").write_text(with_inference, encoding="utf-8", newline="")
    row = {"query": name, "rows_with_inference": count_rows(with_inference), "rows_explicit_only": ""}
    if path.parent.name == "inference" or name in INFERENCE_DEPENDENT:
        explicit_only = run(query, False)
        (RESULTS / f"{name}_explicit_only.csv").write_text(explicit_only, encoding="utf-8", newline="")
        row["rows_explicit_only"] = count_rows(explicit_only)
    summary.append(row)
    print(f"{name:42s} {row['rows_with_inference']:>4} rows   explicit only: {row['rows_explicit_only']}")

counts = {}
for graph in ("explicit", "implicit"):
    text = run(f"SELECT (COUNT(*) AS ?n) FROM <http://www.ontotext.com/{graph}> WHERE {{ ?s ?p ?o }}", True)
    counts[graph] = int(text.splitlines()[1])
with open(RESULTS / "statement_counts.csv", "w", encoding="utf-8", newline="") as fh:
    writer = csv.writer(fh)
    writer.writerow(["explicit_statements", "inferred_statements", "total"])
    writer.writerow([counts["explicit"], counts["implicit"], counts["explicit"] + counts["implicit"]])

with open(RESULTS / "summary.csv", "w", encoding="utf-8", newline="") as fh:
    writer = csv.DictWriter(fh, fieldnames=["query", "rows_with_inference", "rows_explicit_only"])
    writer.writeheader()
    writer.writerows(summary)

print()
print(f"Explicit statements: {counts['explicit']}   inferred: {counts['implicit']}")
