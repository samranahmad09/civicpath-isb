import math
import re
from collections import defaultdict

from Multi_Hop_Reasoning.graphdb import select

STOP = set("""a an the of for to in on at by with and or is are am be do does did i my me we our you your it its this that
these those can could should would will how what which where when who whom why much many there any some all get got
need needs needed require requires required apply applying applied make made please tell about from than then into as
if so up out just also more most less one two""".split())
SAME = {"license": "licence", "licenses": "licence", "center": "centre", "centers": "centre", "nic": "cnic"}
GENERIC = {"Service", "Document", "Authority", "ServicePoint", "Place", "Person", "SourcePage", "Office", "Area", "City",
           "Citizen", "IdentityDocument", "SupportingDocument", "DocumentGroup", "Licence", "CivilRecord",
           "ResidenceDocument", "VehicleDocument", "PoliceRecord", "FederalAuthority", "CapitalTerritoryAuthority"}
THRESHOLD = 0.6


def words(text):
    text = text.lower().replace("&", " and ")
    text = re.sub(r"\b([a-z])[- ](\d{1,2})\b", r"\1\2", text)
    found = []
    for token in re.findall(r"24/7|[a-z0-9]+", text):
        token = SAME.get(token, token)
        if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
            token = token[:-1]
        if token not in STOP:
            found.append(token)
    return found


class Linker:
    def __init__(self):
        self.names = defaultdict(set)
        self.kind = {}
        individuals = """SELECT ?x ?name WHERE { { ?x rdfs:label ?name } UNION { ?x skos:altLabel ?name }
          FILTER(STRSTARTS(STR(?x), STR(svc:)) || STRSTARTS(STR(?x), STR(doc:)) || STRSTARTS(STR(?x), STR(auth:))
              || STRSTARTS(STR(?x), STR(off:)) || STRSTARTS(STR(?x), STR(area:)) || STRSTARTS(STR(?x), STR(ctz:)))
          FILTER NOT EXISTS { ?x a cp:City } }"""
        classes = """SELECT ?x ?name WHERE { ?x a owl:Class . { ?x rdfs:label ?name } UNION { ?x skos:altLabel ?name }
          FILTER(STRSTARTS(STR(?x), STR(cp:))) }"""
        for kind, query in [("individual", individuals), ("class", classes)]:
            for row in select(query, infer=False):
                if kind == "class" and row["x"].split("#")[-1] in GENERIC:
                    continue
                self.names[row["x"]].add(row["name"])
                self.kind[row["x"]] = kind
        documents = defaultdict(set)
        for iri, names in self.names.items():
            for name in names:
                for token in set(words(name)):
                    documents[token].add(iri)
        total = len(self.names)
        self.idf = {token: math.log(1 + total / len(iris)) for token, iris in documents.items()}

    def score(self, question_words, name):
        tokens = set(words(name))
        if not tokens:
            return 0.0, set()
        matched = tokens & question_words
        weight = sum(self.idf.get(token, 1.0) for token in tokens)
        return sum(self.idf.get(token, 1.0) for token in matched) / weight, matched

    def phrase(self, question_text, name):
        return f" {' '.join(words(name))} " in f" {' '.join(words(question_text))} "

    def link(self, question, limit=8):
        question_words = set(words(question))
        found = []
        for iri, names in self.names.items():
            if self.kind[iri] == "class":
                names = [name for name in names if self.phrase(question, name)]
                if not names:
                    continue
            best = max((self.score(question_words, name) + (name,) for name in names), key=lambda item: item[0])
            if best[0] >= THRESHOLD:
                found.append({"iri": iri, "kind": self.kind[iri], "score": round(best[0], 2), "matched": best[2],
                              "words": len(best[1])})
        found.sort(key=lambda item: (-item["words"], -item["score"]))
        return found[:limit]
