import csv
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
OUT = ROOT / "Report" / "AI3001_Iteration1_CivicPath-ISB_Report.docx"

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


def short(value):
    for long, prefix in PREFIXES:
        value = value.replace(long, prefix)
    return value


def read_csv(name):
    with open(RESULTS / name, encoding="utf-8", newline="") as fh:
        return list(csv.reader(fh))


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
footer.text = "AI-3001 KRR | Iteration 1 | CivicPath-ISB (krr-41-civicpath_isb) | Samran Ahmad 24I-3013, Syed Saram Mustafa 24I-0001, Abdul Ghafoor 24I-0118"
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


def rich(parts):
    p = doc.add_paragraph()
    for text, style in parts:
        run = p.add_run(text)
        run.bold = "b" in style
        run.italic = "i" in style
        if "c" in style:
            run.font.name = "Consolas"
            run.font.size = Pt(9)
    return p


def bullets(items, style="List Bullet"):
    for item in items:
        p = doc.add_paragraph(style=style)
        if isinstance(item, tuple):
            r = p.add_run(item[0])
            r.bold = True
            p.add_run(item[1])
        else:
            p.add_run(item)
        p.paragraph_format.space_after = Pt(2)


def shade(cell, hex_color):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def table(headers, rows, widths, size=8.5, mono_cols=()):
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
        cant = OxmlElement("w:cantSplit")
        tr_pr.append(cant)
        if r == 0:
            header_flag = OxmlElement("w:tblHeader")
            tr_pr.append(header_flag)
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


def code(text):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.font.name = "Consolas"
    run.font.size = Pt(7.5)
    p.paragraph_format.space_after = Pt(6)
    p_pr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), "F3F2EE")
    p_pr.append(shd)


