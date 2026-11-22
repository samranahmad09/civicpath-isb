# CivicPath-ISB

A knowledge-grounded navigator for Islamabad government services. It answers questions such as "what must I do
before I can get an International Driving Permit?" or "what is a 17-year-old still missing for a learner permit?"
from an RDF/OWL knowledge graph built from official government pages, and shows the graph facts and reasoning
paths behind every answer.

AI-3001 Knowledge Representation and Reasoning, Fall 2026 (Ms. Mehreen Javaid), team krr-41-civicpath_isb.

| Member | Roll no. | Main components |
|---|---|---|
| Samran Ahmad | 24I-3013 | Ontology (T-Box), HermiT validation, multi-hop path reasoner (Option C) |
| Syed Saram Mustafa | 24I-0001 | Data collection and A-Box, aliases and requirement wording, 10-question evaluation |
| Abdul Ghafoor | 24I-0118 | GraphDB and SPARQL, KG-grounded LLM application |

## What is in the system

```
official pages -> cleaned CSV -> RDF/OWL knowledge graph -> GraphDB (OWL2-RL reasoning) -> SPARQL
               -> multi-hop path reasoner -> retrieval of facts and paths -> Gemini -> answer + evidence
```

- **Knowledge graph**: 26 services, 67 document types, 21 service points, 8 authorities, 18 places, 26 source pages and
  10 synthetic citizens; 2,162 explicit triples (461 T-Box, 1,701 A-Box), to which GraphDB's OWL2-RL ruleset adds about 3,500 inferred ones.
- **Symbolic reasoning**: property chain `requiresDocument o issuedBy -> dependsOn`, transitive `dependsOn`, `countsAs`,
  `locatedIn` and `partOf`, five defined classes, disjointness and cardinality constraints; a closed-world eligibility rule in SPARQL.
- **Modern KG reasoning (Option C, multi-hop)**: `Multi_Hop_Reasoning/reasoner.py` follows stored facts across several
  hops and returns the complete path for each answer (prerequisite chains, step-by-step plans for a citizen,
  services that need a service first, connections between two entities, services that involve an authority).
- **KG-grounded LLM application**: `LLM_Application/` links the words of a question to graph nodes, retrieves facts
  (marked explicit or inferred) and reasoning paths from GraphDB at query time, and asks Gemini to answer only from
  them with citations. Questions the graph cannot answer get an "insufficient evidence" reply instead of a guess.
- **Evaluation**: 10 competency questions asked to the same LLM with and without the graph (`Evaluation/`).

## Repository layout

| Folder | Contents |
|---|---|
| `Dataset/source_pages` | Saved copies of the 26 official source pages (HTML, archived ITP images, NADRA text) and our translation of the Urdu ITP pages |
| `Dataset/clean` | Cleaned dataset: 10 CSV tables, one row per fact, each linked to its source; `aliases.csv` holds everyday names |
| `Ontology` | T-Box in Turtle and RDF/XML; `verify/` holds the OWL 2 DL profile and HermiT consistency check |
| `RDF_Knowledge_Graph` | `build_kg.py` (CSV to RDF), A-Box, merged graph (`civicpath_kg.ttl` / `.owl`), GraphDB repository config |
| `SPARQL_Queries` | 15 competency-question queries, 6 inference demonstrations, eligibility rule R1, import checks, `run_queries.py` |
| `Results` | Output of every query, with and without inference |
| `Visualization` | Knowledge graph figures and the script that draws them |
| `Multi_Hop_Reasoning` | The multi-hop path reasoner, its validation script and results |
| `LLM_Application` | Entity linking, retrieval, prompts, Gemini client, pipeline and the Streamlit app |
| `Evaluation` | The 10 evaluation questions, the comparison runner, recorded answers, judgments and summary |
| `Report` | Report builder and the submitted reports |

## Prerequisites

