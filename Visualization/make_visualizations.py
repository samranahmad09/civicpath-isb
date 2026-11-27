import sys
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch
from matplotlib.lines import Line2D
import requests
from rdflib import Graph, Namespace, RDF, RDFS, OWL

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "Visualization"
KG = ROOT / "RDF_Knowledge_Graph" / "civicpath_kg.ttl"
ENDPOINT = "http://localhost:7200/repositories/civicpath-isb"

BASE = "http://example.org/civicpath/"
CP = Namespace(BASE + "ontology#")
SVC = Namespace(BASE + "resource/service/")
DOC = Namespace(BASE + "resource/document/")
AUTH = Namespace(BASE + "resource/authority/")

BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#8a8984", "#e4e3df", "#fcfcfb"

SHORT = {
    "BirthRegistration": "Birth registration", "DeathRegistration": "Death registration",
    "MarriageRegistration": "Marriage registration", "DivorceRegistration": "Divorce registration",
    "CNIC_New": "New CNIC", "CNIC_Renewal": "CNIC renewal", "CRC_Registration": "CRC (B-Form)",
    "JuvenileCard": "Juvenile Card", "FRC": "FRC",
    "Passport_Adult": "Passport (adult)", "Passport_Minor10to17": "Passport (age 10-17)",
    "Passport_MinorUnder10": "Passport (under 10)", "Passport_LostReissue": "Passport re-issue (lost)",
    "Domicile": "Domicile", "IDP": "Intl. Driving Permit", "VehicleRegistration": "Vehicle registration",
    "VehicleTransfer": "Vehicle transfer", "LearnerPermit": "Learner permit", "DrivingLicence": "Driving licence",
    "DrivingLicenceRenewal": "Licence renewal", "DrivingLicenceDuplicate": "Duplicate licence",
    "CharacterCertificate": "Character certificate", "GeneralPoliceVerification": "Police verification",
    "TenantRegistration": "Tenant registration", "ServantRegistration": "Servant registration",
    "LostReport": "Lost report",
}

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "text.color": INK,
                     "axes.edgecolor": GRID, "figure.facecolor": SURFACE, "savefig.facecolor": SURFACE})

g = Graph()
g.parse(KG, format="turtle")


def local(uri):
    return str(uri).rsplit("/", 1)[-1].rsplit("#", 1)[-1]


def box(ax, x, y, text, color, width=1.55, height=0.42, fill=True, fontsize=8):
    ax.add_patch(FancyBboxPatch((x - width / 2, y - height / 2), width, height,
                                boxstyle="round,pad=0.02,rounding_size=0.08",
                                facecolor=color if fill else SURFACE, edgecolor=color, linewidth=1.4, zorder=3))
    ax.text(x, y, text, ha="center", va="center", fontsize=fontsize,
            color="white" if fill else INK, zorder=4, fontweight="bold" if fill else "normal")


def arrow(ax, start, end, color=INK2, style="-", width=1.1, rad=0.0):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=10, color=color,
                                 linewidth=width, linestyle=style, connectionstyle=f"arc3,rad={rad}",
                                 shrinkA=2, shrinkB=2, zorder=2))


def top_authority(service):
    a = g.value(service, CP.providedBy)
    while g.value(a, CP.partOf) is not None:
        a = g.value(a, CP.partOf)
    return a


services = sorted(set(g.subjects(CP.providedBy, None)), key=local)
edges = set()
for s in services:
    for d in g.objects(s, CP.requiresDocument):
        issuer = g.value(d, CP.issuedBy)
        if issuer is not None:
            edges.add((issuer, s, local(d)))
    for p in g.objects(s, CP.hasPrerequisiteService):
        edges.add((p, s, "stated prerequisite"))

depth = {}


def get_depth(s):
    if s not in depth:
        preds = [a for a, b, _ in edges if b == s]
        depth[s] = 0 if not preds else 1 + max(get_depth(p) for p in preds)
    return depth[s]


for s in services:
    get_depth(s)