def figure(path, caption, width=17.0):
    doc.add_picture(str(path), width=Cm(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    para(caption, italic=True, size=9, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=8)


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

para("AI-3001 Knowledge Representation and Reasoning, Fall 2026", size=11, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=2)
para("Course Project: Iteration 1 (2 to 15 November 2026)", size=11, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=2)
para("Knowledge Graph Construction and Symbolic Reasoning", size=11, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=14)
para("CivicPath-ISB", bold=True, size=26, color=DARK, align=WD_ALIGN_PARAGRAPH.CENTER, after=2)
para("A Knowledge-Grounded Navigator for Government Services in Islamabad", size=14, color=DARK, align=WD_ALIGN_PARAGRAPH.CENTER, after=16)
table(["Team ID", "Members (names and IDs)", "Section", "Selected domain"],
      [["krr-41-civicpath_isb", "Samran Ahmad (24I-3013)\nSyed Saram Mustafa (24I-0001)\nAbdul Ghafoor (24I-0118)", "AI-B",
        "Smart City: Islamabad government services"]],
      [3.3, 5.6, 1.6, 6.5], size=9.5)
para("Instructor: Ms. Mehreen Javaid        Submission: 15 November 2026", size=10, align=WD_ALIGN_PARAGRAPH.CENTER, after=10)

para("At a glance", bold=True, size=11, color=DARK)
table(["Item", "Iteration 1 requirement", "Delivered"], [
    ["Competency questions", "12 to 15 (4 multi-hop, 2 inference, 2 aggregation/filtering, 2 hard for an LLM)", "15 (6 multi-hop, 5 inference, 5 aggregation/filtering, 4 hard for an LLM)"],
    ["Ontology", "10 classes, 8 properties, 3 reasoning constructs", "39 classes (34 asserted + 5 defined), 20 object + 23 datatype properties, 9 kinds of reasoning construct; OWL 2 DL, consistent under HermiT"],
    ["Knowledge graph", "500 meaningful triples", f"{explicit_n:,} triples written by us ({tbox_n} T-Box + {abox_n:,} A-Box) from 26 official pages"],
    ["Graph store", "GraphDB, visualization, import check", f"GraphDB 10.8 repository with the OWL2-RL ruleset; {explicit_n:,} explicit = file; {inferred_n:,} inferred; 5 figures"],
    ["SPARQL", "8 queries covering 7 features", "15 CQ queries + 6 inference queries + 1 rule + 2 checks, all with saved results"],
    ["Inference", "3 inferred facts, explicit -> rule -> inferred", "6 schema inferences + 1 rule, each shown with inference on and off"],
], [3.0, 6.0, 8.0], size=8.5)
doc.add_page_break()
para("Contents", bold=True, size=13, color=DARK)
toc()
doc.add_page_break()

doc.add_heading("1. Progress report", 1)
doc.add_heading("1.1 Completed work", 2)
bullets([
    ("Competency questions: ", "15 questions with a CQ-to-KG mapping table (sections 3 and 4)."),
    ("Ontology: ", "T-Box in Turtle and RDF/XML with class and property hierarchies, a property chain, transitive and inverse properties, five defined classes and disjointness/cardinality constraints. Checked with the OWL API (OWL 2 DL profile: yes) and HermiT 1.4.3 (consistent). Section 5."),
    ("Dataset: ", "26 official pages from NADRA, DGI&P, ICT Administration and Islamabad Police (with Islamabad Traffic Police), saved as source material and cleaned into 9 CSV tables in which every row points to its source page. Section 6."),
    ("Knowledge graph: ", f"build_kg.py converts the CSV tables to RDF: {abox_n:,} instance triples and {tbox_n} ontology triples ({explicit_n:,} in total) about 26 services, 67 document types, 21 service points, 8 authorities, 18 places, 26 source pages and 10 synthetic citizens."),
    ("GraphDB: ", f"repository civicpath-isb with the OWL2-RL ruleset and consistency checking; the {explicit_n:,} explicit statements match the file exactly and the reasoner adds {inferred_n:,}. Section 7."),
    ("SPARQL and inference: ", "15 CQ queries, 6 inference demonstrations, 1 eligibility rule and 2 data checks, all run by run_queries.py with their results saved to Results/. Sections 9 and 10."),
    ("Visualization: ", "five figures (dependency network, IDP chain, class hierarchy, document acceptance matrix, explicit vs inferred statements). Section 8."),
])
doc.add_heading("1.2 Not yet done (planned for later iterations)", 2)
bullets([
    "The modern reasoning component (Option C, multi-hop path reasoner) and the LLM application with the LLM-only vs knowledge-grounded experiment belong to later milestones and have not been started.",
    "Some fees are not published by the authorities (International Driving Permit, Juvenile Card, vehicle registration, lost-passport re-issue). They are left empty rather than guessed; queries use OPTIONAL so the gaps stay visible.",
    "The per-requirement notes (for example 'at least one year old') are kept in requirements.csv but not yet in RDF, because attaching a note to a single triple needs reification or RDF-star.",
    "The 42-day wait between learner permit and driving test is stored (waitingPeriodDays) but not yet checked, because citizen profiles do not record issue dates.",
])
doc.add_heading("1.3 Issues faced and how we handled them", 2)
bullets([
    ("NADRA blocks automated downloads. ", "Its pages were read in a normal browser and the relevant text was copied into nadra_pages.txt together with the URL and the access date."),
    ("The Islamabad Traffic Police licensing pages are offline ", "(404), and the new DLIMS portal did not respond. We used the official pages saved by the Internet Archive. Their requirements are images in Urdu, which we transcribed and translated (itp_archived_translation.txt)."),
    ("Official sources disagree. ", "The Police Khidmat Markaz list still shows learner permits at the counters, but the police announcement of 18 October 2026 moved learner permits, renewals and duplicates online. We followed the newer announcement and recorded the conflict."),
    ("Our own registration text was wrong. ", "We had written that a first CNIC needs a B-Form. NADRA's page says it needs a verified computerised birth certificate and a parent's CNIC number, so the graph follows NADRA. This is exactly the kind of error the project is meant to prevent."),
    ("'Either/or' requirements ", "(for example 'updated CRC or Juvenile Card', or proof-of-residence lists that differ by service) do not fit a single requiresDocument triple. We modelled each list as a DocumentGroup and linked the accepted documents to it with the transitive countsAs property."),
    ("Two different documents are both called 'Form-B'. ", "Islamabad Traffic Police's Medical Form-B is not NADRA's B-Form (CRC). They are separate documents (doc:MedicalCertificate and doc:CRC)."),
    ("A copy-paste error on an official page. ", "The death-registration fee text repeats 'depending on age of child' from the birth-certificate page. The fee is kept and the oddity is noted in feeNote."),
    ("HermiT rejected xsd:date ", "because it is not in the OWL 2 datatype map. Access dates use xsd:dateTime instead, so the ontology stays in OWL 2 DL and Protege's reasoner accepts it."),
])
doc.add_heading("1.4 Contribution of each member", 2)
table(["Member", "Responsible for (and presents in the review)"], [
    ["Samran Ahmad (24I-3013)", "T-Box design: class and property hierarchies, domains and ranges, the property chain, defined classes and constraints; URI design; Protege model and HermiT validation (OWL 2 DL, consistency)"],
    ["Syed Saram Mustafa (24I-0001)", "Knowledge acquisition and the A-Box: extracting facts from the official sources (including the Urdu ITP pages) and representing them as RDF individuals with build_kg.py; the document taxonomy (DocumentGroups and the transitive countsAs property for 'either/or' requirements); provenance links (documentedIn, SourcePage); synthetic citizen profiles; presents Inference 3"],
    ["Abdul Ghafoor (24I-0118)", "GraphDB repository with OWL2-RL reasoning, loading and import checks; SPARQL queries Q01 to Q15 and eligibility rule R1; inference examples; visualizations"],
    ["All three", "Competency questions, CQ-to-KG mapping and this report; each member can explain the whole pipeline"],
], [5.0, 12.0], size=9)
para("Use of AI tools (brief section 17): Claude (Anthropic) was used as an aid while writing code, SPARQL queries and parts of this report. "
     "The team checked every source page, figure and query result, and acknowledges this use here.", italic=True, size=9.5, color=GREY)

doc.add_heading("2. Problem and scope", 1)
para("Residents of Islamabad often make repeated trips to government offices because the requirements for everyday services are spread across "
     "separate NADRA, DGI&P, ICT Administration and Islamabad Police websites, and because services depend on each other through the documents they "
     "issue: a passport needs a CNIC, a first CNIC needs a birth certificate, an International Driving Permit needs a driving licence, which needs a "
     "learner permit, which needs a CNIC showing an Islamabad address. CivicPath-ISB represents these services, their requirements, fees, offices and "
     "rules as a knowledge graph so that the question 'what must I do first, and can I apply now?' can be answered and explained.")
para("Scope of Iteration 1: 26 services from 4 top-level authorities, 67 document types, 21 service points (17 offices and 4 online portals) in 17 "
     "areas of Islamabad, and 10 synthetic citizen profiles used to test eligibility. No real personal data is used.")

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
    ("CQ13", "Service, Document, Authority", "providedBy, requiresDocument, issuedBy", "UNION of two patterns; path issuedBy/providedBy"),
    ("CQ14", "CNICDependentService, OnlineService, FreeService", "dependsOn, availableAt, normalFeePKR", "Defined classes (owl:hasValue, owl:someValuesFrom) on inferred properties"),
    ("CQ15", "RoundTheClockServicePoint, Area", "offersService (inverse of availableAt), open24x7, locatedIn", "Defined class with owl:hasValue true, plus owl:inverseOf"),
]
table(["CQ", "Classes", "Properties", "Rules / graph paths"], [list(m) for m in mapping], [1.2, 4.3, 5.2, 6.3], size=8)

doc.add_heading("5. Knowledge representation design", 1)
doc.add_heading("5.1 T-Box and A-Box", 2)
para(f"The T-Box (Ontology/civicpath_ontology.ttl, {tbox_n} triples) holds the vocabulary: 39 classes, 20 object properties, 23 datatype properties, "
     f"their domains, ranges and characteristics, five defined classes and the constraints. The A-Box (RDF_Knowledge_Graph/civicpath_instances.ttl, "
     f"{abox_n:,} triples) holds the 176 individuals generated from the CSV tables: services, documents, authorities, service points, places, source "
     "pages and synthetic citizens. RDF_Knowledge_Graph/civicpath_kg.ttl combines both for loading into GraphDB; civicpath_kg.owl is the same graph in "
     "RDF/XML for Protege.")
figure(FIGS / "fig3_ontology_class_hierarchy.png", "Figure 1. Class hierarchy (rdfs:subClassOf) and the five defined classes whose members are inferred.", 15.5)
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
     "in SPARQL with FILTER NOT EXISTS. The positive inferences (dependencies, document categories, defined classes) stay in OWL, where the reasoner "
     "derives them once for every query.")

