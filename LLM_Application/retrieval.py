from Multi_Hop_Reasoning.graphdb import run
from Multi_Hop_Reasoning.reasoner import CP, RES

RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
SKIP = {RDFS + "label", "http://www.w3.org/2004/02/skos/core#altLabel", "http://www.w3.org/2002/07/owl#sameAs",
        CP + "localCopy", CP + "sourceKind", CP + "listsDocument", CP + "accessedOn"}
DEFINED = {CP + "CNICDependentService", CP + "DocumentIssuingService", CP + "OnlineService", CP + "FreeService",
           CP + "RoundTheClockServicePoint"}
INCOMING = ["requiresDocument", "requiresIfApplicable", "countsAs", "holdsDocument", "locatedIn", "livesIn"]
OFFICE_DETAILS = {CP + "locatedIn", CP + "openingHours", CP + "open24x7", CP + "address", CP + "documentedIn"}
DEPENDENT_CUES = ["without", "depend", "first getting", "before getting", "which services need", "which services require"]
CATALOG_CUES = ["fee", "cost", "price", "cheap", "expensive", "pay", "rs ", "rupee", "day", "fast", "quick", "time", "long"]
LIST_CUES = ["which services", "all services", "list", "what services", "how many services"]


def rows(query, infer):
    return run(query, infer)["results"]["bindings"]