lanes = [AUTH.NADRA, AUTH.DGIP, AUTH.ICTAdministration, AUTH.IslamabadPolice]
lane_names = {AUTH.NADRA: "NADRA", AUTH.DGIP: "DGI&P\n(passports)", AUTH.ICTAdministration: "ICT Administration\n(incl. Excise, Local Govt,\nDC Office)", AUTH.IslamabadPolice: "Islamabad Police\n(incl. Traffic Police)"}
fig, ax = plt.subplots(figsize=(15, 10.5))
positions = {}
lane_top = 0.0
lane_bounds = {}
for lane in lanes:
    members = [s for s in services if top_authority(s) == lane]
    columns = {}
    for s in members:
        columns.setdefault(depth[s], []).append(s)
    rows = max(len(v) for v in columns.values())
    height = rows * 0.62 + 0.5
    lane_bounds[lane] = (lane_top - height, lane_top)
    for d, items in columns.items():
        for i, s in enumerate(sorted(items, key=lambda x: SHORT[local(x)])):
            positions[s] = (d * 2.6 + 2.2, lane_top - 0.55 - i * 0.62)
    lane_top -= height + 0.25
for lane, (y0, y1) in lane_bounds.items():
    ax.add_patch(FancyBboxPatch((-0.2, y0), 13.9, y1 - y0, boxstyle="round,pad=0,rounding_size=0.12",
                                facecolor="#f3f2ee", edgecolor=GRID, linewidth=1, zorder=0))
    ax.text(0.0, (y0 + y1) / 2, lane_names[lane], ha="left", va="center", fontsize=9, color=INK2, fontweight="bold")
for a, b, label in edges:
    (x0, y0), (x1, y1) = positions[a], positions[b]
    arrow(ax, (x0 + 0.78, y0), (x1 - 0.78, y1), color=MUTED, width=0.9, rad=0.06 if abs(y1 - y0) > 0.01 else 0.0)
for s, (x, y) in positions.items():
    deps = any(b == s for _, b, _ in edges) or any(a == s for a, _, _ in edges)
    box(ax, x, y, SHORT[local(s)], BLUE, fill=deps)
for d in range(0, max(depth.values()) + 1):
    ax.text(d * 2.6 + 2.2, 0.35, "no prerequisites" if d == 0 else f"{d} step{'s' if d > 1 else ''} deep", ha="center", fontsize=8.5, color=INK2)
ax.set_xlim(-0.3, 13.8)
ax.set_ylim(lane_top - 0.1, 0.7)
ax.axis("off")
ax.set_title("Service dependency network: an arrow A → B means service B requires a document that service A issues",
             loc="left", fontsize=11, color=INK, pad=12)
ax.legend(handles=[Patch(facecolor=BLUE, edgecolor=BLUE, label="service with a prerequisite or a dependant"),
                   Patch(facecolor=SURFACE, edgecolor=BLUE, label="service with no stored dependency"),
                   Line2D([0], [0], color=MUTED, lw=1, marker=">", label="dependency (from requiresDocument + issuedBy)")],
          loc="lower right", frameon=False, fontsize=8.5)
fig.tight_layout()
fig.savefig(OUT / "fig1_service_dependency_network.png", dpi=200)
plt.close(fig)

chain = {SVC.IDP}
frontier = [SVC.IDP]
while frontier:
    s = frontier.pop()
    for a, b, _ in edges:
        if b == s and a not in chain:
            chain.add(a)
            frontier.append(a)
DOC_SHORT = {"BirthCertificate": "Birth certificate", "CNIC": "CNIC", "LearnerPermit": "Learner permit",
             "Passport": "Passport", "DrivingLicence": "Driving licence"}
fig, ax = plt.subplots(figsize=(15, 6.6))
col_items = {}
for s in chain:
    col_items.setdefault(depth[s], []).append(s)
pos2 = {}
for d, items in col_items.items():
    for i, s in enumerate(sorted(items, key=local)):
        pos2[s] = (d * 3.3, i * 2.9)