doc.add_heading("6. Dataset and knowledge graph construction", 1)
doc.add_heading("6.1 Original sources", 2)
with open(ROOT / "Dataset" / "clean" / "sources.csv", encoding="utf-8", newline="") as fh:
    sources = list(csv.DictReader(fh))
table(["Source", "Kind", "URL"], [[s["title"], s["kind"], s["url"]] for s in sources], [6.0, 3.6, 7.4], size=7)
para("All pages were accessed on 13 November 2026. The saved copies (HTML, images and copied text) are in Dataset/source_pages.", size=9.5)
doc.add_heading("6.2 Cleaning and transformation", 2)
bullets([
    "Collected 26 official pages and saved each one (HTML, image or copied text) with its URL and access date in sources.csv.",
    "NADRA pages were read in a browser and their text copied, because the site blocks automated downloads. Offline ITP pages came from the Internet Archive; their Urdu images were transcribed and translated.",
    "Each fact was entered into one of nine CSV tables (services, requirements, documents, offices, service_offices, authorities, areas, citizens, sources), one row per fact, each linked to a source ID.",
    "Fees became integer rupees: for a range, the lowest value is normalFeePKR and the highest is maxFeePKR; 'free' became 0; unpublished fees were left empty, never guessed. Durations became days (4 weeks = 28); ages became integers (a CRC is for children under 18, so maximumAge 17).",
    "Requirements were split into mandatory (requiresDocument) and conditional (requiresIfApplicable) from the wording on the page ('in case of', 'if').",
    "'Either/or' lists became document groups (11 DocumentGroup individuals) with countsAs links, one group per service-specific list, because the accepted proofs differ by service.",
    "Each document was linked to its main issuing service only, so the dependency chain is unambiguous; renewals and duplicates use renews instead of issues.",
    "Conflicts and errors on official pages were recorded rather than silently fixed (section 1.3).",
    "Ten synthetic citizens were added to exercise the rules; their labels say '(synthetic)'.",
    f"build_kg.py checks every cross-reference (an unknown ID stops the build), then writes the A-Box ({abox_n:,} triples), the merged graph ({explicit_n:,} triples) and RDF/XML copies.",
])
doc.add_heading("6.3 Cleaned tables", 2)
csv_info = [
    ("services.csv", "one row per service: category, authority, fees, processing time, age limits, address rule, validity, sources"),
    ("requirements.csv", "service, document, mandatory or if_applicable, note"),
    ("documents.csv", "document category, issuing service, countsAs targets"),
    ("offices.csv", "service points: category, operator, area, address or URL, opening hours, 24/7 flag, phone"),
    ("service_offices.csv", "which service is available at which service point"),
    ("authorities.csv", "authority category and partOf"),
    ("areas.csv", "sectors and localities, locatedIn Islamabad"),
    ("citizens.csv", "synthetic profiles: age, area, CNIC address flag, documents held, services wanted"),
    ("sources.csv", "official page title, URL, access date, kind, saved copy"),
]
rows = []
for name, desc in csv_info:
    with open(ROOT / "Dataset" / "clean" / name, encoding="utf-8", newline="") as fh:
        rows.append([name, str(sum(1 for _ in csv.reader(fh)) - 1), desc])
