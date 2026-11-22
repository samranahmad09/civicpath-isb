import csv
import time
from collections import defaultdict
from pathlib import Path

from Multi_Hop_Reasoning.graphdb import select
from Multi_Hop_Reasoning.reasoner import RES, Reasoner, short

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "results"


def one_hop_prerequisites(reasoner, service):
    return {step[-1][2] for step in reasoner.steps(service)}


def one_hop_dependents(reasoner, target):
    return {service for service in reasoner.services() if target in one_hop_prerequisites(reasoner, service)}


def one_hop_authority(reasoner, authority):
    provided, _ = reasoner.authority_services(authority)
    direct = {service for service in reasoner.services() if one_hop_prerequisites(reasoner, service) & set(provided)}
    return set(provided) | direct


def gold_authority(authority):
    query = f"""SELECT DISTINCT ?s WHERE {{
      ?s a cp:Service .
      {{ ?s cp:dependsOn* ?t . }}
      UNION
      {{ ?s cp:requiresDocument ?group . ?group a cp:DocumentGroup . ?member cp:countsAs ?group ; cp:issuedBy ?t . }}
      ?t cp:providedBy ?a . ?a cp:partOf* <{authority}> . }}"""
    return {row["s"] for row in select(query)}


def scores(rows, column):
    hits = sum(len(row[column] & row["gold"]) for row in rows)
    predicted = sum(len(row[column]) for row in rows)
    gold = sum(len(row["gold"]) for row in rows)
    precision = hits / predicted if predicted else 1.0
    recall = hits / gold if gold else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    exact = sum(row[column] == row["gold"] for row in rows) / len(rows)
    return [exact, precision, recall, f1]


reasoner = Reasoner()
services = reasoner.services()
authorities = sorted(iri for iri in reasoner.label if iri.startswith(RES + "authority/"))
OUT.mkdir(exist_ok=True)

gold_depends = defaultdict(set)
for row in select("SELECT ?s ?o WHERE { ?s a cp:Service ; cp:dependsOn ?o }"):
    gold_depends[row["s"]].add(row["o"])

rows = []
start = time.perf_counter()
for service in services:
    rows.append({"template": "T1 prerequisites of a service", "question": service, "gold": gold_depends[service],
                 "reasoner": set(reasoner.prerequisites(service)), "baseline": one_hop_prerequisites(reasoner, service)})
for target in sorted(set().union(*gold_depends.values())):
    rows.append({"template": "T2 services that need a service first", "question": target,
                 "gold": {service for service, found in gold_depends.items() if target in found},
                 "reasoner": set(reasoner.dependents(target)), "baseline": one_hop_dependents(reasoner, target)})
for authority in authorities:
    provided, involved = reasoner.authority_services(authority)
    rows.append({"template": "T3 services that involve an authority", "question": authority,
                 "gold": gold_authority(authority), "reasoner": set(provided) | set(involved),
                 "baseline": one_hop_authority(reasoner, authority)})
elapsed = time.perf_counter() - start

with open(OUT / "benchmark.csv", "w", encoding="utf-8", newline="") as fh:
    writer = csv.writer(fh)
    writer.writerow(["template", "question", "gold_answers", "reasoner_answers", "one_hop_answers", "needs_multi_hop",
                     "reasoner_exact", "one_hop_exact", "found_only_by_multi_hop"])
    for row in rows:
        row["multi_hop"] = bool(row["gold"] - row["baseline"])
        writer.writerow([row["template"], short(row["question"]), len(row["gold"]), len(row["reasoner"]),
                         len(row["baseline"]), "yes" if row["multi_hop"] else "no", row["reasoner"] == row["gold"],
                         row["baseline"] == row["gold"], "; ".join(sorted(short(x) for x in row["gold"] - row["baseline"]))])

summary = []
for template in sorted({row["template"] for row in rows}) + ["All templates"]:
    chosen = [row for row in rows if template in (row["template"], "All templates")]
    for subset, part in [("all", chosen), ("needs multi-hop", [row for row in chosen if row["multi_hop"]])]:
        if part:
            summary.append([template, subset, len(part)] + scores(part, "reasoner") + scores(part, "baseline"))
