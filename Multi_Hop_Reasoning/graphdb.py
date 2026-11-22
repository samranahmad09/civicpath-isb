import os

import requests
from dotenv import load_dotenv

load_dotenv()

URL = os.environ.get("GRAPHDB_URL", "http://localhost:7200")
REPOSITORY = os.environ.get("GRAPHDB_REPOSITORY", "civicpath-isb")
ENDPOINT = f"{URL}/repositories/{REPOSITORY}"

PREFIXES = """PREFIX cp: <http://example.org/civicpath/ontology#>
PREFIX svc: <http://example.org/civicpath/resource/service/>
PREFIX doc: <http://example.org/civicpath/resource/document/>
PREFIX auth: <http://example.org/civicpath/resource/authority/>
PREFIX off: <http://example.org/civicpath/resource/office/>
PREFIX area: <http://example.org/civicpath/resource/area/>
PREFIX ctz: <http://example.org/civicpath/resource/citizen/>
PREFIX src: <http://example.org/civicpath/resource/source/>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
"""


def run(query, infer):
    text = query if "PREFIX cp:" in query else PREFIXES + query
    response = requests.post(
        ENDPOINT,
        data={"query": text, "infer": "true" if infer else "false"},
        headers={"Accept": "application/sparql-results+json"},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def select(query, infer=True):
    rows = []
    for binding in run(query, infer)["results"]["bindings"]:
        rows.append({name: value["value"] for name, value in binding.items()})
    return rows


def ask(query, infer=True):
    return run(query, infer)["boolean"]


def is_running():
    try:
        return ask("ASK { ?s ?p ?o }")
    except requests.RequestException:
        return False