table(["File", "Rows", "Contents"], rows, [3.6, 1.4, 12.0], size=8)
doc.add_heading("6.4 URI design", 2)
bullets([
    "All URIs live under http://example.org/civicpath/ (example.org is the reserved placeholder domain; a public version would move to a persistent domain such as w3id.org).",
    "T-Box terms use the hash namespace http://example.org/civicpath/ontology# (prefix cp:), with UpperCamelCase classes (cp:Service) and lowerCamelCase properties (cp:requiresDocument).",
    "A-Box resources use http://example.org/civicpath/resource/{type}/{id}, with one prefix per type: svc:, doc:, auth:, off:, area:, ctz:, src:.",
    "IDs are short, stable keys taken from the CSV (svc:CNIC_New, doc:BirthCertificate, off:PKM_F6, area:G11, src:NADRA_Fees), not from labels, so correcting a label never changes a URI.",
    "The type segment keeps equal names apart: svc:LearnerPermit is the service and doc:LearnerPermit is the document it issues.",
    "Human-readable names are rdfs:label literals; values are typed (xsd:integer fees, xsd:boolean flags, xsd:anyURI links, xsd:dateTime access dates).",
])

doc.add_heading("7. GraphDB loading and verification", 1)
bullets([
    "GraphDB 10.8.14 Free, repository civicpath-isb, ruleset OWL2-RL, consistency checking on (RDF_Knowledge_Graph/graphdb_repository_config.ttl).",
    f"Imported civicpath_kg.ttl. GraphDB reports {explicit_n:,} explicit statements, exactly the number of triples in the file, so nothing was lost or duplicated. The reasoner adds {inferred_n:,} inferred statements.",
    "Loading with consistency checking enabled succeeded, so the data respects the disjointness constraints.",
    "Check C1 (Results/C1_import_checks.csv): every service has a source page, exactly one authority, at least one mandatory document and at least one service point; no resource lacks a label; no service depends on itself.",
    "Check C2 gives the instances per class with inference; the stated counts match the ones printed by build_kg.py.",
    "Cross-check: the same dependency chains and defined-class members were produced by three independent reasoners: GraphDB OWL2-RL, the owlrl Python library and HermiT 1.4.3 (the reasoner inside Protege).",
])
result_table("C1_import_checks.csv", widths=[12.0, 5.0], size=8.5)

