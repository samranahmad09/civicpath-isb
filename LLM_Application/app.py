import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from LLM_Application.llm import MODEL
from LLM_Application.pipeline import GroundedQA, ask_llm_only
from Multi_Hop_Reasoning.graphdb import ENDPOINT, is_running, select
from Multi_Hop_Reasoning.reasoner import CP, RES

EXAMPLES = [
    "What do I need to renew my CNIC, and how much does it cost?",
    "Which services must be completed before applying for an International Driving Permit, and in what order?",
    "What is Ayesha still missing for a learner permit, and is she old enough?",
    "Which round-the-clock service points offer the driving test, and in which area are they?",
    "Which documents are accepted as proof of residence for vehicle registration?",
    "Which services involve NADRA, directly or through another service?",
    "How do I apply for an arms licence in Islamabad?",
]
TASKS = {"prerequisites": "Prerequisites of a service (in order)", "dependents": "Services that need a service first",
         "plan": "Step-by-step plan for a citizen", "connect": "Shortest connections between two entities",
         "authority": "Services that involve an authority"}

st.set_page_config(page_title="CivicPath-ISB", layout="wide")
st.title("CivicPath-ISB")
st.caption("Answers about Islamabad government services, grounded in a knowledge graph, with the evidence behind every answer.")

if not is_running():
    st.error(f"GraphDB is not reachable at {ENDPOINT}. Start GraphDB and load the knowledge graph (see the README).")
    st.stop()


@st.cache_resource
def load():
    return GroundedQA()


@st.cache_data
def counts():
    explicit = int(select("SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }", infer=False)[0]["n"])
    everything = int(select("SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }")[0]["n"])
    return explicit, everything - explicit


qa = load()
explicit, inferred = counts()
with st.sidebar:
    st.header("System")
    st.metric("Explicit triples in GraphDB", f"{explicit:,}")
    st.metric("Inferred by OWL2-RL", f"{inferred:,}")
    st.write(f"LLM: `{MODEL}`, temperature 0")
    compare = st.toggle("Also ask the LLM without the graph")
    st.markdown("Knowledge types: **explicit** = stored triple, **inferred** = derived by the reasoner, "
                "**generated** = written by the LLM.")


def fact_table(facts):
    return pd.DataFrame([{"ID": f["id"], "Fact (subject | property | value)": f["text"], "Knowledge": f["status"]}
                         for f in facts])


def show(result):
    if result["status"] == "no evidence":
        st.warning("Insufficient evidence: the knowledge graph has nothing that matches this question.")
        st.write(result["answer"])
        return
    st.markdown("**Answer** (generated text, grounded in the facts below)")
    st.markdown(result["answer"])
    if result["unknown_citations"]:
        st.error(f"The answer cites IDs that were not retrieved: {', '.join(result['unknown_citations'])}")
    if not result["cited"]:
        st.warning("The answer does not cite any fact.")
    cited = [f for f in result["facts"] if f["id"] in result["cited"]]
    if cited:
        st.markdown("**Evidence cited in the answer**")
        st.dataframe(fact_table(cited), hide_index=True, use_container_width=True)
    for path in result["paths"]:
        if path["id"] in result["cited"]:
            with st.expander(f"[{path['id']}] {path['title']}  ({path['status']})", expanded=True):
                st.code(path["text"], language=None, wrap_lines=True)
    urls = sorted({f["text"].split(" | ")[-1] for f in result["facts"] if f["p"] == CP + "url"})
    if urls:
        st.markdown("**Official sources**")
        for url in urls:
            st.markdown(f"- {url}")
    st.caption(f"{len(result['facts'])} facts and {len(result['paths'])} reasoning results retrieved, "
               f"{len(result['cited'])} cited, {result['seconds']} s")


ask_tab, reasoner_tab = st.tabs(["Ask a question", "Multi-hop reasoner"])
with ask_tab:
    example = st.selectbox("Example questions", [""] + EXAMPLES)
    question = st.text_input("Your question", value=example)
    if st.button("Ask", type="primary") and question.strip():
        columns = st.columns(2) if compare else [st.container()]
        with columns[0]:
            st.subheader("LLM + knowledge graph")
            with st.spinner("Retrieving facts from GraphDB and asking the LLM..."):
                try:
                    result = qa.ask(question)
                except RuntimeError as error:
                    st.error(str(error))
                    st.stop()
            show(result)
            with st.expander("Linked entities"):
                st.dataframe(pd.DataFrame([{"Entity": qa.reasoner.name(e["iri"]), "Matched name": e["matched"],
                                            "Score": e["score"], "Kind": e["kind"]} for e in result["entities"]]),
                             hide_index=True, use_container_width=True)
            with st.expander("All retrieved facts"):
                st.dataframe(fact_table(result["facts"]), hide_index=True, use_container_width=True)
            if result["prompt"]:
                with st.expander("Prompt sent to the LLM"):
                    st.code(result["prompt"], language=None, wrap_lines=True)
        if compare:
            with columns[1]:
                st.subheader("LLM only (no graph)")
                with st.spinner("Asking the LLM without the graph..."):
                    st.markdown(ask_llm_only(question))
                st.caption("No retrieved evidence: this answer cannot be traced to graph facts.")

def pick(label, options, default):
    names = sorted(options)
    wanted = [name for name in names if options[name] == default]
    return options[st.selectbox(label, names, index=names.index(wanted[0]) if wanted else 0)]


with reasoner_tab:
    reasoner = qa.reasoner
    task = st.selectbox("Task", list(TASKS), format_func=TASKS.get)
    names = {folder: {reasoner.name(iri): iri for iri in reasoner.label if iri.startswith(f"{RES}{folder}/")}
             for folder in ["service", "citizen", "authority", "document", "office", "area"]}
    everything = {f"{name} [{folder}]": iri for folder, group in names.items() for name, iri in group.items()}
    if task == "prerequisites":
        chosen = [pick("Service", names["service"], RES + "service/IDP")]
    elif task == "dependents":
        chosen = [pick("Service", names["service"], RES + "service/CNIC_New")]
    elif task == "plan":
        chosen = [pick("Citizen", names["citizen"], RES + "citizen/C01"),
                  pick("Goal service", names["service"], RES + "service/LearnerPermit")]
    elif task == "authority":
        chosen = [pick("Authority", names["authority"], RES + "authority/NADRA")]
    else:
        chosen = [pick("From", everything, RES + "service/CharacterCertificate"),
                  pick("To", everything, RES + "authority/NADRA")]
    if st.button("Run the reasoner"):
        st.code(reasoner.report(task, chosen), language=None, wrap_lines=True)
        st.caption("Every arrow is a stored (explicit) triple; each conclusion is inferred from the path.")