also = {s: [] for s in chain}
for a, b, label in edges:
    if a in chain and b in chain:
        (x0, y0), (x1, y1) = pos2[a], pos2[b]
        if depth[b] - depth[a] > 1 and abs(y1 - y0) < 0.01:
            also[b].append(f"{DOC_SHORT.get(label, label)} (from {SHORT[local(a)]})")
            continue
        end = (x1 - 0.55, y1 + 0.27) if y0 > y1 + 0.01 else (x1 - 0.97, y1)
        arrow(ax, (x0 + 0.97, y0), end, color=INK2, width=1.2)
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        ax.text(mx, my + 0.12, DOC_SHORT.get(label, label), ha="center", va="bottom", fontsize=8, color=INK,
                bbox=dict(boxstyle="round,pad=0.25", facecolor=SURFACE, edgecolor=AQUA, linewidth=1.2), zorder=5)
for s, (x, y) in pos2.items():
    box(ax, x, y, SHORT[local(s)], ORANGE if s == SVC.IDP else BLUE, width=1.9, height=0.5, fontsize=8.5)
    points = sorted(str(g.value(o, RDFS.label)) for o in g.objects(s, CP.availableAt))
    fee = g.value(s, CP.normalFeePKR)
    days = g.value(s, CP.processingDays)
    lines = [f"Rs {int(fee):,}" if fee is not None else "fee not published"]
    if days is not None:
        lines[0] += f", {int(days)} days"
    lines += [p if len(p) < 46 else p[:44] + "..." for p in points[:3]]
    extra = [str(g.value(d, RDFS.label)).split(" (")[0] for d in g.objects(s, CP.requiresDocument) if g.value(d, CP.issuedBy) is None]
    needs = also[s] + sorted(extra)
    if needs:
        lines.append("")
        lines.append(textwrap.fill("also needs: " + "; ".join(needs), 34))
    ax.text(x, y - 0.4, "\n".join(lines), ha="center", va="top", fontsize=7, color=INK2, linespacing=1.3)
ax.set_xlim(-1.4, max(x for x, _ in pos2.values()) + 1.4)
ax.set_ylim(-2.2, max(y for _, y in pos2.values()) + 0.8)
ax.axis("off")
ax.set_title("What must come before an International Driving Permit (each arrow is labelled with the document that links the two services)",
             loc="left", fontsize=11, pad=10)
ax.legend(handles=[Patch(facecolor=BLUE, label="prerequisite service"), Patch(facecolor=ORANGE, label="target service"),
                   Patch(facecolor=SURFACE, edgecolor=AQUA, label="document issued by one service and required by the next")],
          loc="upper left", frameon=False, fontsize=8.5)
fig.tight_layout()
fig.savefig(OUT / "fig2_idp_requirement_chain.png", dpi=200)
plt.close(fig)

named = [c for c in g.subjects(RDF.type, OWL.Class) if str(c).startswith(str(CP))]
defined = sorted([c for c in named if (c, OWL.equivalentClass, None) in g], key=local)
asserted = [c for c in named if c not in defined]
children = {}
roots = []
for c in asserted:
    parents = [p for p in g.objects(c, RDFS.subClassOf) if p in asserted]
    if parents:
        children.setdefault(parents[0], []).append(c)
    else:
        roots.append(c)
order = ["Service", "Document", "ServicePoint", "Authority", "Place", "Person", "SourcePage"]
roots.sort(key=lambda c: order.index(local(c)) if local(c) in order else 99)
pos3 = {}
cursor = [0]


def place(c, level):
    kids = sorted(children.get(c, []), key=local)
    for k in kids:
        place(k, level + 1)
    if kids:
        y = sum(pos3[k][1] for k in kids) / len(kids)
    else:
        y = -cursor[0]
        cursor[0] += 1
    pos3[c] = (level, y)


for r in roots:
    place(r, 0)
    cursor[0] += 0.6
fig, ax = plt.subplots(figsize=(13, 11))
for parent, kids in children.items():
    for k in kids:
        (x0, y0), (x1, y1) = pos3[parent], pos3[k]
        ax.plot([x0, x0 + 0.5, x0 + 0.5, x1], [y0, y0, y1, y1], color=MUTED, lw=0.9, zorder=1)
for c, (x, y) in pos3.items():
    ax.scatter([x], [y], s=46, color=BLUE, zorder=3, edgecolors=SURFACE, linewidths=1.5)
    ax.text(x + 0.08, y + 0.18, local(c), fontsize=8.5, color=INK, va="bottom", zorder=4)