doc.add_heading("8. Visualization", 1)
figure(FIGS / "fig1_service_dependency_network.png", "Figure 2. All 26 services in four lanes (one per top-level authority). An arrow means the target service requires a document issued by the source service. The New CNIC is the hub: 16 services need it directly.")
figure(FIGS / "fig2_idp_requirement_chain.png", "Figure 3. The International Driving Permit chain, with the linking documents, fees and service points. Arrows that would overlap are listed under the box as 'also needs'.")
figure(FIGS / "fig4_counts_as_matrix.png", "Figure 4. Where each document is accepted as proof of residence. Hatched cells are inferred by transitivity of countsAs and are not stored.", 15.5)
figure(FIGS / "fig5_explicit_vs_inferred.png", "Figure 5. Explicit and inferred statements per object property in GraphDB. Properties such as dependsOn, issues, provides and offersService exist only through inference.", 15.5)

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

notes = {
    "Q01": ("Q01_passport_documents.csv", "The only mandatory document for an adult is the CNIC. The page also lists four conditional documents (previous passport, employer NOC, foreign passport, police report), stored with cp:requiresIfApplicable. The answer carries its source URL."),
    "Q02": ("Q02_idp_prerequisite_chain.csv", "Five services, none of them stored as dependencies of the IDP: they are derived by the property chain and transitivity. Counting how many of the other steps each service needs gives a valid order: birth registration, then the CNIC, then the learner permit and passport, then the driving licence. With inference off the query returns no rows."),
    "Q03": ("Q03_idp_chain_offices.csv", "A four-hop path from the IDP to areas of Islamabad. The driving test is offered at three Police Khidmat Markaz, two of them open 24/7; the learner permit has been online-only since 19 October 2026."),
    "Q04": ("Q04_vehicle_residence_proof.csv", "Nine documents qualify. The three utility bills qualify only through the 'Utility bill' group, which the property path countsAs+ follows."),
    "Q05": ("Q05_eligible_services_for_C02.csv", "Bilal can apply for six services now. The domicile is not among them because he has no affidavit, and services for minors are excluded by the age rule."),
    "Q06": ("Q06_missing_for_C01_learner_permit.csv", "Ayesha is missing her own CNIC and a medical certificate. The CNIC comes from the New CNIC service, which needs age 18, so she cannot get it yet; the medical certificate has no issuing service in the graph."),
    "Q07": ("Q07_services_needing_cnic_path.csv", "Seventeen services, found with a property path over stored facts only. The reasoner independently classifies the same 17 services as CNICDependentService (Q14), so the path query and the OWL reasoning agree. The character certificate needs a CNIC only through the passport."),
    "Q08": ("Q08_total_fee.csv", "Rs 10,000 in total. A first CNIC is free under normal processing (Rs 0, 15 days), a detail we will test against the LLM-only baseline in a later iteration."),
    "Q09": ("Q09_most_documents.csv", "Vehicle transfer needs the most mandatory documents (7)."),
    "Q10": ("Q10_services_per_authority.csv", "Counting departments through partOf*, Islamabad Police provides 9 services, ICT Administration 8, NADRA 5 and DGI&P 4; servicesWithFee shows how many fees are published."),
    "Q11": ("Q11_cheap_and_fast.csv", "Eight services cost under Rs 1,000 and take at most 7 days. The free new CNIC is not listed because it takes 15 days."),
    "Q12": ("Q12_fees_optional.csv", "OPTIONAL keeps services whose fee is not published (IDP, Juvenile Card, vehicle registration, lost-passport re-issue), so missing data stays visible."),
    "Q13": ("Q13_nadra_involvement_union.csv", "Five services are NADRA's own and sixteen require the CNIC that NADRA issues (CNIC renewal appears in both branches of the UNION)."),
    "Q14": ("Q14_inferred_service_classes.csv", "None of these classes is stated. With inference, 17 services are CNIC-dependent, 12 are online and 2 are free (new CNIC and lost report). With inference off the query returns no rows, because even the type cp:Service is inferred from subclasses."),
    "Q15": ("Q15_24x7_driving_test.csv", "PKM Cascade and PKM F-6. Both the class RoundTheClockServicePoint and the property offersService are inferred."),
}
full = {"Q07": 17, "Q14": 26}
for i, (q, cq) in enumerate(zip(sorted(notes), cqs), start=1):
    file_name, note = notes[q]
    doc.add_heading(f"{q}. {cq[1]}", 3)
    result_table(file_name, max_rows=full.get(q, 10), size=7.5)
    para(note, size=9.5)