class Retriever:
    def __init__(self, reasoner):
        self.reasoner = reasoner

    def name(self, iri):
        return {RDF + "type": "is a", RDFS + "comment": "note"}.get(iri) or self.reasoner.name(iri)

    def value(self, binding):
        if binding["type"] == "uri":
            return self.name(binding["value"])
        text = binding["value"]
        if binding.get("datatype", "").endswith("#dateTime"):
            return text[:10]
        return text

    def collect(self, query):
        found = {}
        for infer in (True, False):
            for b in rows(query, infer):
                if b["s"]["type"] == "bnode" or b["o"]["type"] == "bnode":
                    continue
                key = (b["s"]["value"], b["p"]["value"], b["o"]["value"])
                if infer:
                    found[key] = {"s": key[0], "p": key[1], "o": key[2], "text": self.text(b), "status": "inferred"}
                elif key in found:
                    found[key]["status"] = "explicit"
        return found

    def text(self, b):
        return f"{self.name(b['s']['value'])} | {self.name(b['p']['value'])} | {self.value(b['o'])}"

    def keep(self, fact):
        if fact["p"] in SKIP or self.reasoner.kind.get(fact["o"]) == "City":
            return False
        if fact["p"] == RDF + "type":
            return fact["o"].startswith(CP) and (fact["status"] == "explicit" or fact["o"] in DEFINED)
        return True

    def outgoing(self, subjects, predicates=None):
        values = " ".join(f"<{s}>" for s in subjects)
        found = self.collect(f"SELECT ?s ?p ?o WHERE {{ VALUES ?s {{ {values} }} ?s ?p ?o }}")
        return [f for f in found.values() if self.keep(f) and (predicates is None or f["p"] in predicates)]

    def incoming(self, objects):
        values = " ".join(f"<{o}>" for o in objects)
        predicates = " ".join("cp:" + p for p in INCOMING)
        found = self.collect(f"SELECT ?s ?p ?o WHERE {{ VALUES ?o {{ {values} }} VALUES ?p {{ {predicates} }} ?s ?p ?o }}")
        return [f for f in found.values() if self.keep(f)]

    def members(self, cls):
        found = self.collect(f"SELECT ?s ?p ?o WHERE {{ VALUES ?p {{ rdf:type }} VALUES ?o {{ <{cls}> }} ?s ?p ?o }}")
        return [f for f in found.values() if f["s"].startswith(RES)]

    def notes(self, services):
        values = " ".join(f"<{s}>" for s in services)
        query = f"""SELECT ?s ?p ?o ?note WHERE {{ VALUES ?s {{ {values} }}
          ?axiom owl:annotatedSource ?s ; owl:annotatedProperty ?p ; owl:annotatedTarget ?o ; rdfs:comment ?note }}"""
        return [{"s": b["s"]["value"], "p": b["p"]["value"], "o": b["o"]["value"], "status": "explicit (annotation)",
                 "text": f"{self.name(b['s']['value'])} | {self.name(b['p']['value'])} | {self.name(b['o']['value'])} | "
                         f"wording on the official page: \"{b['note']['value']}\""} for b in rows(query, False)]

    def catalog(self):
        services = self.reasoner.services()
        return self.outgoing(services, {CP + "normalFeePKR", CP + "processingDays"})

    def eligibility(self, citizen):
        ready, blocked = [], []
        for service in self.reasoner.services():
            steps = self.reasoner.plan(citizen, service)
            if len(steps) == 1 and steps[0]["ok"]:
                ready.append(self.name(service))
            else:
                last = steps[-1]
                reasons = [f"missing {self.name(d)}" for d in last["missing"]]
                reasons += [f"needs {self.name(d)} first" for d, _ in last["obtain"]]
                reasons += last["problems"]
                blocked.append(f"{self.name(service)} ({'; '.join(reasons)})")
        return (f"Closed-world eligibility check for {self.name(citizen)} over all {len(ready) + len(blocked)} services "
                f"(documents held, countsAs, age and Islamabad-address rules).\nCan apply now: {', '.join(ready) or 'none'}.\n"
                f"Cannot apply now: {'; '.join(blocked)}.")

    def retrieve(self, question, entities):
        lower = question.lower()
        individuals = [e["iri"] for e in entities if e["kind"] == "individual"]
        classes = [e["iri"] for e in entities if e["kind"] == "class"]
        services = [i for i in individuals if i.startswith(RES + "service/")]
        documents = [i for i in individuals if i.startswith(RES + "document/")]
        citizens = [i for i in individuals if i.startswith(RES + "citizen/")]
        authorities = [i for i in individuals if i.startswith(RES + "authority/")]
        others = [i for i in individuals if i not in services + documents + citizens]
        if citizens:
            documents = []
        facts, paths = [], []

        def add(found):
            for fact in found:
                if all(fact["text"] != f["text"] for f in facts):
                    facts.append(fact)

        def add_path(title, text, status):
            paths.append({"title": title, "text": text, "status": status})

        for document in documents:
            issuers = [o for p, o in self.reasoner.out[document] if p == CP + "issuedBy"]
            if issuers and issuers[0] not in services:
                services.append(issuers[0])
        if services:
            add(self.outgoing(services))
            add(self.notes(services))
            required = [f["o"] for f in facts if f["p"] in (CP + "requiresDocument", CP + "requiresIfApplicable")]
            if required:
                add(self.outgoing(required, {CP + "issuedBy"}))
                groups = [d for d in required if self.reasoner.kind.get(d) == "DocumentGroup"]
                if groups:
                    add(self.incoming(groups))
            offices = sorted({f["o"] for f in facts if f["p"] == CP + "availableAt"})
            if offices:
                add(self.outgoing(offices, OFFICE_DETAILS))
        if documents:
            add(self.outgoing(documents))
            add(self.incoming(documents))
        if citizens:
            add(self.outgoing(citizens))
        if others:
            add(self.outgoing(others))
            add(self.incoming(others))
        for cls in classes:
            found = self.members(cls)
            add(found)
            points = [f["s"] for f in found if f["s"].startswith(RES + "office/")]
            if points:
                add(self.outgoing(points, {CP + "locatedIn", CP + "open24x7"}))
        pages = sorted({f["o"] for f in facts if f["p"] == CP + "documentedIn"})
        if pages:
            add(self.outgoing(pages, {CP + "url"}))
        if not entities and (any(c in lower for c in CATALOG_CUES) or any(c in lower for c in LIST_CUES)):
            add(self.catalog())

        for citizen in citizens:
            goals = services or [o for p, o in self.reasoner.out[citizen] if p == CP + "wantsService"]
            if not services:
                add_path(f"Eligibility of {self.name(citizen)}", self.eligibility(citizen), "inferred (closed-world rule)")
            for goal in goals:
                add_path(f"Plan for {self.name(citizen)} to get {self.name(goal)}",
                         self.reasoner.report("plan", [citizen, goal]), "inferred (multi-hop plan over explicit facts)")
        if not citizens:
            for service in services[:4]:
                found = self.reasoner.prerequisites(service)
                for target in self.reasoner.in_order(service):
                    earlier = sorted(self.name(s) for s in self.reasoner.prerequisites(target))
                    order = f"needs {len(earlier)} earlier service(s) first: {', '.join(earlier)}" if earlier else "needs no earlier service"
                    add_path(f"{self.name(service)} depends on {self.name(target)}",
                             f"Conclusion: {self.name(service)} depends on {self.name(target)} (cp:dependsOn, inferred). "
                             f"Order: {self.name(target)} {order}. "
                             f"Path of stored facts: {self.reasoner.describe(found[target][0])}",
                             "inferred conclusion, explicit steps")
        if any(c in lower for c in DEPENDENT_CUES):
            for service in services[:2]:
                add_path(f"Services that need {self.name(service)} first", self.reasoner.report("dependents", [service]),
                         "inferred (multi-hop reverse traversal)")
        for authority in authorities:
            add_path(f"Services that involve {self.name(authority)}", self.reasoner.report("authority", [authority]),
                     "inferred (multi-hop traversal)")
        if len(individuals) >= 2 and any(c in lower for c in ["between", "related", "connect", "link"]):
            add_path(f"Connections between {self.name(individuals[0])} and {self.name(individuals[1])}",
                     self.reasoner.report("connect", individuals[:2]), "explicit steps (shortest paths)")

        facts = facts[:180]
        for number, fact in enumerate(facts, 1):
            fact["id"] = f"F{number}"
        for number, path in enumerate(paths, 1):
            path["id"] = f"P{number}"
        return facts, paths


def context(facts, paths):
    lines = ["Facts:"]
    lines += [f"[{f['id']}] ({f['status']}) {f['text']}" for f in facts]
    if paths:
        lines.append("")
        lines.append("Reasoning results:")
        for path in paths:
            lines.append(f"[{path['id']}] ({path['status']}) {path['title']}")
            lines += ["    " + line for line in path["text"].splitlines()]
    return "\n".join(lines)