with open(OUT / "summary.csv", "w", encoding="utf-8", newline="") as fh:
    writer = csv.writer(fh)
    writer.writerow(["template", "questions", "count", "reasoner_exact_match", "reasoner_precision", "reasoner_recall",
                     "reasoner_f1", "one_hop_exact_match", "one_hop_precision", "one_hop_recall", "one_hop_f1"])
    for line in summary:
        writer.writerow(line[:3] + [f"{value:.2f}" for value in line[3:]])

triples = set()
for service in services:
    for paths in reasoner.prerequisites(service).values():
        for path in paths:
            triples.update(path)
for authority in authorities:
    provided, involved = reasoner.authority_services(authority)
    for path in list(provided.values()) + [path for paths in involved.values() for path in paths]:
        triples.update(path)
values = " ".join(f"(<{s}> <{p}> <{o}>)" for s, p, o in sorted(triples))
stored = int(select(f"SELECT (COUNT(*) AS ?n) WHERE {{ VALUES (?s ?p ?o) {{ {values} }} ?s ?p ?o }}", infer=False)[0]["n"])
with open(OUT / "path_validity.csv", "w", encoding="utf-8", newline="") as fh:
    writer = csv.writer(fh)
    writer.writerow(["distinct_path_edges", "edges_stored_as_explicit_triples"])
    writer.writerow([len(triples), stored])

rule = (ROOT / "SPARQL_Queries" / "rules" / "R1_eligibility_for_wanted_services.rq").read_text(encoding="utf-8")
verdicts = {(row["citizen"], row["wants"]): row for row in select(rule)}
goals = select("SELECT ?c ?s WHERE { ?c cp:wantsService ?s }", infer=False)
agreement = 0
with open(OUT / "eligibility_vs_rule_R1.csv", "w", encoding="utf-8", newline="") as fh:
    writer = csv.writer(fh)
    writer.writerow(["citizen", "goal", "reasoner_can_apply_now", "rule_R1_eligible_now", "agree", "steps_in_plan",
                     "reasoner_missing_or_to_obtain", "rule_R1_missing"])
    for goal in sorted(goals, key=lambda g: (reasoner.name(g["c"]), reasoner.name(g["s"]))):
        steps = reasoner.plan(goal["c"], goal["s"])
        now = "yes" if len(steps) == 1 and steps[0]["ok"] else "no"
        verdict = verdicts[(reasoner.name(goal["c"]), reasoner.name(goal["s"]))]
        agreement += now == verdict["eligibleNow"]
        lacking = sorted(reasoner.name(d) for d in steps[-1]["missing"] + [d for d, _ in steps[-1]["obtain"]])
        writer.writerow([reasoner.name(goal["c"]), reasoner.name(goal["s"]), now, verdict["eligibleNow"],
                         now == verdict["eligibleNow"], len(steps), "; ".join(lacking), verdict.get("missingDocuments", "")])

examples = [("prerequisites", ["IDP"]), ("dependents", ["CNIC_New"]), ("plan", ["C01", "LearnerPermit"]),
            ("plan", ["C02", "Domicile"]), ("connect", ["svc:CharacterCertificate", "auth:NADRA"]), ("authority", ["NADRA"])]
with open(OUT / "examples.txt", "w", encoding="utf-8", newline="") as fh:
    for task, names in examples:
        fh.write(f"$ python -m Multi_Hop_Reasoning.reasoner {task} {' '.join(names)}\n")
        fh.write(reasoner.report(task, [reasoner.find(name) for name in names]) + "\n\n")

print(f"{len(rows)} benchmark questions answered in {elapsed:.2f} s")
for line in summary:
    print(f"{line[0]:38s} {line[1]:16s} n={line[2]:3d}  reasoner EM={line[3]:.2f} F1={line[6]:.2f}  "
          f"one-hop EM={line[7]:.2f} R={line[9]:.2f} F1={line[10]:.2f}")
print(f"Path edges stored as explicit triples: {stored} of {len(triples)}")
print(f"Eligibility agreement with rule R1: {agreement} of {len(goals)}")