doc.add_page_break()
doc.add_heading("10. Inference examples", 1)
para("Each example lists the stored facts, the schema knowledge used, and the inferred fact. The evidence column gives the rows returned by the "
     "same query with GraphDB inference switched on and off (Results/I*.csv and I*_explicit_only.csv).", size=10)
inferences = [
    ("1. Property chain and transitivity",
     "svc:IDP cp:requiresDocument doc:DrivingLicence . doc:DrivingLicence cp:issuedBy svc:DrivingLicence .\nsvc:DrivingLicence cp:requiresDocument doc:LearnerPermit . doc:LearnerPermit cp:issuedBy svc:LearnerPermit .\nsvc:LearnerPermit cp:requiresDocument doc:CNIC . doc:CNIC cp:issuedBy svc:CNIC_New .\nsvc:CNIC_New cp:requiresDocument doc:BirthCertificate . doc:BirthCertificate cp:issuedBy svc:BirthRegistration .",
     "cp:dependsOn owl:propertyChainAxiom ( cp:requiresDocument cp:issuedBy ) .\ncp:dependsOn a owl:TransitiveProperty .",
     "svc:IDP cp:dependsOn svc:DrivingLicence , svc:LearnerPermit , svc:CNIC_New , svc:BirthRegistration , svc:Passport_Adult .",
     "I1_chain_and_transitivity.csv"),
    ("2. Inverse property",
     "doc:CNIC cp:issuedBy svc:CNIC_New .", "cp:issues owl:inverseOf cp:issuedBy .", "svc:CNIC_New cp:issues doc:CNIC .", "I2_inverse_property.csv"),
    ("3. Transitive document categories",
     "doc:ElectricityBill cp:countsAs doc:UtilityBill .\ndoc:UtilityBill cp:countsAs doc:VehicleRegistrationResidenceProof , doc:VehicleTransferResidenceProof .",
     "cp:countsAs a owl:TransitiveProperty .",
     "doc:ElectricityBill cp:countsAs doc:VehicleRegistrationResidenceProof , doc:VehicleTransferResidenceProof .", "I3_transitive_counts_as.csv"),
    ("4. Defined class on an inferred property, plus subclass",
     "svc:Domicile a cp:ResidencyService ; cp:requiresDocument doc:CNIC .\ndoc:CNIC cp:issuedBy svc:CNIC_New .\ndoc:DomicileCertificate cp:issuedBy svc:Domicile .",
     "cp:ResidencyService rdfs:subClassOf cp:Service .\ncp:CNICDependentService owl:equivalentClass ( cp:Service and cp:dependsOn value svc:CNIC_New ) .\ncp:DocumentIssuingService owl:equivalentClass ( cp:Service and cp:issues some cp:Document ) .",
     "svc:Domicile a cp:Service , cp:CNICDependentService , cp:DocumentIssuingService .", "I4_defined_class.csv"),
    ("5. Sub-property and transitive location",
     "ctz:C01 cp:livesIn area:G10 .\narea:G10 cp:locatedIn area:Islamabad .",
     "cp:livesIn rdfs:subPropertyOf cp:locatedIn .\ncp:locatedIn a owl:TransitiveProperty .",
     "ctz:C01 cp:locatedIn area:G10 , area:Islamabad .", "I5_subproperty_and_location.csv"),
    ("6. Stated prerequisite becomes a dependency",
     "svc:VehicleTransfer cp:hasPrerequisiteService svc:VehicleRegistration .\nsvc:VehicleRegistration cp:requiresDocument doc:CNIC .",
     "cp:hasPrerequisiteService rdfs:subPropertyOf cp:dependsOn .\n(plus the chain and transitivity of example 1)",
     "svc:VehicleTransfer cp:dependsOn svc:VehicleRegistration , svc:CNIC_New , svc:BirthRegistration .", "I6_subproperty_prerequisite.csv"),
]
for title, facts, rule, inferred, file_name in inferences:
    doc.add_heading(title, 2)
    on = count_rows(file_name)
    off = count_rows(file_name.replace(".csv", "_explicit_only.csv"))
    table(["Explicit facts (stored)", "Rule / schema knowledge", "Inferred fact (not stored)"], [[facts, rule, inferred]], [6.4, 5.2, 5.4], size=7.5, mono_cols=(0, 1, 2))
    para(f"Evidence: the query returns {on} row(s) with inference on and {off} row(s) with inference off.", size=9.5, color=GREY)
