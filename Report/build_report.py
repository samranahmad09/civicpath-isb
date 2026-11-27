import csv
import json
import re
import subprocess
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from rdflib import Graph, Namespace, OWL, RDF, RDFS

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "Results"
QUERIES = ROOT / "SPARQL_Queries"
FIGS = ROOT / "Visualization"
SHOTS = ROOT / "Report" / "screenshots"
REASONING = ROOT / "Multi_Hop_Reasoning" / "results"
EVALUATION = ROOT / "Evaluation"
OUT = ROOT / "Report" / "AI3001_Final_CivicPath-ISB_Report.docx"

REPO_URL = "https://github.com/samranahmad09/civicpath-isb"
VIDEO_URL = "TO FILL: link to the 3-5 minute demonstration video"
MEMBERS = [
    ("Samran Ahmad", "24I-3013", "samranahmad09", "samran", ["Ontology", "Multi_Hop_Reasoning"]),
    ("Syed Saram Mustafa", "24I-0001", "SyedSaramMustafa", "saram", ["Dataset", "RDF_Knowledge_Graph", "Evaluation"]),
    ("Abdul Ghafoor", "24I-0118", "Ags-Ghafoor601", "ghafoor", ["SPARQL_Queries", "Results", "Visualization", "LLM_Application"]),
]

CP = Namespace("http://example.org/civicpath/ontology#")
PREFIXES = [
    ("http://example.org/civicpath/ontology#", "cp:"),
    ("http://example.org/civicpath/resource/service/", "svc:"),
    ("http://example.org/civicpath/resource/document/", "doc:"),
    ("http://example.org/civicpath/resource/authority/", "auth:"),
    ("http://example.org/civicpath/resource/office/", "off:"),
    ("http://example.org/civicpath/resource/area/", "area:"),
    ("http://example.org/civicpath/resource/citizen/", "ctz:"),
    ("http://example.org/civicpath/resource/source/", "src:"),
    ("http://www.w3.org/2001/XMLSchema#", "xsd:"),
    ("http://www.w3.org/2000/01/rdf-schema#", "rdfs:"),
]
DARK = RGBColor(0x1F, 0x3A, 0x5F)
GREY = RGBColor(0x52, 0x51, 0x4E)

ontology = Graph()
ontology.parse(ROOT / "Ontology" / "civicpath_ontology.ttl", format="turtle")
instances = Graph()
instances.parse(ROOT / "RDF_Knowledge_Graph" / "civicpath_instances.ttl", format="turtle")


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def short(value):
    for long, prefix in PREFIXES:
        value = value.replace(long, prefix)
    return value


def read_csv(name, folder=RESULTS):
    with open(folder / name, encoding="utf-8", newline="") as fh:
        return list(csv.reader(fh))


def read_dicts(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def count_rows(name):
    return len(read_csv(name)) - 1


doc = Document()
section = doc.sections[0]
section.page_width, section.page_height = Cm(21), Cm(29.7)
section.left_margin = section.right_margin = Cm(2.0)
section.top_margin = section.bottom_margin = Cm(1.8)
normal = doc.styles["Normal"]
normal.font.name = "Calibri"
normal.font.size = Pt(10.5)
normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
normal.paragraph_format.space_after = Pt(4)
for level, size in ((1, 15), (2, 12.5), (3, 11)):
    style = doc.styles[f"Heading {level}"]
    style.font.name = "Calibri"
    style.font.size = Pt(size)
    style.font.color.rgb = DARK
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")

footer = section.footer.paragraphs[0]
footer.text = "AI-3001 KRR | Final report (Iterations 1 and 2) | CivicPath-ISB (krr-41-civicpath_isb) | Samran Ahmad 24I-3013, Syed Saram Mustafa 24I-0001, Abdul Ghafoor 24I-0118"
footer.runs[0].font.size = Pt(8)
footer.runs[0].font.color.rgb = GREY


def para(text, bold=False, italic=False, size=None, color=None, align=None, after=None):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.bold, run.italic = bold, italic
    if size:
        run.font.size = Pt(size)
    if color:
        run.font.color.rgb = color
    if align:
        p.alignment = align
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def rich(parts, size=None):
    p = doc.add_paragraph()
    for text, style in parts:
        run = p.add_run(text)
        run.bold = "b" in style
        run.italic = "i" in style
        if "c" in style:
            run.font.name = "Consolas"
            run.font.size = Pt(9)
        elif size:
            run.font.size = Pt(size)
    return p


def bullets(items, style="List Bullet", size=None):
    for item in items:
        p = doc.add_paragraph(style=style)
        if isinstance(item, tuple):
            r = p.add_run(item[0])
            r.bold = True
            r2 = p.add_run(item[1])
            if size:
                r.font.size = r2.font.size = Pt(size)
        else:
            r = p.add_run(item)
            if size:
                r.font.size = Pt(size)
        p.paragraph_format.space_after = Pt(2)


def shade(cell, hex_color):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def table(headers, rows, widths, size=8.5, mono_cols=(), split_rows=False):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for i, h in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = ""
        run = cell.paragraphs[0].add_run(h)
        run.bold = True
        run.font.size = Pt(size)
        shade(cell, "DCE6F2")
    for row in rows:
        cells = t.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(value))
            run.font.size = Pt(size)
            if i in mono_cols:
                run.font.name = "Consolas"
                run.font.size = Pt(size - 0.5)
    for r, row in enumerate(t.rows):
        tr_pr = row._tr.get_or_add_trPr()
        if not split_rows:
            tr_pr.append(OxmlElement("w:cantSplit"))
        if r == 0:
            tr_pr.append(OxmlElement("w:tblHeader"))
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.keep_with_next = True
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
            for p in row.cells[i].paragraphs:
                p.paragraph_format.space_after = Pt(0)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def result_table(name, max_rows=12, widths=None, size=8):
    rows = read_csv(name)
    header, body = rows[0], [[short(v) for v in r] for r in rows[1:]]
    shown = body[:max_rows]
    if widths is None:
        widths = [17.0 / len(header)] * len(header)
    table(header, shown, widths, size=size)
    if len(body) > max_rows:
        para(f"... {len(body) - max_rows} more rows in Results/{name}", italic=True, size=8.5, color=GREY)


def code(text, size=7.5):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.font.name = "Consolas"
    run.font.size = Pt(size)
    p.paragraph_format.space_after = Pt(6)
    p_pr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), "F3F2EE")
    p_pr.append(shd)


figure_number = [0]


