import argparse
from collections import defaultdict

from Multi_Hop_Reasoning.graphdb import select

CP = "http://example.org/civicpath/ontology#"
RES = "http://example.org/civicpath/resource/"
SHORT = {CP: "cp:", RES + "service/": "svc:", RES + "document/": "doc:", RES + "authority/": "auth:",
         RES + "office/": "off:", RES + "area/": "area:", RES + "citizen/": "ctz:", RES + "source/": "src:"}

REQUIRES = CP + "requiresDocument"
IF_APPLICABLE = CP + "requiresIfApplicable"
ISSUED_BY = CP + "issuedBy"
PREREQUISITE = CP + "hasPrerequisiteService"
COUNTS_AS = CP + "countsAs"
HOLDS = CP + "holdsDocument"
PROVIDED_BY = CP + "providedBy"
PART_OF = CP + "partOf"

LINKS = ["requiresDocument", "requiresIfApplicable", "issuedBy", "hasPrerequisiteService", "countsAs", "renews",
         "providedBy", "partOf", "availableAt", "operatedBy", "locatedIn", "livesIn", "holdsDocument", "wantsService"]
VALUES = ["minimumAge", "maximumAge", "requiresIslamabadAddress", "waitingPeriodDays", "age", "cnicShowsIslamabadAddress"]


def short(iri):
    for long, prefix in SHORT.items():
        if iri.startswith(long):
            return prefix + iri[len(long):]
    return iri