doc.add_heading("7. Rule-based inference (closed world)", 2)
para("Rule R1 (SPARQL_Queries/rules/R1_eligibility_for_wanted_services.rq) checks each citizen's goal against age limits, the Islamabad-address rule, "
     "every mandatory document (accepting group members through countsAs*) and the age limits of the services the goal depends on (through the inferred "
     "dependsOn). It combines OWL inference with closed-world checking.", size=10)
result_table("R1_eligibility_for_wanted_services.csv", max_rows=11, widths=[2.4, 3.4, 2.0, 5.0, 4.2], size=7.5)

doc.add_heading("11. Next steps", 1)
bullets([
    "Iteration 2: the Option C multi-hop path reasoner over this graph (entity linking from a question to graph nodes, path search, and returning each path as evidence), evaluated on CQ2, CQ3, CQ6, CQ7 and CQ13.",
    "Iteration 3: the Gemini-based application that answers with retrieved facts and provenance, and the LLM-only vs knowledge-grounded comparison on 10 of these competency questions.",
    "Data: record the per-requirement notes as RDF-star annotations, add issue dates to test the 42-day learner-permit rule, and re-check fees before the final demo.",
])

doc.add_page_break()
doc.add_heading("Appendix A. How to reproduce", 1)
para("Requirements: Python 3 and GraphDB 10.x (Free) running at http://localhost:7200. Run the commands from the top folder of the submission. "
     "The two curl commands create the repository civicpath-isb with the OWL2-RL ruleset and import the graph; in the GraphDB Workbench the same "
     "is Setup > Repositories > Create new repository, then Import.", size=10)
code("pip install rdflib requests matplotlib\n"
     "python RDF_Knowledge_Graph/build_kg.py\n"
     "curl -X POST http://localhost:7200/rest/repositories -F config=@RDF_Knowledge_Graph/graphdb_repository_config.ttl\n"
     "curl -X POST http://localhost:7200/repositories/civicpath-isb/statements -H \"Content-Type: text/turtle\" --data-binary @RDF_Knowledge_Graph/civicpath_kg.ttl\n"
     "python SPARQL_Queries/run_queries.py\n"
     "python Visualization/make_visualizations.py")
para("Protege: open RDF_Knowledge_Graph/civicpath_kg.owl and start the HermiT reasoner. GraphDB: the '>>' button in the SPARQL editor "
     "switches 'Include inferred data in results' on and off.", size=10)
doc.add_heading("Appendix B. SPARQL query text", 1)
for path in sorted(QUERIES.glob("Q*.rq")) + sorted((QUERIES / "rules").glob("*.rq")):
    text = path.read_text(encoding="utf-8")
    body = "\n".join(line for line in text.splitlines() if not line.startswith("PREFIX"))
    para(path.name, bold=True, size=9.5, after=1).paragraph_format.keep_with_next = True
    code(body.strip())
para("Every query file starts with the prefixes cp:, svc:, doc:, auth:, off:, area:, ctz:, src: and rdfs: (omitted above).", italic=True, size=9, color=GREY)

doc.save(OUT)
print("written", OUT)