def figure(path, caption, width=17.0):
    if not Path(path).exists():
        return
    figure_number[0] += 1
    doc.add_picture(str(path), width=Cm(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.paragraphs[-1].paragraph_format.keep_with_next = True
    para(f"Figure {figure_number[0]}. {caption}", italic=True, size=9, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=8)


def toc():
    p = doc.add_paragraph()
    run = p.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = 'TOC \\o "1-2" \\h \\z \\u'
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    txt = OxmlElement("w:t")
    txt.text = "Table of contents (right-click and choose Update Field if it is empty)."
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for el in (begin, instr, sep, txt, end):
        run._r.append(el)


counts = read_csv("statement_counts.csv")[1]
explicit_n, inferred_n = int(counts[0]), int(counts[1])
tbox_n = len(ontology)
abox_n = len(instances)
alias_n = len(read_dicts(ROOT / "Dataset" / "clean" / "aliases.csv"))
note_n = sum(1 for _ in instances.subjects(RDF.type, OWL.Axiom))
head = git("rev-parse", "HEAD")
dirty = git("status", "--porcelain", "--untracked-files=no")
if dirty:
    print("WARNING: tracked files have uncommitted changes; the commit hash below does not describe them")
log = [line.split("|", 4) for line in git("log", "--no-merges", "--format=%H|%an|%ae|%ad|%s", "--date=short").splitlines() if line]

questions = {q["id"]: q for q in read_dicts(EVALUATION / "questions.csv")}
judgments = read_dicts(EVALUATION / "judgments.csv")
first_judgments = read_dicts(EVALUATION / "results" / "judgments_first_run.csv")
run = json.loads((EVALUATION / "results" / "answers.json").read_text(encoding="utf-8"))
answers = {r["id"]: r for r in run["records"]}
evaluation = dict(read_csv("summary.csv", EVALUATION / "results")[1:])
reasoner_summary = read_dicts(REASONING / "summary.csv")
validity = read_dicts(REASONING / "path_validity.csv")[0]
r1 = read_dicts(REASONING / "eligibility_vs_rule_R1.csv")
r1_agree = sum(row["agree"] == "True" for row in r1)

para("AI-3001 Knowledge Representation and Reasoning, Fall 2026", size=11, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=2)
para("Course Project: Final Report (Iterations 1 and 2)", size=11, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=2)
para("Building a Knowledge-Grounded Intelligent System", size=11, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=14)
para("CivicPath-ISB", bold=True, size=26, color=DARK, align=WD_ALIGN_PARAGRAPH.CENTER, after=2)
para("A Knowledge-Grounded Navigator for Government Services in Islamabad", size=14, color=DARK, align=WD_ALIGN_PARAGRAPH.CENTER, after=16)
table(["Team ID", "Member", "Roll no.", "GitHub username"],
      [["krr-41-civicpath_isb" if i == 0 else "", name, roll, user] for i, (name, roll, user, _, _) in enumerate(MEMBERS)],
      [3.4, 5.4, 2.4, 5.8], size=9.5)
table(["Item", "Value"], [
    ["Section / instructor", "AI-B / Ms. Mehreen Javaid"],
    ["Domain", "Smart City: Islamabad government services"],
    ["GitHub repository (private; instructor added as collaborator)", REPO_URL],
    ["Submitted version (commit hash)", head],
    ["Demonstration video", VIDEO_URL],
    ["Submission", "29 November 2026"],
], [7.0, 10.0], size=9)

para("At a glance", bold=True, size=11, color=DARK)
glance_rows = [
    ["Competency questions", "15 (6 multi-hop, 5 inference, 5 aggregation/filtering, 4 hard for an LLM) with a CQ-to-KG mapping"],
    ["Ontology", "39 classes (34 asserted + 5 defined), 20 object + 23 datatype properties, property chain, transitive and inverse properties, constraints; OWL 2 DL, consistent under HermiT"],
    ["Knowledge graph", f"{explicit_n:,} explicit triples ({tbox_n} T-Box + {abox_n:,} A-Box) from 26 official pages; GraphDB OWL2-RL adds {inferred_n:,} inferred"],
    ["SPARQL and symbolic reasoning", "15 CQ queries + 6 inference queries + closed-world rule R1 + 2 import checks, run with inference on and off"],
    ["Modern KG reasoning (Option C)", f"Multi-hop path reasoner returning complete paths; exact on all {reasoner_summary[-2]['count']} benchmark questions against OWL2-RL; one-hop baseline 0 of {reasoner_summary[-1]['count']} on the multi-hop ones"],
    ["KG-grounded LLM application", "Streamlit app: entity linking, SPARQL retrieval of explicit and inferred facts, reasoning paths, Gemini with citations, insufficient-evidence handling"],
    ["LLM-only vs KG-grounded", f"Same model and settings: correct {evaluation['correct_llm_only']}/10 vs {evaluation['correct_grounded']}/10; unsupported claims {evaluation['unsupported_claims_llm_only']} vs {evaluation['unsupported_claims_grounded']}"],
    ["Explainability", "3 answers traced to explicit facts, inferred facts and reasoning paths, separated from the generated text"],
]
table(["Component", "Delivered"], glance_rows, [4.4, 12.6], size=8.5)
doc.add_page_break()
para("Contents", bold=True, size=13, color=DARK)
toc()
doc.add_page_break()

doc.add_heading("1. Progress report", 1)
doc.add_heading("1.1 Completed work", 2)
bullets([
    ("Iteration 1 (M1 to M3): ", f"15 competency questions and their mapping; the ontology in Protégé (OWL 2 DL, consistent under HermiT); 26 official pages cleaned into CSV tables and converted to RDF; GraphDB with the OWL2-RL ruleset; 15 SPARQL queries, 6 inference demonstrations, a closed-world eligibility rule and import checks; five figures."),
    ("Iteration 2, modern reasoning (M4): ", "a multi-hop path reasoner (Option C) that answers prerequisite, dependency, planning, connection and authority questions with complete reasoning paths, validated against OWL2-RL inference and a one-hop baseline (section 12)."),
    ("Iteration 2, KG-grounded AI (M5): ", "a Streamlit question-answering application that links a question to graph nodes, retrieves explicit and inferred facts and reasoning paths from GraphDB at query time, and asks Gemini to answer only from them with citations (section 13); a 10-question LLM-only vs KG-grounded comparison (section 14); three explainability examples (section 15)."),
    ("Repository: ", f"one shared private repository ({REPO_URL}) with source code, ontology and RDF data, SPARQL queries and results, reasoning outputs, retrieval code and prompts, evaluation results, original data and a README; each member committed their own components (section 1.5)."),
])
doc.add_heading("1.2 Improvements since Iteration 1", 2)
bullets([
    ("Everyday names: ", f"{alias_n} aliases such as 'B-Form', 'ID card' or 'driving test' were added as skos:altLabel, plus alternative names for classes ('24/7', 'PKM', 'online'), so that questions in plain language can be linked to graph nodes."),
    ("Official wording of each requirement: ", f"the note on every requirement (for example 'Original CNIC with a photocopy') is now in the graph as an OWL 2 axiom annotation on the requiresDocument triple ({note_n} annotations). The Iteration 1 report had planned RDF-star; axiom annotations were chosen because they are standard OWL 2, so Protégé and HermiT still accept the file."),
    ("CQ13 corrected: ", "the NADRA-involvement query missed services whose requirement is an 'either/or' document group (for example 'CNIC or B-Form'). It now follows cp:countsAs* and finds 24 services instead of 20."),
    ("Validation tooling: ", "an OWL API + HermiT check (Ontology/verify/Check.java) that reports the OWL 2 DL profile, consistency, key inferences and a deliberate clash; the updated graph passes it."),
    ("Repeatable builds: ", "build_kg.py rewrites an output file only when its graph has changed (checked with rdflib.compare.isomorphic), because rdflib writes RDF/XML in a different order on every run."),
])
doc.add_heading("1.3 Issues faced and how we handled them", 2)
bullets([
    ("NADRA blocks automated downloads. ", "Its pages were read in a normal browser and the text was copied together with the URL and the access date."),
    ("The Islamabad Traffic Police licensing pages are offline. ", "We used the official pages saved by the Internet Archive; their Urdu images were transcribed and translated."),
    ("Official sources disagree. ", "The Police Khidmat Markaz list still shows learner permits at the counters, but the police announcement of 18 October 2026 moved them online. We followed the newer announcement."),
    ("Gemini availability. ", "gemini-2.5-flash is closed to new API keys, and the larger 3.x Flash models returned 503/504 'high demand' errors on 22 November 2026. Both evaluation conditions and the application therefore use gemini-3.5-flash-lite with identical settings; the model is configurable in .env."),
    ("An expected answer was wrong. ", "While correcting CQ13 we found that our expected answer for evaluation question CQ-09 listed 21 services; four more involve NADRA through document groups. We corrected it to 24, extended the reasoner to follow document groups, and re-ran the whole comparison. The first run is kept in the repository (section 14.4)."),
    ("LLM answers vary between runs. ", "Even at temperature 0 every answer's wording changed between the two runs; the evaluation therefore reports the final run and keeps the first run for comparison."),
])
doc.add_heading("1.4 Not done and known gaps", 2)
bullets([
    "Some fees are not published (International Driving Permit, Juvenile Card, vehicle registration, lost-passport re-issue); they are left empty rather than guessed, and the application says so.",
    "The 42-day wait between the learner permit and the driving test is stored but not checked, because citizen profiles have no issue dates.",
    "Entity linking is lexical (labels, aliases and IDF weights); paraphrases without a matching alias are not linked and end in an 'insufficient evidence' answer.",
])
doc.add_heading("1.5 Contribution of each member", 2)
roles = {
    "Samran Ahmad": "T-Box design (hierarchies, property chain, defined classes, constraints), URI design, Protégé model and HermiT validation; Iteration 2: the multi-hop path reasoner (Option C), its validation, class aliases, the HermiT check, README and report",
    "Syed Saram Mustafa": "Knowledge acquisition and the A-Box (facts from the official pages, including the Urdu ITP pages, turned into RDF with build_kg.py), document groups and countsAs, provenance links, synthetic citizens; Iteration 2: aliases, requirement wording as axiom annotations, the 10 evaluation questions with expected answers, the comparison run and its judgments",
    "Abdul Ghafoor": "GraphDB repository with OWL2-RL, import checks, SPARQL queries Q01 to Q15 and rule R1, inference examples, figures; Iteration 2: the CQ13 fix and re-run, entity linking, SPARQL retrieval, prompts, the Gemini pipeline and the Streamlit application",
}
contribution_rows = []
for name, roll, user, word, paths in MEMBERS:
    own = [entry for entry in log if word in f"{entry[1]} {entry[2]}".lower()]
    touching = set(git("log", "--no-merges", "--format=%H", "--", *paths).split())
    shown = [entry for entry in reversed(own) if entry[0] in touching][:6]
    links = "\n".join(f"{REPO_URL}/commit/{h[:10]} ({subject if len(subject) <= 55 else subject[:52].rsplit(' ', 1)[0] + '...'})"
                      for h, _, _, _, subject in shown) or "no commits yet"
    contribution_rows.append([f"{name} ({roll})\nGitHub: {user}\n{len(own)} commits", roles[name], links])
contribution_rows.append(["All three", "Competency questions, CQ-to-KG mapping, demonstration and this report; each member can explain the whole pipeline", ""])
table(["Member", "Tasks", "Representative commits"], contribution_rows, [3.6, 7.4, 6.0], size=7.5)
para("Use of AI tools (brief section 8): Claude (Anthropic) was used as an aid while writing code, SPARQL queries, prompts and parts of this report. "
     "Gemini (Google) is the language model inside the application and the evaluation. The team checked the source pages, query results, "
     "reasoner outputs and evaluation judgments and can explain every component; external libraries are listed in the README and the references.",
     italic=True, size=9.5, color=GREY)

doc.add_heading("2. Problem statement", 1)
bullets([
    ("What problem does the system solve? ", "Residents of Islamabad make repeated trips to government offices because the requirements of everyday services are spread across the NADRA, DGI&P, ICT Administration and Islamabad Police websites, and because services depend on each other through the documents they issue: an International Driving Permit needs a driving licence, which needs a learner permit, which needs a CNIC with an Islamabad address, which needs a birth certificate. CivicPath-ISB answers 'what must I do first, where, at what cost, and can I apply now?' and shows the official evidence."),
    ("Why is a knowledge graph appropriate? ", "The domain is a network: services, documents, authorities, offices and places linked by requirement, issuing, location and membership relations, with 'either/or' document groups and chains of unknown length. A graph represents these links directly, an ontology states their meaning (for example that dependencies follow from documents), and every fact keeps a link to its source page."),
    ("What reasoning is required? ", "Transitive dependencies derived by a property chain (requiresDocument o issuedBy -> dependsOn), transitive document categories (countsAs), inverse and sub-properties, defined classes (CNIC-dependent, online, free, 24/7), constraints that detect bad data, closed-world eligibility checks for a citizen, and multi-hop path search that returns the chain of evidence."),
    ("What is difficult for a database or an LLM alone? ", "A relational database needs recursive joins for chains of unknown length and has no notion of inferred membership or document categories. An LLM alone does not know Islamabad-specific rules, current fees, a synthetic citizen's documents or the exact official page, and it produces confident unsupported details; section 14 measures this."),
])
para("Scope: 26 services from 4 top-level authorities, 67 document types, 21 service points (17 offices and 4 online portals) in 17 areas of Islamabad, "
     "and 10 synthetic citizen profiles used to test eligibility. No real personal data is used.", size=10)

doc.add_heading("3. Competency questions", 1)
cqs = [
    ("CQ1", "What documents must an adult provide for an ordinary passport, which authority provides it, and which official page says so?", "Basic graph pattern, provenance"),
    ("CQ2", "Which services must be completed, directly or indirectly, before applying for an International Driving Permit, and in what order?", "Multi-hop, inference, hard for an LLM"),
    ("CQ3", "For each service in the IDP chain, where can it be done (service point and area) and when is it open?", "Multi-hop"),
    ("CQ4", "Which documents are accepted as proof of residence for vehicle registration, including those accepted through a broader category?", "Inference, property path"),
    ("CQ5", "Which services can citizen C02 (Bilal, 24, CNIC with an Islamabad address, electricity bill, rent agreement, medical certificate) apply for right now?", "Inference (rule), filtering, hard for an LLM"),
    ("CQ6", "What is citizen C01 (Ayesha, 17) still missing for a learner permit, which service issues each missing document, and is she old enough for it?", "Multi-hop, hard for an LLM"),
    ("CQ7", "Which services cannot be obtained without first getting a CNIC, directly or through other services?", "Multi-hop, property path"),
    ("CQ8", "What is the total normal-processing fee for a first CNIC, a 36-page 5-year e-passport and a learner permit?", "Aggregation, hard for an LLM"),
    ("CQ9", "Which services require the most mandatory documents?", "Aggregation"),
    ("CQ10", "How many services does each top-level authority provide (counting its departments), and what is the average normal fee?", "Aggregation, property path"),
    ("CQ11", "Which services cost less than Rs 1,000 under normal processing and are processed within 7 days?", "Filtering"),
    ("CQ12", "What is each service's normal fee, and its urgent or executive fee where a faster option exists?", "OPTIONAL (missing data)"),
    ("CQ13", "Which services involve NADRA, either because NADRA provides them or because they require a document that a NADRA service issues?", "UNION, multi-hop"),
    ("CQ14", "Which services does the reasoner classify as CNIC-dependent, online or free?", "Inference (defined classes)"),
    ("CQ15", "Which round-the-clock service points offer the driving test, and in which area are they?", "Multi-hop, inference"),
]
table(["#", "Competency question", "Type"], [[a, b, c] for a, b, c in cqs], [1.2, 11.6, 4.2], size=8.5)
para("Coverage: multi-hop CQ2, CQ3, CQ6, CQ7, CQ13, CQ15 (6); inference CQ2, CQ4, CQ5, CQ14, CQ15 (5); aggregation/filtering CQ5, CQ8, CQ9, CQ10, CQ11 (5); "
     "hard for an LLM without the graph CQ2, CQ5, CQ6, CQ8 (4), because they need Islamabad-specific rules, current fees or a citizen's documents.", size=9.5)

doc.add_heading("4. CQ-to-KG mapping", 1)
mapping = [
    ("CQ1", "TravelDocumentService, Document, Authority, SourcePage", "requiresDocument, providedBy, documentedIn, url", "Direct lookup; the source URL is returned as provenance"),
    ("CQ2", "Service", "requiresDocument, issuedBy, dependsOn, providedBy", "Property chain requiresDocument o issuedBy -> dependsOn; dependsOn transitive; order = number of earlier steps"),
    ("CQ3", "Service, ServicePoint, Area", "dependsOn, availableAt, locatedIn, openingHours", "Path IDP -> dependsOn -> service -> availableAt -> service point -> locatedIn -> area"),
    ("CQ4", "Document, DocumentGroup, ResidenceDocument", "countsAs", "countsAs transitive; property path countsAs+"),
    ("CQ5", "Citizen, Service, Document", "age, holdsDocument, requiresDocument, countsAs, minimumAge, maximumAge, requiresIslamabadAddress", "Rule R1 (closed world, FILTER NOT EXISTS); type Service inferred from subclasses"),
    ("CQ6", "Citizen, Service, Document", "requiresDocument, holdsDocument, issuedBy, minimumAge", "Missing documents, their issuing service and its age limit"),
    ("CQ7", "Service, Document", "requiresDocument, issuedBy, hasPrerequisiteService", "Property path (requiresDocument/issuedBy | hasPrerequisiteService)+ over stored facts only"),
    ("CQ8", "Service", "normalFeePKR", "SUM and GROUP_CONCAT over three services"),
    ("CQ9", "Service, Document", "requiresDocument", "COUNT, GROUP BY, ORDER BY"),
    ("CQ10", "Authority, Service", "providedBy, partOf (transitive), normalFeePKR", "partOf*, COUNT, AVG, FILTER NOT EXISTS for top-level authorities"),
    ("CQ11", "Service", "normalFeePKR, processingDays", "Numeric FILTER"),
    ("CQ12", "Service", "normalFeePKR, urgentFeePKR, executiveFeePKR, feeNote", "OPTIONAL keeps services with unpublished fees"),
    ("CQ13", "Service, Document, DocumentGroup, Authority", "providedBy, requiresDocument, countsAs, issuedBy", "UNION of two patterns; path countsAs*/issuedBy/providedBy"),
    ("CQ14", "CNICDependentService, OnlineService, FreeService", "dependsOn, availableAt, normalFeePKR", "Defined classes (owl:hasValue, owl:someValuesFrom) on inferred properties"),
    ("CQ15", "RoundTheClockServicePoint, Area", "offersService (inverse of availableAt), open24x7, locatedIn", "Defined class with owl:hasValue true, plus owl:inverseOf"),
]
table(["CQ", "Classes", "Properties", "Rules / graph paths"], [list(m) for m in mapping], [1.2, 4.3, 5.2, 6.3], size=8)

doc.add_heading("5. Knowledge representation design", 1)
doc.add_heading("5.1 T-Box and A-Box", 2)
para(f"The T-Box (Ontology/civicpath_ontology.ttl, {tbox_n} triples) holds the vocabulary: 39 classes, 20 object properties, 23 datatype properties, "
     f"their domains, ranges and characteristics, five defined classes, the constraints and alternative class names (skos:altLabel). The A-Box "
     f"(RDF_Knowledge_Graph/civicpath_instances.ttl, {abox_n:,} triples) holds the 176 individuals generated from the CSV tables (services, documents, "
     f"authorities, service points, places, source pages and synthetic citizens), {alias_n} aliases and {note_n} annotated requirements. "
     "RDF_Knowledge_Graph/civicpath_kg.ttl combines both for GraphDB; civicpath_kg.owl is the same graph in RDF/XML for Protégé.")
figure(FIGS / "fig3_ontology_class_hierarchy.png", "Class hierarchy (rdfs:subClassOf) and the five defined classes whose members are inferred.", 15.5)
figure(SHOTS / "protege_classes.png", "Protégé: the class hierarchy with the defined classes.", 16.0)
doc.add_heading("5.2 Classes", 2)
stated = {}
for _, _, cls in instances.triples((None, RDF.type, None)):
    stated[cls] = stated.get(cls, 0) + 1
inferred_counts = {short(r[0]): r[1] for r in read_csv("C2_instances_per_class.csv")[1:]}
class_rows = []
named = [c for c in ontology.subjects(RDF.type, OWL.Class) if str(c).startswith(str(CP))]
for c in sorted(named, key=lambda x: (str(ontology.value(x, RDFS.subClassOf) or ""), str(x))):
    parent = ontology.value(c, RDFS.subClassOf)
    parent_name = short(str(parent)) if parent is not None and str(parent).startswith(str(CP)) else ("defined" if (c, OWL.equivalentClass, None) in ontology else "-")
    comment = str(ontology.value(c, RDFS.comment) or "")
    class_rows.append([short(str(c)), parent_name, comment, str(stated.get(c, 0)), inferred_counts.get(short(str(c)), "0")])
order = {"-": 0, "defined": 2}
class_rows.sort(key=lambda r: (order.get(r[1], 1), r[1], r[0]))
table(["Class", "Parent", "Meaning", "Stated", "With inference"], class_rows, [4.2, 3.4, 6.4, 1.4, 1.6], size=7.5)
doc.add_heading("5.3 Object properties", 2)
prop_rows = []
for p in sorted(ontology.subjects(RDF.type, OWL.ObjectProperty), key=str):
    dom = ontology.value(p, RDFS.domain)
    rng = ontology.value(p, RDFS.range)
    traits = []
    if (p, RDF.type, OWL.TransitiveProperty) in ontology:
        traits.append("transitive")
    sup = ontology.value(p, RDFS.subPropertyOf)
    if sup is not None:
        traits.append("sub-property of " + short(str(sup)))
    inv = ontology.value(p, OWL.inverseOf)
    if inv is not None:
        traits.append("inverse of " + short(str(inv)))
    if (p, OWL.propertyChainAxiom, None) in ontology:
        traits.append("chain: requiresDocument o issuedBy")
    prop_rows.append([short(str(p)), short(str(dom)) if dom else "-", short(str(rng)) if rng else "-", "; ".join(traits) or "-"])
table(["Property", "Domain", "Range", "Characteristics"], prop_rows, [4.0, 3.2, 3.4, 6.4], size=7.5)
doc.add_heading("5.4 Datatype properties", 2)
dt_rows = []
for p in sorted(ontology.subjects(RDF.type, OWL.DatatypeProperty), key=str):
    dom = ontology.value(p, RDFS.domain)
    rng = ontology.value(p, RDFS.range)
    functional = "functional" if (p, RDF.type, OWL.FunctionalProperty) in ontology else ""
    dt_rows.append([short(str(p)), short(str(dom)) if dom else "-", short(str(rng)) if rng else "-", functional])
table(["Property", "Domain", "Range", ""], dt_rows, [5.0, 4.0, 4.0, 4.0], size=7.5)
doc.add_heading("5.5 Reasoning-enabling constructs", 2)
table(["Construct", "Where it is used", "What it lets the reasoner add"], [
    ["rdfs:subClassOf", "34 asserted classes in 7 hierarchies (e.g. IdentityService under Service)", "Every individual also belongs to its superclasses (svc:CNIC_New is a cp:Service)"],
    ["rdfs:subPropertyOf", "requiresDocument and requiresIfApplicable under listsDocument; hasPrerequisiteService under dependsOn; livesIn under locatedIn", "listsDocument, dependsOn and locatedIn facts that were never written"],
    ["rdfs:domain / rdfs:range", "On every property (e.g. requiresDocument: Service -> Document)", "Types of the subject and object of each triple"],
    ["owl:inverseOf", "issues / issuedBy, provides / providedBy, offersService / availableAt", "The reverse direction of every stored link (svc:CNIC_New cp:issues doc:CNIC)"],
    ["owl:TransitiveProperty", "dependsOn, countsAs, locatedIn, partOf", "Chains of any length (IDP depends on birth registration; electricity bill counts as vehicle residence proof)"],
    ["owl:propertyChainAxiom", "requiresDocument o issuedBy -> dependsOn", "Every dependency between services: none is stored, all 47 are derived"],
    ["Defined classes (owl:equivalentClass)", "CNICDependentService and FreeService (hasValue), DocumentIssuingService and OnlineService (someValuesFrom), RoundTheClockServicePoint (hasValue)", "Class membership that is never stated"],
    ["Constraints", "AllDisjointClasses of the 7 top classes; 3 disjointWith pairs; Service has exactly 1 providedBy Authority and some documentedIn SourcePage; 5 functional datatype properties", "Inconsistency when data breaks the model (tested: typing svc:Domicile as a Document makes the ontology inconsistent)"],
    ["Rule beyond OWL (SPARQL)", "R1 eligibility: age limits, Islamabad-address rule, every mandatory document held", "Closed-world answers that OWL cannot give under the open-world assumption"],
], [3.6, 6.8, 6.6], size=8)
doc.add_heading("5.6 Why eligibility is a SPARQL rule and not OWL", 2)
para("OWL reasons under the open-world assumption: if the graph does not say that Bilal holds an affidavit, OWL concludes nothing, because the fact "
     "might simply be missing. Eligibility needs the closed-world reading 'if it is not in the graph, the citizen does not have it', so rule R1 is written "
     "in SPARQL with FILTER NOT EXISTS, and the reasoner's citizen plans apply the same reading. The positive inferences (dependencies, document "
     "categories, defined classes) stay in OWL, where GraphDB derives them once for every query.")
figure(SHOTS / "protege_inferred_idp.png", "Protégé with HermiT: the inferred dependsOn values of the individual IDP (yellow) and the inferred type of Domicile.", 16.0)

doc.add_heading("6. Dataset and knowledge graph construction", 1)
doc.add_heading("6.1 Original sources", 2)
sources = read_dicts(ROOT / "Dataset" / "clean" / "sources.csv")
table(["Source", "Kind", "URL"], [[s["title"], s["kind"], s["url"]] for s in sources], [6.0, 3.6, 7.4], size=7)
para("All pages were accessed on 13 November 2026. The saved copies (HTML, images and copied text) are in Dataset/source_pages.", size=9.5)
doc.add_heading("6.2 Cleaning and transformation", 2)
bullets([
    "Collected 26 official pages and saved each one (HTML, image or copied text) with its URL and access date in sources.csv.",
    "NADRA pages were read in a browser and their text copied, because the site blocks automated downloads. Offline ITP pages came from the Internet Archive; their Urdu images were transcribed and translated.",
    "Each fact was entered into one of the CSV tables (services, requirements, documents, offices, service_offices, authorities, areas, citizens, sources), one row per fact, each linked to a source ID.",
    "Fees became integer rupees: for a range, the lowest value is normalFeePKR and the highest is maxFeePKR; 'free' became 0; unpublished fees were left empty, never guessed. Durations became days; ages became integers (a CRC is for children under 18, so maximumAge 17).",
    "Requirements were split into mandatory (requiresDocument) and conditional (requiresIfApplicable) from the wording on the page; the wording itself is kept as an OWL 2 axiom annotation on the requirement triple.",
    "'Either/or' lists became document groups (11 DocumentGroup individuals) with countsAs links, one group per service-specific list, because the accepted proofs differ by service.",
    "Each document was linked to its main issuing service only, so the dependency chain is unambiguous; renewals and duplicates use renews instead of issues.",
    f"Everyday names were collected in aliases.csv ({alias_n} rows) and become skos:altLabel.",
    "Conflicts and errors on official pages were recorded rather than silently fixed (section 1.3). Ten synthetic citizens exercise the rules; their labels say '(synthetic)'.",
    f"build_kg.py checks every cross-reference (an unknown ID stops the build), then writes the A-Box ({abox_n:,} triples), the merged graph ({explicit_n:,} triples) and RDF/XML copies.",
])
doc.add_heading("6.3 Cleaned tables", 2)
csv_info = [
    ("services.csv", "one row per service: category, authority, fees, processing time, age limits, address rule, validity, sources"),
    ("requirements.csv", "service, document, mandatory or if_applicable, wording from the page"),
    ("documents.csv", "document category, issuing service, countsAs targets"),
    ("offices.csv", "service points: category, operator, area, address or URL, opening hours, 24/7 flag, phone"),
    ("service_offices.csv", "which service is available at which service point"),
    ("authorities.csv", "authority category and partOf"),
    ("areas.csv", "sectors and localities, locatedIn Islamabad"),
    ("citizens.csv", "synthetic profiles: age, area, CNIC address flag, documents held, services wanted"),
    ("sources.csv", "official page title, URL, access date, kind, saved copy"),
    ("aliases.csv", "everyday names for services, documents, authorities and offices (skos:altLabel)"),
]
rows = []
for name, desc in csv_info:
    rows.append([name, str(len(read_dicts(ROOT / "Dataset" / "clean" / name))), desc])
table(["File", "Rows", "Contents"], rows, [3.6, 1.4, 12.0], size=8)
doc.add_heading("6.4 URI design", 2)
bullets([
    "All URIs live under http://example.org/civicpath/ (example.org is the reserved placeholder domain; a public version would move to a persistent domain such as w3id.org).",
    "T-Box terms use the hash namespace http://example.org/civicpath/ontology# (prefix cp:), with UpperCamelCase classes (cp:Service) and lowerCamelCase properties (cp:requiresDocument).",
    "A-Box resources use http://example.org/civicpath/resource/{type}/{id}, with one prefix per type: svc:, doc:, auth:, off:, area:, ctz:, src:.",
    "IDs are short, stable keys taken from the CSV (svc:CNIC_New, doc:BirthCertificate, off:PKM_F6, area:G11, src:NADRA_Fees), not from labels, so correcting a label never changes a URI.",
    "The type segment keeps equal names apart: svc:LearnerPermit is the service and doc:LearnerPermit is the document it issues.",
    "Human-readable names are rdfs:label and skos:altLabel literals; values are typed (xsd:integer fees, xsd:boolean flags, xsd:anyURI links, xsd:dateTime access dates).",
])

doc.add_heading("7. GraphDB loading and verification", 1)
bullets([
    "GraphDB 10.8.14 Free, repository civicpath-isb, ruleset OWL2-RL, consistency checking on (RDF_Knowledge_Graph/graphdb_repository_config.ttl).",
    f"Imported civicpath_kg.ttl. GraphDB reports {explicit_n:,} explicit statements, exactly the number of triples in the file, so nothing was lost or duplicated. The reasoner adds {inferred_n:,} inferred statements.",
    "Loading with consistency checking enabled succeeded, so the data respects the disjointness constraints. Ontology/verify/Check.java confirms the OWL 2 DL profile and HermiT consistency of the same graph.",
    "Check C1: every service has a source page, exactly one authority, at least one mandatory document and at least one service point; no resource lacks a label; no service depends on itself.",
])
result_table("C1_import_checks.csv", widths=[12.0, 5.0], size=8.5)

doc.add_heading("8. Visualization", 1)
figure(FIGS / "fig1_service_dependency_network.png", "All 26 services in four lanes (one per top-level authority). An arrow means the target service requires a document issued by the source service. The New CNIC is the hub.")
figure(FIGS / "fig2_idp_requirement_chain.png", "The International Driving Permit chain, with the linking documents, fees and service points.")
figure(FIGS / "fig4_counts_as_matrix.png", "Where each document is accepted as proof of residence. Hatched cells are inferred by transitivity of countsAs and are not stored.", 15.5)
figure(FIGS / "fig5_explicit_vs_inferred.png", "Explicit and inferred statements per object property in GraphDB. Properties such as dependsOn, issues, provides and offersService exist only through inference.", 15.5)
figure(SHOTS / "graphdb_visual_idp.png", "GraphDB Workbench, Visual graph of svc:IDP and its neighbours in the repository civicpath-isb.", 16.5)

doc.add_page_break()
doc.add_heading("9. SPARQL queries and results", 1)
para("All queries are in SPARQL_Queries/ and were run against GraphDB by run_queries.py; full results are in Results/. "
     "The table shows which required features each query uses.", size=10)
features = ["BGP", "FILTER", "OPTIONAL", "UNION", "Aggregation", "Multi-hop", "Property path", "Needs inference"]
cover = {
    "Q01": "BGP", "Q02": "BGP OPTIONAL Aggregation Multi-hop Property-path Inference", "Q03": "BGP OPTIONAL Multi-hop Inference",
    "Q04": "BGP OPTIONAL Multi-hop Property-path", "Q05": "BGP FILTER OPTIONAL Property-path Inference", "Q06": "BGP FILTER OPTIONAL Multi-hop Property-path",
    "Q07": "BGP Multi-hop Property-path", "Q08": "BGP Aggregation", "Q09": "BGP Aggregation", "Q10": "BGP FILTER OPTIONAL Aggregation Property-path",
    "Q11": "BGP FILTER", "Q12": "BGP OPTIONAL Inference", "Q13": "BGP UNION Multi-hop Property-path", "Q14": "BGP Inference", "Q15": "BGP OPTIONAL Multi-hop Inference",
}
key = {"BGP": "BGP", "FILTER": "FILTER", "OPTIONAL": "OPTIONAL", "UNION": "UNION", "Aggregation": "Aggregation", "Multi-hop": "Multi-hop",
       "Property path": "Property-path", "Needs inference": "Inference"}
table(["Query"] + features, [[q] + ["x" if key[f] in cover[q].split() else "" for f in features] for q in sorted(cover)],
      [1.4] + [1.95] * 8, size=8)
q13_services = len({row[0] for row in read_csv("Q13_nadra_involvement_union.csv")[1:]})
notes = {
    "Q01": ("Q01_passport_documents.csv", "The only mandatory document for an adult is the CNIC. The page also lists four conditional documents (previous passport, employer NOC, foreign passport, police report), stored with cp:requiresIfApplicable. The answer carries its source URL."),
    "Q02": ("Q02_idp_prerequisite_chain.csv", "Five services, none of them stored as dependencies of the IDP: they are derived by the property chain and transitivity. Counting how many of the other steps each service needs gives a valid order. With inference off the query returns no rows (Figures in section 10)."),
    "Q03": ("Q03_idp_chain_offices.csv", "A four-hop path from the IDP to areas of Islamabad. The driving test is offered at three Police Khidmat Markaz, two of them open 24/7; the learner permit has been online-only since 19 October 2026."),
    "Q04": ("Q04_vehicle_residence_proof.csv", "Nine documents qualify. The three utility bills qualify only through the 'Utility bill' group, which the property path countsAs+ follows."),
    "Q05": ("Q05_eligible_services_for_C02.csv", "Bilal can apply for six services now. The domicile is not among them because he has no affidavit, and services for minors are excluded by the age rule."),
    "Q06": ("Q06_missing_for_C01_learner_permit.csv", "Ayesha is missing her own CNIC and a medical certificate. The CNIC comes from the New CNIC service, which needs age 18, so she cannot get it yet; the medical certificate has no issuing service in the graph."),
    "Q07": ("Q07_services_needing_cnic_path.csv", "Seventeen services, found with a property path over stored facts only. The reasoner independently classifies the same 17 services as CNICDependentService (Q14). The character certificate needs a CNIC only through the passport."),
    "Q08": ("Q08_total_fee.csv", "Rs 10,000 in total. A first CNIC is free under normal processing (Rs 0, 15 days); the LLM-only baseline gets this question wrong (section 14)."),
    "Q09": ("Q09_most_documents.csv", "Vehicle transfer needs the most mandatory documents (7)."),
    "Q10": ("Q10_services_per_authority.csv", "Counting departments through partOf*, Islamabad Police provides 9 services, ICT Administration 8, NADRA 5 and DGI&P 4; servicesWithFee shows how many fees are published."),
    "Q11": ("Q11_cheap_and_fast.csv", "Eight services cost under Rs 1,000 and take at most 7 days. The free new CNIC is not listed because it takes 15 days."),
    "Q12": ("Q12_fees_optional.csv", "OPTIONAL keeps services whose fee is not published (IDP, Juvenile Card, vehicle registration, lost-passport re-issue), so missing data stays visible."),
    "Q13": ("Q13_nadra_involvement_union.csv", f"{q13_services} services. Five are NADRA's own; the rest require a document that a NADRA service issues. Following cp:countsAs* (improvement since Iteration 1) adds general police verification, the character certificate and the two minors' passports, whose requirement is a document group such as 'CNIC or B-Form'."),
    "Q14": ("Q14_inferred_service_classes.csv", "None of these classes is stated. With inference, 17 services are CNIC-dependent, 12 are online and 2 are free (new CNIC and lost report). With inference off the query returns no rows, because even the type cp:Service is inferred from subclasses."),
    "Q15": ("Q15_24x7_driving_test.csv", "PKM Cascade and PKM F-6. Both the class RoundTheClockServicePoint and the property offersService are inferred."),
}
full = {"Q07": 17, "Q14": 26}
for q, cq in zip(sorted(notes), cqs):
    file_name, note = notes[q]
    doc.add_heading(f"{q}. {cq[1]}", 3)
    result_table(file_name, max_rows=full.get(q, 10), size=7.5)
    para(note, size=9.5)
figure(SHOTS / "graphdb_q07_multihop.png", "GraphDB SPARQL editor: Q07, a multi-hop property-path query over stored facts, returning 17 services.", 16.5)

doc.add_page_break()
doc.add_heading("10. Symbolic inference examples", 1)
para("Each example lists the stored facts, the schema knowledge used, and the inferred fact. The evidence column gives the rows returned by the "
     "same query with GraphDB inference switched on and off (Results/I*.csv and I*_explicit_only.csv).", size=10)
inferences = [
    ("10.1 Property chain and transitivity",
     "svc:IDP cp:requiresDocument doc:DrivingLicence . doc:DrivingLicence cp:issuedBy svc:DrivingLicence .\nsvc:DrivingLicence cp:requiresDocument doc:LearnerPermit . doc:LearnerPermit cp:issuedBy svc:LearnerPermit .\nsvc:LearnerPermit cp:requiresDocument doc:CNIC . doc:CNIC cp:issuedBy svc:CNIC_New .\nsvc:CNIC_New cp:requiresDocument doc:BirthCertificate . doc:BirthCertificate cp:issuedBy svc:BirthRegistration .",
     "cp:dependsOn owl:propertyChainAxiom ( cp:requiresDocument cp:issuedBy ) .\ncp:dependsOn a owl:TransitiveProperty .",
     "svc:IDP cp:dependsOn svc:DrivingLicence , svc:LearnerPermit , svc:CNIC_New , svc:BirthRegistration , svc:Passport_Adult .",
     "I1_chain_and_transitivity.csv"),
    ("10.2 Inverse property",
     "doc:CNIC cp:issuedBy svc:CNIC_New .", "cp:issues owl:inverseOf cp:issuedBy .", "svc:CNIC_New cp:issues doc:CNIC .", "I2_inverse_property.csv"),
    ("10.3 Transitive document categories",
     "doc:ElectricityBill cp:countsAs doc:UtilityBill .\ndoc:UtilityBill cp:countsAs doc:VehicleRegistrationResidenceProof , doc:VehicleTransferResidenceProof .",
     "cp:countsAs a owl:TransitiveProperty .",
     "doc:ElectricityBill cp:countsAs doc:VehicleRegistrationResidenceProof , doc:VehicleTransferResidenceProof .", "I3_transitive_counts_as.csv"),
    ("10.4 Defined class on an inferred property, plus subclass",
     "svc:Domicile a cp:ResidencyService ; cp:requiresDocument doc:CNIC .\ndoc:CNIC cp:issuedBy svc:CNIC_New .\ndoc:DomicileCertificate cp:issuedBy svc:Domicile .",
     "cp:ResidencyService rdfs:subClassOf cp:Service .\ncp:CNICDependentService owl:equivalentClass ( cp:Service and cp:dependsOn value svc:CNIC_New ) .\ncp:DocumentIssuingService owl:equivalentClass ( cp:Service and cp:issues some cp:Document ) .",
     "svc:Domicile a cp:Service , cp:CNICDependentService , cp:DocumentIssuingService .", "I4_defined_class.csv"),
    ("10.5 Sub-property and transitive location",
     "ctz:C01 cp:livesIn area:G10 .\narea:G10 cp:locatedIn area:Islamabad .",
     "cp:livesIn rdfs:subPropertyOf cp:locatedIn .\ncp:locatedIn a owl:TransitiveProperty .",
     "ctz:C01 cp:locatedIn area:G10 , area:Islamabad .", "I5_subproperty_and_location.csv"),
    ("10.6 Stated prerequisite becomes a dependency",
     "svc:VehicleTransfer cp:hasPrerequisiteService svc:VehicleRegistration .\nsvc:VehicleRegistration cp:requiresDocument doc:CNIC .",
     "cp:hasPrerequisiteService rdfs:subPropertyOf cp:dependsOn .\n(plus the chain and transitivity of example 10.1)",
     "svc:VehicleTransfer cp:dependsOn svc:VehicleRegistration , svc:CNIC_New , svc:BirthRegistration .", "I6_subproperty_prerequisite.csv"),
]
for title, facts, rule, inferred, file_name in inferences:
    doc.add_heading(title, 2)
    on = count_rows(file_name)
    off = count_rows(file_name.replace(".csv", "_explicit_only.csv"))
    table(["Explicit facts (stored)", "Rule / schema knowledge", "Inferred fact (not stored)"], [[facts, rule, inferred]], [6.4, 5.2, 5.4], size=7.5, mono_cols=(0, 1, 2))
    para(f"Evidence: the query returns {on} row(s) with inference on and {off} row(s) with inference off.", size=9.5, color=GREY)
figure(SHOTS / "graphdb_q02_inferred.png", "GraphDB, Q02 with 'Include inferred data' on: the five services that the IDP depends on.", 16.5)
figure(SHOTS / "graphdb_q02_explicit.png", "The same query with inference off returns no rows: none of these dependencies is stored.", 16.5)
figure(SHOTS / "protege_inconsistent.png", "Protégé: asserting svc:Domicile a cp:Document makes the ontology inconsistent (Service and Document are disjoint).", 16.0)
doc.add_heading("10.7 Rule-based inference (closed world)", 2)
para("Rule R1 (SPARQL_Queries/rules/R1_eligibility_for_wanted_services.rq) checks each citizen's goal against age limits, the Islamabad-address rule, "
     "every mandatory document (accepting group members through countsAs*) and the age limits of the services the goal depends on (through the inferred "
     "dependsOn). It combines OWL inference with closed-world checking.", size=10)
result_table("R1_eligibility_for_wanted_services.csv", max_rows=11, widths=[2.4, 3.4, 2.0, 5.0, 4.2], size=7.5)

doc.add_page_break()
doc.add_heading("11. Independent research: methods and sources", 1)
para("These topics were not covered in class. This section explains, in our own words, the methods we studied and how each source shaped the "
     "implementation. Numbers in brackets refer to the reference list at the end.", size=10)
doc.add_heading("11.1 Multi-hop reasoning over knowledge graphs", 2)
para("A knowledge graph stores facts as labelled edges between entities [1]. A multi-hop question cannot be answered by one edge: 'what must I do "
     "before applying for an International Driving Permit?' needs the chain IDP -> requires -> driving licence -> issued by -> licence service -> "
     "requires -> learner permit, and so on. Two families of methods answer such questions. Symbolic methods derive conclusions with rules: OWL 2 RL, "
     "the rule-based profile of OWL that GraphDB applies by forward chaining [2], [18], gives exact and complete answers, and SPARQL 1.1 property "
     "paths [3] test whether a chain exists, but they return only the endpoints, not the chain. Path-based learning methods treat sequences of relation "
     "types as the unit of reasoning: the Path Ranking Algorithm uses relation paths as features to predict links [4], PathSim measures similarity "
     "along typed 'meta-paths' [5], MINERVA learns with reinforcement learning which edge to follow next [6], and recent LLM methods let a language "
     "model plan relation paths that are then executed on the graph (Reasoning on Graphs, RoG [7]) or explore the graph step by step (Think-on-Graph [8]).", size=10)
para("Our graph is small (a few thousand triples) and the domain needs exact, explainable answers rather than predictions, so we combined the two ideas: "
     "the questions are expressed as relation-path templates (the meta-path idea of [4], [5], [7]), and each template is executed exactly by a "
     "deterministic path search that returns every complete path, which SPARQL property paths cannot do [3]. Correctness is checked against the "
     "OWL 2 RL entailments computed by GraphDB [2].", size=10)
doc.add_heading("11.2 Knowledge-grounded language models", 2)
para("Retrieval-augmented generation (RAG) retrieves relevant text at query time and gives it to the language model, which then generates an answer "
     "conditioned on it [9]. Pan et al. classify the use of knowledge graphs in this role as 'KG-enhanced LLM inference' [10]. KAPING retrieves the "
     "triples about the entities mentioned in a question and verbalises them as plain statements in the prompt, with no model training [11]; GraphRAG "
     "instead builds community summaries of a graph for broad 'global' questions [12]. Language models produce fluent but unsupported content "
     "('hallucinations') [13]; grounding the answer in retrieved facts, and asking the model to cite them, makes each claim checkable.", size=10)
para("Our application follows the KAPING pattern [11]: link the entities in the question, retrieve their facts at query time, and present them as "
     "numbered statements. We add the reasoner's paths (as in RoG, where retrieved paths serve as evidence [7]), keep the explicit/inferred label of "
     "every fact, and require citations. We did not use GraphRAG summaries [12] because our questions are local (about particular services, citizens "
     "and offices) rather than global.", size=10)
doc.add_heading("11.3 Linking questions to the graph and keeping the official wording", 2)
para("SKOS defines skos:altLabel as the standard property for alternative names of a concept [16]; we use it for everyday names such as 'B-Form'. "
     "To decide which entity a question mentions, words are weighted by inverse document frequency, so that a rare word ('domicile') counts more than "
     "a common one ('certificate') [15]. The wording of each requirement is attached to its triple with an OWL 2 axiom annotation [17], which keeps "
     "the ontology in OWL 2 DL, unlike RDF-star.", size=10)
doc.add_heading("11.4 Measuring factuality", 2)
para("FActScore evaluates long generated answers by splitting them into atomic facts and checking each one against a knowledge source [14]. Our "
     "evaluation applies the same idea by hand: each question has a list of key facts, an answer is correct only if it contains all of them and "
     "contradicts none, and every specific claim that the official sources do not support is counted as unsupported.", size=10)
doc.add_heading("11.5 How each key source informed the implementation", 2)
table(["Source", "Idea we used", "Where in CivicPath-ISB"], [
    ["OWL 2 RL [2], GraphDB [18]", "Rule-based entailment by forward chaining", "GraphDB ruleset; gold standard for the reasoner's validation"],
    ["SPARQL 1.1 [3]", "Property paths test reachability but do not return the path", "Motivation for the path reasoner; Q02, Q07 and Q13"],
    ["PRA [4], PathSim [5]", "Typed relation paths (meta-paths) as the unit of reasoning", "Reasoner templates such as (requiresDocument / issuedBy)+"],
    ["MINERVA [6], ToG [8]", "Walking the graph edge by edge towards the answer", "Our search walks stored edges, but exhaustively instead of with a learned or LLM policy"],
    ["RoG [7]", "Relation paths as faithful, interpretable evidence for an answer", "Reasoning results [P1..] passed to the LLM and shown to the user"],
    ["RAG [9], survey [10]", "Retrieve at query time, then generate", "LLM_Application pipeline (section 13)"],
    ["KAPING [11]", "Verbalise retrieved triples as statements in the prompt", "Numbered facts [F1..] in the grounded prompt"],
    ["Hallucination survey [13], FActScore [14]", "Unsupported claims; atomic-fact checking", "Strict prompt, citation check, key-fact scoring in section 14"],
    ["IDF [15], SKOS [16]", "Rare words matter more; standard alternative labels", "Entity linking with skos:altLabel and IDF weights"],
    ["OWL 2 mapping [17]", "Axiom annotations on single triples", "Official requirement wording quoted by the application"],
], [4.2, 6.0, 6.8], size=8)

doc.add_page_break()
doc.add_heading("12. Modern KG reasoning: multi-hop path reasoner (Option C)", 1)
doc.add_heading("12.1 Method", 2)
para("Multi_Hop_Reasoning/reasoner.py loads the explicit object-property edges of 14 properties from GraphDB (with inference off), plus labels, types, "
     "age limits and the Islamabad-address flags. It answers five kinds of question, each a relation-path template executed by graph search:", size=10)
table(["Task", "Template (relation path)", "Search", "Output"], [
    ["prerequisites S", "(requiresDocument / issuedBy | hasPrerequisiteService)+ from S", "depth-first, all simple paths", "every prerequisite service with its full path; order = how many prerequisites each step has itself"],
    ["dependents S", "the same template, reversed", "run from every service", "services that cannot be obtained without S, with paths"],
    ["plan C S", "missing mandatory document -> issuedBy -> its own requirements, recursively", "closed-world, depth-first", "ordered steps for citizen C, documents held (also through countsAs), documents still missing, age and address problems"],
    ["connect X Y", "any stored edge, in either direction", "breadth-first, shortest paths", "up to five shortest connections; the city node is not used as a shortcut"],
    ["authority A", "providedBy / partOf*, plus prerequisite chains and document groups (requiresDocument / countsAs- / issuedBy)", "set expansion", "services A provides and services that need a document from them"],
], [2.4, 5.6, 3.2, 5.8], size=8)
para("Every edge of a returned path is a stored (explicit) triple. The conclusion drawn from a path, for example 'IDP depends on birth registration', "
     "is a logically inferred fact: the same cp:dependsOn statements are entailed by the property chain and transitivity in OWL 2 RL, and the plans apply "
     "the closed-world rule of section 5.6. The reasoner never predicts a link: nothing it returns is a guess or a score-based prediction, so no output "
     "needs a 'predicted' label.", size=10)
doc.add_heading("12.2 Representative inputs and outputs", 2)
examples = (REASONING / "examples.txt").read_text(encoding="utf-8").split("\n\n")
for block in examples[:3]:
    if block.strip():
        code(block.strip(), size=7)
figure(SHOTS / "app_reasoner_plan.png", "The reasoner tab of the application: a step-by-step plan for Ayesha (17) to get a learner permit; the age rule blocks the CNIC step.", 16.5)
doc.add_heading("12.3 Evaluation and validation", 2)
para("A benchmark of template questions was generated for every service and authority. The gold answers come from an independent mechanism: "
     "GraphDB's OWL 2 RL inference (cp:dependsOn) and SPARQL property paths. A one-hop baseline that only follows the documents a service requires "
     "directly shows what multi-hop search adds.", size=10)
table(["Template", "Questions", "Count", "Reasoner exact match", "Reasoner F1", "One-hop exact match", "One-hop recall", "One-hop F1"],
      [[r["template"], r["questions"], r["count"], r["reasoner_exact_match"], r["reasoner_f1"], r["one_hop_exact_match"], r["one_hop_recall"], r["one_hop_f1"]]
       for r in reasoner_summary], [4.6, 2.2, 1.2, 2.0, 1.6, 2.0, 1.7, 1.7], size=8)
bullets([
    f"The reasoner's answers equal the OWL 2 RL / SPARQL answers on all {reasoner_summary[-2]['count']} questions. On the {reasoner_summary[-1]['count']} questions whose answer needs more than one hop, the one-hop baseline is never fully right and finds {float(reasoner_summary[-1]['one_hop_recall']):.0%} of the answers.",
    f"Path validity: all {validity['distinct_path_edges']} distinct edges used in the returned paths are explicit triples in GraphDB.",
    f"Citizen plans agree with rule R1 on {r1_agree} of {len(r1)} citizen goals.",
    "The whole benchmark runs in about 0.2 seconds, because the graph is small and the search only follows stored edges.",
], size=9.5)

doc.add_page_break()
doc.add_heading("13. Knowledge-grounded LLM application", 1)
doc.add_heading("13.1 Architecture", 2)
figure(SHOTS / "architecture.png", "Question answering grounded in the knowledge graph: linking, retrieval at query time, reasoning paths, generation with citations.", 17.0)
bullets([
    ("Entity linking (linking.py). ", "The question is lower-cased, split into words and normalised ('license' -> 'licence', 'G-11' -> 'g11'). Every rdfs:label and skos:altLabel of the services, documents, authorities, offices, areas and citizens, and of the specific classes, is scored by the share of its words that appear in the question, weighting rare words more (IDF). Entities scoring at least 0.6 are linked; class names must appear as a phrase."),
    ("Retrieval (retrieval.py). ", "For each linked entity, one SPARQL query collects its facts with inference on and the same query runs with inference off; a fact found only with inference is labelled 'inferred'. For services it adds the official wording of each requirement, the issuing service of each required document, the members of document groups, and the opening hours, address and area of each service point; source URLs are always included. Citizens get a closed-world eligibility check or a plan; authorities get the services that involve them."),
    ("Reasoning results. ", "The multi-hop reasoner adds prerequisite paths (with the order of the steps), plans, dependents and connections as numbered results [P1..]."),
    ("Generation (pipeline.py, llm.py). ", "The question and the numbered facts go to Gemini with the system prompt in LLM_Application/prompts/grounded_system.txt: answer only from the facts, cite their IDs, never guess fees, documents, offices, ages or dates, and say plainly what the graph does not contain. Temperature is 0."),
    ("Insufficient evidence. ", "If nothing is linked or retrieved, the application answers that the graph has no matching facts without calling the LLM. If facts are retrieved but do not cover the question, the prompt requires the model to name the missing part."),
    ("Checks and display. ", "Every cited ID is checked against the retrieved ones. The Streamlit app shows the generated answer, the cited facts with their knowledge type, the reasoning paths, the official sources, the linked entities, all retrieved facts and the exact prompt, and can show the LLM-only answer side by side."),
], size=9.5)
doc.add_heading("13.2 The application running", 2)
figure(SHOTS / "app_idp_grounded.png", "Answering CQ2: the answer cites reasoning results [P1..P5]; each result shows the inferred conclusion and the stored facts of its path.", 16.5)
figure(SHOTS / "app_ayesha_plan.png", "Answering a citizen question: missing documents, issuing services and the age limit, with cited facts and the plan.", 16.5)
figure(SHOTS / "app_insufficient.png", "A question outside the graph (arms licence): the application says the evidence is insufficient instead of guessing.", 16.5)

doc.add_page_break()
doc.add_heading("14. LLM-only vs KG-grounded evaluation", 1)
doc.add_heading("14.1 Setup", 2)
bullets([
    "Ten of the original competency questions, including the multi-hop and inference-dependent ones: CQ1, CQ2, CQ4, CQ5, CQ6, CQ7, CQ8, CQ11, CQ13 and CQ15, phrased as a resident would ask them (citizen questions name the citizen's age and documents, so both settings get the same information).",
    f"Setting A (LLM only) and setting B (LLM + knowledge graph) use the same model ({run['model']}), temperature 0 and the same output limit. A's system prompt asks for an accurate answer and to say when it is unsure; B's prompt adds the retrieved facts and the grounding rules.",
    "Expected answers were taken from the verified query results and the saved official pages (Evaluation/questions.csv). Each question has key facts. Correct means every key fact and no claim that contradicts the expected answer. Unsupported claims are specific statements (documents, fees, offices, ages, procedures) that the official sources do not support; they were checked against the saved pages and, for the URLs, by requesting them. Evidence available means the answer can be traced to retrieved graph facts.",
    f"The recorded answers (run of {run['run_at'][:10]}) are in Evaluation/results/answers.json; the judgments with notes are in Evaluation/judgments.csv; the full answers are in Appendix D.",
], size=9.5)
doc.add_heading("14.2 Results for the 10 questions", 2)
comparison_rows = []
for j in judgments:
    q = questions[j["id"]]
    part_a, _, part_b = j["notes"].partition(" B: ")
    part_a = part_a.replace("A: ", "", 1)
    comparison_rows.append([f"{q['id']} ({q['original_cq']})\n{q['question']}", q["expected_answer"], part_a[:1].upper() + part_a[1:],
                            part_b[:1].upper() + part_b[1:],
                            f"{j['correct_llm_only']} / {j['correct_grounded']}", f"{j['evidence_llm_only']} / {j['evidence_grounded']}"])
table(["CQ / question", "Expected answer", "LLM only (A)", "KG-grounded (B)", "Correct? A / B", "Evidence available? A / B"],
      comparison_rows, [3.6, 3.6, 3.5, 2.9, 1.6, 1.8], size=6.8, split_rows=True)
para("The answer columns summarise each recorded answer and what was wrong with it; Appendix D gives every answer word for word.", italic=True, size=8.5, color=GREY)
table(["Question", "Key facts", "Key facts A", "Key facts B", "Unsupported claims A", "Unsupported claims B"],
      [[j["id"], j["key_facts_total"], j["key_facts_llm_only"], j["key_facts_grounded"], j["unsupported_claims_llm_only"], j["unsupported_claims_grounded"]] for j in judgments],
      [2.6, 2.2, 2.6, 2.6, 3.4, 3.4], size=8)
table(["Measure", "LLM only (A)", "LLM + knowledge graph (B)"], [
    ["Correct answers", f"{evaluation['correct_llm_only']} / 10", f"{evaluation['correct_grounded']} / 10"],
    ["Key facts covered", f"{evaluation['key_facts_llm_only']} / {evaluation['key_facts_total']}", f"{evaluation['key_facts_grounded']} / {evaluation['key_facts_total']}"],
    ["Unsupported or hallucinated claims", evaluation["unsupported_claims_llm_only"], evaluation["unsupported_claims_grounded"]],
    ["Answers with traceable evidence", f"{evaluation['evidence_llm_only']} / 10", f"{evaluation['evidence_grounded']} / 10"],
], [6.0, 5.5, 5.5], size=9)
figure(SHOTS / "app_fees_compare.png", "The same question asked with and without the graph (CQ8 fees). Without the graph the model gives a wrong learner-permit fee; with it, every fee is cited.", 16.5)
doc.add_heading("14.3 Discussion", 2)
bullets([
    ("Did the LLM hallucinate? ", "Yes. Without the graph it gave wrong fees (passport Rs 4,500, learner permit Rs 600), a passport URL whose host does not resolve, offices that the sources do not list (a CFC in G-6/4, an Excise office in H-8/4), extra documents (photographs, a marriage certificate) and wrong eligibility (a domicile without the affidavit). "
     f"In total it made {evaluation['unsupported_claims_llm_only']} unsupported claims."),
    ("Did grounding improve correctness? ", f"Yes, from {evaluation['correct_llm_only']} to {evaluation['correct_grounded']} correct answers and from {evaluation['key_facts_llm_only']} to {evaluation['key_facts_grounded']} of {evaluation['key_facts_total']} key facts, with {evaluation['unsupported_claims_grounded']} unsupported claims. The largest gains are on the questions that need the graph's reasoning: prerequisite chains (CQ-02), closed-world eligibility (CQ-04), the age limit inherited through the CNIC (CQ-05), reverse dependencies (CQ-06), aggregation over the fee table (CQ-08) and the inferred 24/7 class (CQ-10)."),
    ("Could the answers be traced? ", "Every grounded answer cites retrieved facts or reasoning results, and every cited ID existed. LLM-only answers cannot be traced to anything."),
    ("Was the LLM alone ever as good? ", "Partly. It came close on general document questions (CQ-03: 8 of 9 documents) and knew that a first CNIC is free, but none of its answers was fully correct. On CQ-10 it said it was not sure, which is the appropriate behaviour when knowledge is missing, but it gave no answer."),
    ("When did grounding not help? ", "In the first run the grounded CQ-05 answer claimed that ITP issues the medical certificate, by over-reading a fact about the learner permit; the citation check could not catch it because the cited ID existed. The final run answered the same question correctly, which shows that the generation step still varies."),
], size=9.5)
doc.add_heading("14.4 First run and correction", 2)
first_correct_b = sum(j["correct_grounded"] == "Yes" for j in first_judgments)
first_correct_a = sum(j["correct_llm_only"] == "Yes" for j in first_judgments)
first_unsupported_a = sum(int(j["unsupported_claims_llm_only"]) for j in first_judgments)
para(f"The first run scored {first_correct_a}/10 for the LLM alone and {first_correct_b}/10 for the grounded system, with {first_unsupported_a} unsupported claims for the "
     "LLM alone. After it, we found that our expected answer for CQ-09 was incomplete (21 services instead of 24), corrected the expected answer and the "
     "reasoner, and re-ran all 20 answers. Both runs and both sets of judgments are kept in Evaluation/results, so the change can be checked.", size=9.5)

doc.add_heading("15. Explainability and provenance", 1)
para("For three answers from the evaluation, the tables separate explicit knowledge (stored triples), inferred knowledge (derived by the OWL 2 RL "
     "reasoner or the multi-hop reasoner) and generated text (written by the LLM). The knowledge type comes from running each retrieval query with "
     "inference on and off.", size=10)


def path_blocks(prompt):
    blocks, current = {}, None
    for line in prompt.splitlines():
        found = re.match(r"\[(P\d+)\] \((.*?)\) (.*)", line)
        if found:
            current = found.group(1)
            blocks[current] = [found.group(2), found.group(3)]
        elif current and line.startswith("    "):
            blocks[current].append(line.strip())
    return blocks


def fact_lines(prompt, needle):
    return [line for line in prompt.splitlines() if line.startswith("[F") and needle in line]


for number, (qid, intro) in enumerate([
    ("CQ-02", "A multi-hop answer: every step of the IDP chain comes from a reasoning result whose conclusion is inferred and whose path is stored."),
    ("CQ-05", "A citizen answer that combines stored requirements, an inferred inverse fact and an age rule reached through the CNIC."),
    ("CQ-10", "An answer that joins stored service-point facts with the inferred class RoundTheClockServicePoint."),
], start=1):
    record = answers[qid]
    doc.add_heading(f"15.{number} {questions[qid]['question']}", 2)
    para(intro, size=9.5)
    evidence_rows = []
    blocks = path_blocks(record["prompt"])
    for item in record["cited_evidence"]:
        if item["id"].startswith("P"):
            block = blocks.get(item["id"], [item["knowledge"], item["fact"]])
            evidence_rows.append([item["id"], "\n".join(block[1:])[:700], block[0]])
        else:
            evidence_rows.append([item["id"], item["fact"], item["knowledge"]])
    if qid == "CQ-10":
        for line in fact_lines(record["prompt"], "Round-the-clock service point"):
            found = re.match(r"\[(F\d+)\] \((.*?)\) (.*)", line)
            if found and ("Cascade" in line or "F-6" in line):
                evidence_rows.append([found.group(1) + " (retrieved)", found.group(3), found.group(2)])
    table(["ID", "Retrieved graph fact or reasoning path", "Knowledge type"], evidence_rows, [2.2, 11.6, 3.2], size=7.5)
    para("Generated text (LLM answer, citing the IDs above):", bold=True, size=9)
    code(record["grounded_answer"].strip(), size=7.5)
    urls = sorted({line.split(" | ")[-1] for line in record["prompt"].splitlines() if " | URL | " in line})
    if urls:
        para("Official sources retrieved with the facts: " + "; ".join(urls), size=8.5, color=GREY)

doc.add_heading("16. Limitations", 1)
bullets([
    "The graph covers 26 services and was collected on 13 November 2026; fees and procedures change, so answers are only as current as the saved pages.",
    "Entity linking is lexical; a paraphrase with no matching alias is not linked, and the question then gets an 'insufficient evidence' answer even when the graph has the facts.",
    "The citation check confirms that a cited ID was retrieved, not that it supports the sentence; one unsupported inference appeared in the first evaluation run.",
    "Answers vary between runs even at temperature 0, and the evaluation uses one small model (gemini-3.5-flash-lite) because the larger models were overloaded; ten questions are a small sample, and the judgments were made against our own expected answers.",
    "Retrieval passes up to 180 facts per question; very broad questions would need ranking of facts rather than collecting all of them.",
    "The reasoner follows stored edges only; it does not predict missing links, so a gap in the data stays a gap.",
], size=9.5)

doc.add_heading("17. Repository, demonstration and reproduction", 1)
bullets([
    ("Repository: ", f"{REPO_URL} (private; the instructor has been added as a collaborator)."),
    ("Submitted version: ", f"commit {head}."),
    ("Demonstration video: ", VIDEO_URL),
    ("How to run: ", "the README gives the prerequisites, the dependencies (requirements.txt), the setup with a .env file (a sample without keys is in .env.example), the data preparation and every command. Appendix A lists the commands."),
], size=10)

doc.add_heading("References", 1)
references = [
    "A. Hogan, E. Blomqvist, M. Cochez et al., \"Knowledge Graphs,\" ACM Computing Surveys, vol. 54, no. 4, art. 71, 2021. https://doi.org/10.1145/3447772",
    "W3C, \"OWL 2 Web Ontology Language Profiles (Second Edition),\" W3C Recommendation, 11 December 2012 (section 4, OWL 2 RL). https://www.w3.org/TR/owl2-profiles/",
    "W3C, \"SPARQL 1.1 Query Language,\" W3C Recommendation, 21 March 2013 (section 9, property paths). https://www.w3.org/TR/sparql11-query/",
    "N. Lao, T. Mitchell and W. W. Cohen, \"Random Walk Inference and Learning in A Large Scale Knowledge Base,\" in Proc. EMNLP, 2011, pp. 529-539. https://aclanthology.org/D11-1049/",
    "Y. Sun, J. Han, X. Yan, P. S. Yu and T. Wu, \"PathSim: Meta Path-Based Top-K Similarity Search in Heterogeneous Information Networks,\" Proc. VLDB Endowment, vol. 4, no. 11, pp. 992-1003, 2011. https://www.vldb.org/pvldb/vol4/p992-sun.pdf",
    "R. Das, S. Dhuliawala, M. Zaheer et al., \"Go for a Walk and Arrive at the Answer: Reasoning Over Paths in Knowledge Bases using Reinforcement Learning,\" in Proc. ICLR, 2018. https://arxiv.org/abs/1711.05851",
    "L. Luo, Y.-F. Li, G. Haffari and S. Pan, \"Reasoning on Graphs: Faithful and Interpretable Large Language Model Reasoning,\" in Proc. ICLR, 2024. https://arxiv.org/abs/2310.01061",
    "J. Sun, C. Xu, L. Tang et al., \"Think-on-Graph: Deep and Responsible Reasoning of Large Language Model on Knowledge Graph,\" in Proc. ICLR, 2024. https://arxiv.org/abs/2307.07697",
    "P. Lewis, E. Perez, A. Piktus et al., \"Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks,\" in Proc. NeurIPS, 2020. https://arxiv.org/abs/2005.11401",
    "S. Pan, L. Luo, Y. Wang, C. Chen, J. Wang and X. Wu, \"Unifying Large Language Models and Knowledge Graphs: A Roadmap,\" IEEE Trans. Knowledge and Data Engineering, vol. 36, no. 7, pp. 3580-3599, 2024. https://doi.org/10.1109/TKDE.2024.3352100",
    "J. Baek, A. F. Aji and A. Saffari, \"Knowledge-Augmented Language Model Prompting for Zero-Shot Knowledge Graph Question Answering,\" in Proc. 1st Workshop on Natural Language Reasoning and Structured Explanations (ACL), 2023. https://arxiv.org/abs/2306.04136",
    "D. Edge, H. Trinh, N. Cheng et al., \"From Local to Global: A Graph RAG Approach to Query-Focused Summarization,\" arXiv:2404.16130, 2024. https://arxiv.org/abs/2404.16130",
    "Z. Ji, N. Lee, R. Frieske et al., \"Survey of Hallucination in Natural Language Generation,\" ACM Computing Surveys, vol. 55, no. 12, art. 248, 2023. https://doi.org/10.1145/3571730",
    "S. Min, K. Krishna, X. Lyu et al., \"FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation,\" in Proc. EMNLP, 2023. https://arxiv.org/abs/2305.14251",
    "K. Spärck Jones, \"A Statistical Interpretation of Term Specificity and Its Application in Retrieval,\" Journal of Documentation, vol. 28, no. 1, pp. 11-21, 1972. https://doi.org/10.1108/eb026526",
    "W3C, \"SKOS Simple Knowledge Organization System Reference,\" W3C Recommendation, 18 August 2009. https://www.w3.org/TR/skos-reference/",
    "W3C, \"OWL 2 Web Ontology Language Mapping to RDF Graphs (Second Edition),\" W3C Recommendation, 11 December 2012 (axiom annotations). https://www.w3.org/TR/owl2-mapping-to-rdf/",
    "Ontotext, \"GraphDB 10.8 Documentation: Reasoning and rule sets.\" https://graphdb.ontotext.com/documentation/10.8/",
    "Google, \"Gemini API documentation.\" https://ai.google.dev/gemini-api/docs",
]
for number, text in enumerate(references, start=1):
    para(f"[{number}] {text}", size=9, after=2)

doc.add_page_break()
doc.add_heading("Appendix A. How to reproduce", 1)
para("Requirements: Python 3.10 or newer, GraphDB 10.x (Free) running at http://localhost:7200, and a Gemini API key in .env for the application "
     "and the evaluation. Run the commands from the top folder of the repository; the README explains each step.", size=10)
code("pip install -r requirements.txt\n"
     "copy .env.example .env            (then add GEMINI_API_KEY)\n"
     "python RDF_Knowledge_Graph/build_kg.py\n"
     "curl -X POST http://localhost:7200/rest/repositories -F config=@RDF_Knowledge_Graph/graphdb_repository_config.ttl\n"
     "curl -X POST http://localhost:7200/repositories/civicpath-isb/statements -H \"Content-Type: text/turtle\" --data-binary @RDF_Knowledge_Graph/civicpath_kg.ttl\n"
     "python SPARQL_Queries/run_queries.py\n"
     "python Visualization/make_visualizations.py\n"
     "python -m Multi_Hop_Reasoning.reasoner prerequisites IDP\n"
     "python -m Multi_Hop_Reasoning.evaluate_reasoner\n"
     "python -m streamlit run LLM_Application/app.py\n"
     "python -m Evaluation.run_comparison\n"
     "python -m Evaluation.summarize")
doc.add_heading("Appendix B. SPARQL query text", 1)
for path in sorted(QUERIES.glob("Q*.rq")) + sorted((QUERIES / "rules").glob("*.rq")):
    text = path.read_text(encoding="utf-8")
    body = "\n".join(line for line in text.splitlines() if not line.startswith("PREFIX"))
    para(path.name, bold=True, size=9.5, after=1).paragraph_format.keep_with_next = True
    code(body.strip())
para("Every query file starts with the prefixes cp:, svc:, doc:, auth:, off:, area:, ctz:, src: and rdfs: (omitted above).", italic=True, size=9, color=GREY)
doc.add_heading("Appendix C. Prompts", 1)
for name in ["grounded_system.txt", "llm_only_system.txt"]:
    para(f"LLM_Application/prompts/{name}", bold=True, size=9.5, after=1).paragraph_format.keep_with_next = True
    code((ROOT / "LLM_Application" / "prompts" / name).read_text(encoding="utf-8").strip())
para("The grounded prompt is followed by 'Question: ...' and the numbered facts and reasoning results; the LLM-only setting sends the question alone.", size=9.5)
doc.add_heading("Appendix D. Recorded answers of the final evaluation run", 1)
para(f"Model {run['model']}, temperature 0, run of {run['run_at']}. A = LLM only, B = LLM + knowledge graph.", size=9.5)
for qid in sorted(answers):
    record = answers[qid]
    doc.add_heading(f"{qid}: {record['question']}", 3)
    para("A. LLM only", bold=True, size=9, after=1).paragraph_format.keep_with_next = True
    code(record["llm_only_answer"].strip(), size=7)
    para("B. LLM + knowledge graph", bold=True, size=9, after=1).paragraph_format.keep_with_next = True
    code(record["grounded_answer"].strip(), size=7)

doc.save(OUT)
print("written", OUT)