- Python 3.10 or newer (tested with Python 3.14 on Windows 11)
- GraphDB 10.x Free (tested with 10.8.14). GraphDB 11 refuses queries without a licence file.
- A Gemini API key from Google AI Studio (only for the application and the evaluation)
- Optional: Protégé 5.6 to browse the ontology, and JDK 17 for the HermiT check

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows; on macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # macOS or Linux: cp .env.example .env
```

Open `.env` and put your key after `GEMINI_API_KEY=`. The file is ignored by git; never commit a key.
`.env.example` shows every setting: the Gemini model, the GraphDB address and the repository name.

## Data preparation

1. Build the RDF files from the CSV tables (it stops with a list of errors if a row mentions an unknown ID):

   ```bash
   python RDF_Knowledge_Graph/build_kg.py
   ```

2. Start GraphDB, then create the repository (ruleset OWL2-RL) and import the graph:

   ```bash
   curl -X POST http://localhost:7200/rest/repositories -F config=@RDF_Knowledge_Graph/graphdb_repository_config.ttl
   curl -X POST http://localhost:7200/repositories/civicpath-isb/statements -H "Content-Type: text/turtle" --data-binary @RDF_Knowledge_Graph/civicpath_kg.ttl
   ```

   In the GraphDB Workbench the same is Setup > Repositories > Create new repository (ID `civicpath-isb`,
   ruleset OWL2-RL), then Import > Upload RDF files. After the import the repository should report 2,162 explicit statements.

## Running

Run every command from the top folder of the repository, with GraphDB running.

| Step | Command | Output |
|---|---|---|
| SPARQL queries (inference on and off) | `python SPARQL_Queries/run_queries.py` | `Results/*.csv` |
| Figures | `python Visualization/make_visualizations.py` | `Visualization/*.png` |
| Multi-hop reasoner | `python -m Multi_Hop_Reasoning.reasoner prerequisites IDP` | paths printed |
| Reasoner validation | `python -m Multi_Hop_Reasoning.evaluate_reasoner` | `Multi_Hop_Reasoning/results/` |
| Application | `python -m streamlit run LLM_Application/app.py` | http://localhost:8501 |
| LLM-only vs KG-grounded | `python -m Evaluation.run_comparison` | `Evaluation/results/answers.json` |
| Evaluation summary | `python -m Evaluation.summarize` | `Evaluation/results/summary.csv` |
| Report (needs `pip install python-docx` and Microsoft Word for the PDF) | `python Report/build_report.py`, then `powershell -ExecutionPolicy Bypass -File Report/topdf.ps1` | `Report/AI3001_Final_CivicPath-ISB_Report.pdf` |

Reasoner tasks: `prerequisites <service>`, `dependents <service>`, `plan <citizen> <service>`,
`connect <entity> <entity>` and `authority <authority>`, using local names such as `IDP`, `C01`, `LearnerPermit`,
`NADRA` or a prefixed name such as `svc:CharacterCertificate`.

Optional OWL 2 DL and HermiT check (needs Protégé 5.6 and JDK 17):

```bash
python Ontology/verify/collect_jars.py "<path to Protege-5.6.x>"
javac -cp "Ontology/verify/jars/*" -d Ontology/verify/classes Ontology/verify/Check.java
java -cp "Ontology/verify/jars/*;Ontology/verify/classes" Check RDF_Knowledge_Graph/civicpath_kg.owl
```

(On macOS or Linux use `:` instead of `;` in the class path.)

## Notes on the data

- Every fact comes from an official page accessed on 13 November 2026; `Dataset/clean/sources.csv` lists the URLs.
- NADRA blocks automated downloads, so its pages were read in a browser and the text was copied with the URL and date.
- The Islamabad Traffic Police licensing pages are offline; their Internet Archive copies (Urdu images) were transcribed.
- Unpublished fees are left empty rather than guessed. All citizens are synthetic test profiles.

## Acknowledgements

Libraries and tools: RDFLib, Requests, Matplotlib, Streamlit, pandas, google-genai (Gemini API), python-dotenv,
GraphDB Free (Ontotext), Protégé, the OWL API and HermiT. The prompts used by the application are in
`LLM_Application/prompts/`. Claude (Anthropic) was used as an aid while writing code and documentation; the team
reviewed and ran every component and can explain it.