class Reasoner:
    def __init__(self):
        self.out = defaultdict(list)
        self.label = {}
        self.kind = {}
        self.value = defaultdict(dict)
        links = " ".join("cp:" + name for name in LINKS)
        for row in select(f"SELECT ?s ?p ?o WHERE {{ VALUES ?p {{ {links} }} ?s ?p ?o }}", infer=False):
            self.out[row["s"]].append((row["p"], row["o"]))
        for row in select("SELECT ?x ?label WHERE { ?x rdfs:label ?label }", infer=False):
            self.label[row["x"]] = row["label"]
        for row in select("SELECT ?x ?type WHERE { ?x a ?type . FILTER(STRSTARTS(STR(?type), STR(cp:))) }", infer=False):
            self.kind[row["x"]] = row["type"].replace(CP, "")
        values = " ".join("cp:" + name for name in VALUES)
        for row in select(f"SELECT ?s ?p ?v WHERE {{ VALUES ?p {{ {values} }} ?s ?p ?v }}", infer=False):
            self.value[row["s"]][row["p"].replace(CP, "")] = row["v"]

    def name(self, iri):
        return self.label.get(iri, short(iri))

    def find(self, name):
        for long, prefix in SHORT.items():
            if name.startswith(prefix) and long + name[len(prefix):] in self.label:
                return long + name[len(prefix):]
        for folder in ["service", "citizen", "authority", "office", "area", "document", "source"]:
            if f"{RES}{folder}/{name}" in self.label:
                return f"{RES}{folder}/{name}"
        raise SystemExit(f"Unknown entity: {name}")

    def hops(self, path):
        return sum(1 for _, p, _ in path if p in (ISSUED_BY, PREREQUISITE, PROVIDED_BY))

    def services(self):
        return sorted(iri for iri in self.label if iri.startswith(RES + "service/"))

    def steps(self, service):
        found = []
        for p, o in self.out[service]:
            if p == REQUIRES:
                for q, issuer in self.out[o]:
                    if q == ISSUED_BY:
                        found.append([(service, p, o), (o, q, issuer)])
            if p == PREREQUISITE:
                found.append([(service, p, o)])
        return found

    def prerequisites(self, service):
        found = defaultdict(list)
        stack = [(service, [], {service})]
        while stack:
            current, path, seen = stack.pop()
            for step in self.steps(current):
                target = step[-1][2]
                if target not in seen:
                    found[target].append(path + step)
                    stack.append((target, path + step, seen | {target}))
        for paths in found.values():
            paths.sort(key=len)
        return dict(found)

    def in_order(self, service):
        found = self.prerequisites(service)
        return sorted(found, key=lambda target: (len(self.prerequisites(target)), self.name(target)))

    def dependents(self, target):
        found = {}
        for service in self.services():
            paths = self.prerequisites(service).get(target)
            if paths:
                found[service] = paths
        return found

    def counts_as(self, document):
        found = {}
        stack = [(document, [])]
        while stack:
            current, path = stack.pop()
            for p, o in self.out[current]:
                if p == COUNTS_AS and o not in found:
                    found[o] = path + [(current, p, o)]
                    stack.append((o, found[o]))
        return found

    def members(self, group):
        return {document: path for document in self.label
                for target, path in self.counts_as(document).items() if target == group}

    def parts(self, authority):
        found = {authority}
        changed = True
        while changed:
            changed = False
            for s, edges in self.out.items():
                for p, o in edges:
                    if p == PART_OF and o in found and s not in found:
                        found.add(s)
                        changed = True
        return found

    def authority_services(self, authority):
        parts = self.parts(authority)
        provided = {}
        for service in self.services():
            for p, o in self.out[service]:
                if p == PROVIDED_BY and o in parts:
                    provided[service] = [(service, p, o)]
        involved = {}
        for service in self.services():
            if service not in provided:
                routes = [path + provided[target] for target, paths in self.prerequisites(service).items()
                          if target in provided for path in paths]
                routes += self.group_routes(service, provided)
                if routes:
                    involved[service] = sorted(routes, key=len)
        return provided, involved

    def group_routes(self, service, provided):
        routes = []
        for p, group in self.out[service]:
            if p == REQUIRES and self.kind.get(group) == "DocumentGroup":
                for member, path in self.members(group).items():
                    for q, issuer in self.out[member]:
                        if q == ISSUED_BY and issuer in provided:
                            routes.append([(service, p, group)] + list(reversed(path)) + [(member, q, issuer)] + provided[issuer])
        return routes

    def add_holding(self, held, document, evidence):
        held.setdefault(document, evidence)
        for group, path in self.counts_as(document).items():
            held.setdefault(group, evidence + path)

    def rule_problems(self, citizen, service):
        problems = []
        age = self.value[citizen].get("age")
        rules = self.value[service]
        if age and "minimumAge" in rules and int(age) < int(rules["minimumAge"]):
            problems.append(f"{self.name(service)} needs age {rules['minimumAge']} or more, but the citizen is {age}")
        if age and "maximumAge" in rules and int(age) > int(rules["maximumAge"]):
            problems.append(f"{self.name(service)} is only for age {rules['maximumAge']} or less, but the citizen is {age}")
        if rules.get("requiresIslamabadAddress") == "true" and self.value[citizen].get("cnicShowsIslamabadAddress") != "true":
            problems.append(f"{self.name(service)} needs a CNIC that shows an Islamabad address, and the citizen's record does not show one")
        return problems

    def plan(self, citizen, goal):
        held = {}
        for p, document in self.out[citizen]:
            if p == HOLDS:
                self.add_holding(held, document, [(citizen, p, document)])
        steps = []
        self.plan_service(citizen, goal, held, steps, [])
        return steps

    def plan_service(self, citizen, service, held, steps, reason):
        if any(step["service"] == service for step in steps):
            return
        step = {"service": service, "reason": reason, "bring": [], "obtain": [], "missing": [], "conditional": [],
                "notes": [], "problems": self.rule_problems(citizen, service)}
        required = [o for p, o in self.out[service] if p == REQUIRES]
        required.sort(key=lambda document: self.kind.get(document) == "DocumentGroup")
        for document in required:
            if document in held:
                step["bring"].append((document, held[document]))
                continue
            issuers = [o for p, o in self.out[document] if p == ISSUED_BY]
            if issuers:
                route = reason + [(service, REQUIRES, document), (document, ISSUED_BY, issuers[0])]
                self.plan_service(citizen, issuers[0], held, steps, route)
                self.add_holding(held, document, route)
                step["obtain"].append((document, issuers[0]))
            else:
                step["missing"].append(document)
        step["conditional"] = [o for p, o in self.out[service] if p == IF_APPLICABLE]
        for p, o in self.out[service]:
            if p == PREREQUISITE:
                step["notes"].append(f"the official page says {self.name(o)} must be done first")
        if "waitingPeriodDays" in self.value[service]:
            step["notes"].append(f"apply at least {self.value[service]['waitingPeriodDays']} days after the prerequisite")
        earlier = {s["service"]: s for s in steps}
        blocked_by = [issuer for _, issuer in step["obtain"] if not earlier[issuer]["ok"]]
        step["ok"] = not step["missing"] and not step["problems"] and not blocked_by
        steps.append(step)

    def connect(self, start, goal, max_hops=6, limit=5):
        links = defaultdict(list)
        for s, edges in self.out.items():
            for p, o in edges:
                links[s].append(((s, p, o), o))
                links[o].append(((s, p, o), s))
        found, queue, depth = [], [(start, [], {start})], {start: 0}
        while queue:
            node, path, seen = queue.pop(0)
            if found and len(path) >= len(found[0]):
                break
            if len(path) >= max_hops:
                continue
            for triple, neighbour in links[node]:
                if neighbour in seen or (self.kind.get(neighbour) == "City" and neighbour != goal):
                    continue
                if neighbour == goal:
                    found.append(path + [triple])
                elif depth.get(neighbour, len(path) + 1) >= len(path) + 1:
                    depth[neighbour] = len(path) + 1
                    queue.append((neighbour, path + [triple], seen | {neighbour}))
        return found[:limit]

    def describe(self, path, start=None):
        current = start or path[0][0]
        text = self.name(current)
        for s, p, o in path:
            if s == current:
                text += f" --{self.name(p)}--> {self.name(o)}"
                current = o
            else:
                text += f" <--{self.name(p)}-- {self.name(s)}"
                current = s
        return text

    def report(self, task, entities):
        lines = []
        if task == "prerequisites":
            service = entities[0]
            found = self.prerequisites(service)
            order = self.in_order(service)
            lines.append(f"Services to complete before {self.name(service)}: {len(order)}")
            for number, target in enumerate(order, 1):
                lines.append(f"{number}. {self.name(target)}")
                lines.append(f"   path ({len(found[target][0])} explicit facts): {self.describe(found[target][0])}")
                lines.append(f"   inferred: {short(service)} cp:dependsOn {short(target)}")
        if task == "dependents":
            target = entities[0]
            found = self.dependents(target)
            lines.append(f"Services that need {self.name(target)} first, directly or through other services: {len(found)}")
            for service, paths in sorted(found.items(), key=lambda item: (len(item[1][0]), self.name(item[0]))):
                lines.append(f"- {self.name(service)} ({self.hops(paths[0])} service hop(s) away)")
                lines.append(f"   path: {self.describe(paths[0])}")
        if task == "plan":
            citizen, goal = entities
            steps = self.plan(citizen, goal)
            lines.append(f"Plan for {self.name(citizen)} to get {self.name(goal)}")
            for number, step in enumerate(steps, 1):
                lines.append(f"Step {number}: {self.name(step['service'])}" + (" (goal)" if step["service"] == goal else ""))
                if step["reason"]:
                    lines.append(f"   why: {self.describe(step['reason'])}")
                for document, evidence in step["bring"]:
                    lines.append(f"   has: {self.name(document)}  [{self.describe(evidence)}]")
                for document, issuer in step["obtain"]:
                    lines.append(f"   gets in an earlier step: {self.name(document)} (from {self.name(issuer)})")
                for document in step["missing"]:
                    options = self.members(document) if self.kind.get(document) == "DocumentGroup" else {}
                    extra = f" (any one of: {', '.join(sorted(self.name(d) for d in options))})" if options else ""
                    lines.append(f"   missing: {self.name(document)}{extra}; no service in the graph issues it")
                for document in step["conditional"]:
                    lines.append(f"   only if applicable: {self.name(document)}")
                for note in step["notes"]:
                    lines.append(f"   note: {note}")
                for problem in step["problems"]:
                    lines.append(f"   problem: {problem}")
            ready = len(steps) == 1 and steps[0]["ok"]
            possible = all(step["ok"] for step in steps)
            if ready:
                lines.append("Result: the citizen can apply now.")
            elif possible:
                lines.append(f"Result: possible after {len(steps) - 1} earlier step(s).")
            else:
                lines.append("Result: not possible yet; see the missing documents and problems above.")
        if task == "connect":
            start, goal = entities
            paths = self.connect(start, goal)
            lines.append(f"Shortest connections between {self.name(start)} and {self.name(goal)}: {len(paths)}")
            for path in paths:
                lines.append(f"- ({len(path)} hops) {self.describe(path, start)}")
        if task == "authority":
            authority = entities[0]
            provided, involved = self.authority_services(authority)
            lines.append(f"{self.name(authority)} provides {len(provided)} service(s):")
            for service, path in sorted(provided.items(), key=lambda item: self.name(item[0])):
                lines.append(f"- {self.name(service)}  [{self.describe(path)}]")
            lines.append(f"{len(involved)} more service(s) need a document from one of these, directly or indirectly:")
            for service, paths in sorted(involved.items(), key=lambda item: (len(item[1][0]), self.name(item[0]))):
                lines.append(f"- {self.name(service)}  [{self.describe(paths[0])}]")
        return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Multi-hop reasoning over the CivicPath-ISB knowledge graph")
    parser.add_argument("task", choices=["prerequisites", "dependents", "plan", "connect", "authority"])
    parser.add_argument("entities", nargs="+", help="local names such as IDP, C01, NADRA or LearnerPermit")
    args = parser.parse_args()
    reasoner = Reasoner()
    print(reasoner.report(args.task, [reasoner.find(name) for name in args.entities]))


if __name__ == "__main__":
    main()