labels = {"CNICDependentService": "Service ⊓ ∃ dependsOn.{New CNIC}", "DocumentIssuingService": "Service ⊓ ∃ issues.Document",
          "FreeService": "Service ⊓ ∃ normalFeePKR.{0}", "OnlineService": "Service ⊓ ∃ availableAt.OnlinePortal",
          "RoundTheClockServicePoint": "ServicePoint ⊓ ∃ open24x7.{true}"}
top = 0
ax.text(3.3, top + 0.8, "Defined classes (membership is inferred by the reasoner)", fontsize=9.5, color=INK, fontweight="bold")
for i, c in enumerate(defined):
    y = top - i * 1.25
    ax.scatter([3.35], [y], s=46, color=ORANGE, zorder=3, edgecolors=SURFACE, linewidths=1.5)
    ax.text(3.45, y + 0.12, local(c), fontsize=8.5, color=INK, va="bottom")
    ax.text(3.45, y - 0.12, "≡ " + labels.get(local(c), ""), fontsize=7.8, color=INK2, va="top")
ax.text(3.3, top - len(defined) * 1.25 - 0.2,
        "Constraints: AllDisjointClasses(Service, Document, Authority, ServicePoint, Place, Person, SourcePage);\n"
        "FederalAuthority ≠ CapitalTerritoryAuthority; Office ≠ OnlinePortal; City ≠ Area;\n"
        "every Service has exactly 1 providedBy Authority and some documentedIn SourcePage.",
        fontsize=7.8, color=INK2, va="top")
ax.set_xlim(-0.2, 6.6)
ax.set_ylim(-cursor[0] - 0.5, 1.6)
ax.axis("off")
ax.set_title("CivicPath-ISB T-Box: class hierarchy (rdfs:subClassOf) and defined classes", loc="left", fontsize=11, pad=8)
fig.tight_layout()
fig.savefig(OUT / "fig3_ontology_class_hierarchy.png", dpi=200)
plt.close(fig)

stored = {(a, b) for a, b in g.subject_objects(CP.countsAs)}
closure = set(stored)
changed = True
while changed:
    changed = False
    for a, b in list(closure):
        for c, d in list(closure):
            if b == c and (a, d) not in closure:
                closure.add((a, d))
                changed = True
groups = [(DOC.UtilityBill, "Utility bill\n(any)"),
          (DOC.DomicileResidenceProof, "Domicile:\nproof of residence"),
          (DOC.DomicileUtilityBill, "Domicile:\nutility bill"),
          (DOC.PoliceResidenceProof, "Police:\nresidential proof"),
          (DOC.VehicleRegistrationResidenceProof, "Vehicle registration:\nproof of residence"),
          (DOC.VehicleTransferResidenceProof, "Vehicle transfer:\nproof of residence")]
group_uris = {u for u, _ in groups}
rows = [DOC.UtilityBill] + sorted({a for a, b in closure if b in group_uris and a not in group_uris},
                                  key=lambda d: (0 if (d, DOC.UtilityBill) in stored else 1, str(g.value(d, RDFS.label))))
fig, ax = plt.subplots(figsize=(12, 7.4))
inferred_cells = 0
for i, d in enumerate(rows):
    for j, (grp, _) in enumerate(groups):
        if (d, grp) in stored:
            ax.add_patch(FancyBboxPatch((j - 0.27, -i - 0.27), 0.54, 0.54, boxstyle="round,pad=0,rounding_size=0.08",
                                        facecolor=BLUE, edgecolor=BLUE, zorder=3))
        elif (d, grp) in closure:
            inferred_cells += 1
            ax.add_patch(FancyBboxPatch((j - 0.27, -i - 0.27), 0.54, 0.54, boxstyle="round,pad=0,rounding_size=0.08",
                                        facecolor=SURFACE, edgecolor=ORANGE, linewidth=2.2, hatch="////", zorder=3))
for i in range(len(rows)):
    ax.axhline(-i, color=GRID, linewidth=0.8, zorder=1)
for j in range(len(groups)):
    ax.axvline(j, color=GRID, linewidth=0.8, zorder=1)
