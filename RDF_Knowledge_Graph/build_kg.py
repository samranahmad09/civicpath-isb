import csv
import sys
from pathlib import Path

from rdflib import BNode, Graph, Literal, Namespace, OWL, RDF, RDFS, XSD
from rdflib.compare import isomorphic
from rdflib.namespace import SKOS

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "Dataset" / "clean"
OUT = ROOT / "RDF_Knowledge_Graph"
ONTOLOGY = ROOT / "Ontology" / "civicpath_ontology.ttl"

BASE = "http://example.org/civicpath/"
CP = Namespace(BASE + "ontology#")
SVC = Namespace(BASE + "resource/service/")
DOC = Namespace(BASE + "resource/document/")
AUTH = Namespace(BASE + "resource/authority/")
OFF = Namespace(BASE + "resource/office/")
AREA = Namespace(BASE + "resource/area/")
CTZ = Namespace(BASE + "resource/citizen/")
SRC = Namespace(BASE + "resource/source/")

PREFIXES = {"cp": CP, "svc": SVC, "doc": DOC, "auth": AUTH, "off": OFF, "area": AREA, "ctz": CTZ, "src": SRC, "skos": SKOS}

errors = []


def read(name):
    with open(CLEAN / name, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def split(value):
    return [part.strip() for part in value.split(";") if part.strip()]


def check(kind, value, known):
    if value not in known:
        errors.append(f"{kind} '{value}' is not defined")


def add_number(g, subject, prop, value):
    if value.strip():
        g.add((subject, prop, Literal(int(value))))


def add_text(g, subject, prop, value):
    if value.strip():
        g.add((subject, prop, Literal(value.strip())))


def add_flag(g, subject, prop, value):
    if value.strip():
        g.add((subject, prop, Literal(value.strip().lower() == "true")))


def save(graph, path, fmt):
    if path.exists():
        old = Graph()
        old.parse(path, format=fmt)
        if isomorphic(old, graph):
            return
    graph.serialize(path, format=fmt)


authorities = read("authorities.csv")
areas = read("areas.csv")
sources = read("sources.csv")
services = read("services.csv")
documents = read("documents.csv")
requirements = read("requirements.csv")
offices = read("offices.csv")
service_offices = read("service_offices.csv")
citizens = read("citizens.csv")
aliases = read("aliases.csv")

authority_ids = {r["authority_id"] for r in authorities}
area_ids = {r["area_id"] for r in areas}
source_ids = {r["source_id"] for r in sources}
service_ids = {r["service_id"] for r in services}
document_ids = {r["document_id"] for r in documents}
office_ids = {r["office_id"] for r in offices}

g = Graph()
for prefix, ns in PREFIXES.items():
    g.bind(prefix, ns)

for r in authorities:
    a = AUTH[r["authority_id"]]
    g.add((a, RDF.type, CP[r["category"]]))
    g.add((a, RDFS.label, Literal(r["label"])))
    if r["part_of"]:
        check("authority", r["part_of"], authority_ids)
        g.add((a, CP.partOf, AUTH[r["part_of"]]))
    g.add((a, CP.website, Literal(r["website"], datatype=XSD.anyURI)))

for r in areas:
    p = AREA[r["area_id"]]
    g.add((p, RDF.type, CP[r["category"]]))
    g.add((p, RDFS.label, Literal(r["label"])))
    if r["located_in"]:
        check("area", r["located_in"], area_ids)
        g.add((p, CP.locatedIn, AREA[r["located_in"]]))

for r in sources:
    s = SRC[r["source_id"]]
    g.add((s, RDF.type, CP.SourcePage))
    g.add((s, RDFS.label, Literal(r["title"])))
    g.add((s, CP.url, Literal(r["url"], datatype=XSD.anyURI)))
    g.add((s, CP.accessedOn, Literal(r["accessed_on"] + "T00:00:00", datatype=XSD.dateTime)))
    g.add((s, CP.sourceKind, Literal(r["kind"])))
    g.add((s, CP.localCopy, Literal(r["local_copy"])))

for r in services:
    s = SVC[r["service_id"]]
    g.add((s, RDF.type, CP[r["category"]]))
    g.add((s, RDFS.label, Literal(r["label"])))
    check("authority", r["authority"], authority_ids)
    g.add((s, CP.providedBy, AUTH[r["authority"]]))
    add_number(g, s, CP.normalFeePKR, r["normal_fee_pkr"])
    add_number(g, s, CP.urgentFeePKR, r["urgent_fee_pkr"])
    add_number(g, s, CP.executiveFeePKR, r["executive_fee_pkr"])
    add_number(g, s, CP.maxFeePKR, r["max_fee_pkr"])
    add_text(g, s, CP.feeNote, r["fee_note"])
    add_number(g, s, CP.processingDays, r["processing_days"])
    add_number(g, s, CP.fastestProcessingDays, r["fastest_processing_days"])
    add_number(g, s, CP.minimumAge, r["min_age"])
    add_number(g, s, CP.maximumAge, r["max_age"])
    add_flag(g, s, CP.requiresIslamabadAddress, r["islamabad_address_required"])
    add_number(g, s, CP.validityMonths, r["validity_months"])
    add_number(g, s, CP.waitingPeriodDays, r["waiting_days"])
    for d in split(r["renews"]):
        check("document", d, document_ids)
        g.add((s, CP.renews, DOC[d]))
    for p in split(r["prerequisite_services"]):
        check("service", p, service_ids)
        g.add((s, CP.hasPrerequisiteService, SVC[p]))
    for src in split(r["sources"]):
        check("source", src, source_ids)
        g.add((s, CP.documentedIn, SRC[src]))
    add_text(g, s, RDFS.comment, r["comment"])

for r in documents:
    d = DOC[r["document_id"]]
    g.add((d, RDF.type, CP[r["category"]]))
    g.add((d, RDFS.label, Literal(r["label"])))
    if r["issued_by"]:
        check("service", r["issued_by"], service_ids)
        g.add((d, CP.issuedBy, SVC[r["issued_by"]]))
    for other in split(r["counts_as"]):
        check("document", other, document_ids)
        g.add((d, CP.countsAs, DOC[other]))
    add_text(g, d, RDFS.comment, r["comment"])

for r in requirements:
    check("service", r["service_id"], service_ids)
    check("document", r["document_id"], document_ids)
    prop = CP.requiresDocument if r["kind"] == "mandatory" else CP.requiresIfApplicable
    g.add((SVC[r["service_id"]], prop, DOC[r["document_id"]]))
    if r["note"].strip():
        axiom = BNode()
        g.add((axiom, RDF.type, OWL.Axiom))
        g.add((axiom, OWL.annotatedSource, SVC[r["service_id"]]))
        g.add((axiom, OWL.annotatedProperty, prop))
        g.add((axiom, OWL.annotatedTarget, DOC[r["document_id"]]))
        g.add((axiom, RDFS.comment, Literal(r["note"].strip())))

for r in offices:
    o = OFF[r["office_id"]]
    g.add((o, RDF.type, CP[r["category"]]))
    g.add((o, RDFS.label, Literal(r["label"])))
    check("authority", r["operated_by"], authority_ids)
    g.add((o, CP.operatedBy, AUTH[r["operated_by"]]))
    if r["area"]:
        check("area", r["area"], area_ids)
        g.add((o, CP.locatedIn, AREA[r["area"]]))
    add_text(g, o, CP.address, r["address_or_url"])
    add_text(g, o, CP.openingHours, r["opening_hours"])
    add_flag(g, o, CP.open24x7, r["open_24x7"])
    add_text(g, o, CP.phone, r["phone"])
    for src in split(r["source"]):
        check("source", src, source_ids)
        g.add((o, CP.documentedIn, SRC[src]))

for r in service_offices:
    check("service", r["service_id"], service_ids)
    check("office", r["office_id"], office_ids)
    g.add((SVC[r["service_id"]], CP.availableAt, OFF[r["office_id"]]))

for r in citizens:
    c = CTZ[r["citizen_id"]]
    g.add((c, RDF.type, CP.Citizen))
    g.add((c, RDFS.label, Literal(r["label"])))
    add_number(g, c, CP.age, r["age"])
    check("area", r["lives_in"], area_ids)
    g.add((c, CP.livesIn, AREA[r["lives_in"]]))
    add_flag(g, c, CP.cnicShowsIslamabadAddress, r["cnic_islamabad_address"])
    for d in split(r["holds"]):
        check("document", d, document_ids)
        g.add((c, CP.holdsDocument, DOC[d]))
    for s in split(r["wants"]):
        check("service", s, service_ids)
        g.add((c, CP.wantsService, SVC[s]))
    add_text(g, c, RDFS.comment, r["comment"])

alias_targets = {"service": (SVC, service_ids), "document": (DOC, document_ids),
                 "authority": (AUTH, authority_ids), "office": (OFF, office_ids)}
for r in aliases:
    namespace, known = alias_targets[r["kind"]]
    check(r["kind"], r["entity_id"], known)
    g.add((namespace[r["entity_id"]], SKOS.altLabel, Literal(r["alias"])))

if errors:
    print("Data errors found:")
    for e in errors:
        print(" -", e)
    sys.exit(1)

ontology = Graph()
ontology.parse(ONTOLOGY, format="turtle")

kg = Graph()
for prefix, ns in PREFIXES.items():
    kg.bind(prefix, ns)
for t in ontology:
    kg.add(t)
for t in g:
    kg.add(t)

save(g, OUT / "civicpath_instances.ttl", "turtle")
save(kg, OUT / "civicpath_kg.ttl", "turtle")
save(ontology, ROOT / "Ontology" / "civicpath_ontology.owl", "xml")
save(kg, OUT / "civicpath_kg.owl", "xml")

print(f"T-Box (ontology) triples : {len(ontology)}")
print(f"A-Box (instance) triples : {len(g)}")
print(f"Total triples            : {len(kg)}")
print()
print("Instances per class (as stated in the data):")
counts = {}
for _, _, cls in g.triples((None, RDF.type, None)):
    counts[cls] = counts.get(cls, 0) + 1
for cls, n in sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0]))):
    print(f"  {kg.namespace_manager.normalizeUri(cls):32s} {n}")