ax.set_yticks([-i for i in range(len(rows))])
ax.set_yticklabels(["Utility bill (the group itself)" if d == DOC.UtilityBill else str(g.value(d, RDFS.label)).split(" (")[0]
                    for d in rows], fontsize=8.5)
ax.set_xticks(range(len(groups)))
ax.set_xticklabels([name for _, name in groups], fontsize=8.2)
ax.xaxis.tick_top()
ax.set_xlim(-0.6, len(groups) - 0.4)
ax.set_ylim(-len(rows) + 0.4, 0.6)
for side in ("top", "right", "left", "bottom"):
    ax.spines[side].set_visible(False)
ax.tick_params(length=0)
fig.suptitle("Where each document is accepted as proof of residence (cp:countsAs)", x=0.01, ha="left", fontsize=11.5, y=0.985)
fig.text(0.01, 0.945, f"Blue = stored fact. Hatched orange = inferred by transitivity, e.g. Electricity bill → Utility bill → Vehicle registration "
         f"({inferred_cells} cells, none of them stored).", ha="left", fontsize=9, color=INK2)
ax.legend(handles=[Patch(facecolor=BLUE, edgecolor=BLUE, label="stored countsAs fact"),
                   Patch(facecolor=SURFACE, edgecolor=ORANGE, hatch="////", label="inferred: document → Utility bill → group")],
          loc="lower right", bbox_to_anchor=(1.0, -0.12), frameon=False, fontsize=8.5, ncol=2)
fig.tight_layout(rect=(0, 0, 1, 0.93))
fig.savefig(OUT / "fig4_counts_as_matrix.png", dpi=200)
plt.close(fig)

query = """SELECT ?p (COUNT(*) AS ?n) FROM <http://www.ontotext.com/%s> WHERE { ?s ?p ?o } GROUP BY ?p"""
try:
    counts = {}
    for graph in ("explicit", "implicit"):
        r = requests.post(ENDPOINT, data={"query": query % graph}, headers={"Accept": "application/sparql-results+json"}, timeout=30)
        r.raise_for_status()
        for b in r.json()["results"]["bindings"]:
            counts.setdefault(b["p"]["value"], {"explicit": 0, "implicit": 0})[graph] = int(b["n"]["value"])
except requests.RequestException as exc:
    print("GraphDB is not reachable, figure 5 skipped:", exc)
    sys.exit(0)
object_props = {str(p) for p in g.subjects(RDF.type, OWL.ObjectProperty)}
domain = {k: v for k, v in counts.items() if k in object_props}
top_items = sorted(domain.items(), key=lambda kv: (kv[1]["implicit"], kv[1]["explicit"]))
types = counts.get(str(RDF.type), {"explicit": 0, "implicit": 0})
names = ["cp:" + local(k) for k, _ in top_items]
exp = [v["explicit"] for _, v in top_items]
imp = [v["implicit"] for _, v in top_items]
fig, ax = plt.subplots(figsize=(11, 6.6))
y = range(len(names))
ax.barh(y, exp, height=0.62, color=BLUE, edgecolor=SURFACE, linewidth=2, label="explicit (stored in the .ttl)")
ax.barh(y, imp, left=exp, height=0.62, color=ORANGE, edgecolor=SURFACE, linewidth=2, label="inferred by GraphDB (OWL2-RL)")
gap = max(e + m for e, m in zip(exp, imp)) * 0.01
for i, (e, m) in enumerate(zip(exp, imp)):
    ax.text(e + m + gap, i, f"{e} + {m}", va="center", fontsize=8, color=INK2)
ax.set_yticks(list(y))
ax.set_yticklabels(names, fontsize=8.5)
ax.xaxis.grid(True, color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.tick_params(axis="y", length=0)
ax.set_xlabel("statements", color=INK2)
ax.set_title("What the reasoner added, per object property (explicit + inferred statements)\n"
             f"rdf:type is left out of the chart: {types['explicit']:,} stated, {types['implicit']:,} more inferred (class hierarchy and defined classes)",
             loc="left", fontsize=10.5, pad=10)
ax.legend(loc="lower right", frameon=False, fontsize=9)
fig.tight_layout()
fig.savefig(OUT / "fig5_explicit_vs_inferred.png", dpi=200)
plt.close(fig)
print("figures written to", OUT)
