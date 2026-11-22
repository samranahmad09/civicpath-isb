import re
import sys
import time
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "screenshots"
APP = "http://localhost:8501"
GRAPHDB = "http://localhost:7200"
IDP = "http://example.org/civicpath/resource/service/IDP"
ONLY = set(sys.argv[1:])


def wanted(name):
    return not ONLY or name in ONLY


def query_text(name):
    path = next((ROOT / "SPARQL_Queries").rglob(name))
    return path.read_text(encoding="utf-8")


def run_sparql(page, name, infer, shot):
    page.goto(f"{GRAPHDB}/sparql")
    page.wait_for_selector(".CodeMirror", timeout=30000)
    time.sleep(2)
    page.evaluate("text => document.querySelector('.CodeMirror').CodeMirror.setValue(text)", query_text(name))
    button = page.locator(".yasqe_inferStatementsButton").first
    if ("icon-inferred-on" in (button.get_attribute("class") or "")) != infer:
        button.click()
        time.sleep(1)
    page.locator(".yasqe_queryButton").first.click()
    time.sleep(4)
    page.screenshot(path=OUT / shot)


def ask(page, question, compare, shot, extra_wait=0):
    page.goto(APP)
    page.get_by_label("Your question").wait_for(timeout=60000)
    switch = page.get_by_role("switch", name="Also ask the LLM without the graph")
    if switch.is_checked() != compare:
        page.get_by_text("Also ask the LLM without the graph").click()
        time.sleep(1)
    field = page.get_by_label("Your question")
    field.fill(question)
    field.press("Enter")
    time.sleep(1)
    page.get_by_role("button", name="Ask", exact=True).click()
    page.get_by_text(re.compile("reasoning results retrieved|Insufficient evidence")).first.wait_for(timeout=180000)
    if compare:
        page.get_by_text("this answer cannot be traced", exact=False).wait_for(timeout=180000)
    time.sleep(2 + extra_wait)
    page.screenshot(path=OUT / shot, full_page=True)


def reasoner(page, task_label, shot):
    page.goto(APP)
    page.get_by_role("tab", name="Multi-hop reasoner").wait_for(timeout=60000)
    page.get_by_role("tab", name="Multi-hop reasoner").click()
    time.sleep(1)
    if task_label:
        page.get_by_role("combobox", name="Task").click()
        page.get_by_role("option", name=task_label).click()
        time.sleep(1)
    page.get_by_role("button", name="Run the reasoner").click()
    page.get_by_text("Every arrow is a stored").wait_for(timeout=60000)
    time.sleep(1)
    page.screenshot(path=OUT / shot, full_page=True)


OUT.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    graphdb = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1.25)
    graphdb.goto(GRAPHDB)
    graphdb.evaluate("() => { localStorage.setItem('ls.repository-id', 'civicpath-isb'); localStorage.setItem('ls.repository-location', ''); }")
    if wanted("graphdb_home.png"):
        graphdb.goto(GRAPHDB)
        time.sleep(4)
        graphdb.screenshot(path=OUT / "graphdb_home.png")
    if wanted("graphdb_q02_inferred.png"):
        run_sparql(graphdb, "Q02_idp_prerequisite_chain.rq", True, "graphdb_q02_inferred.png")
    if wanted("graphdb_q02_explicit.png"):
        run_sparql(graphdb, "Q02_idp_prerequisite_chain.rq", False, "graphdb_q02_explicit.png")
    if wanted("graphdb_q07_multihop.png"):
        run_sparql(graphdb, "Q07_services_needing_cnic_path.rq", True, "graphdb_q07_multihop.png")
    if wanted("graphdb_visual_idp.png"):
        graphdb.goto(f"{GRAPHDB}/graphs-visualizations?uri={quote(IDP, safe='')}")
        time.sleep(8)
        graphdb.screenshot(path=OUT / "graphdb_visual_idp.png")

    app = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1.25)
    if wanted("app_idp_grounded.png"):
        ask(app, "Which services must be completed before applying for an International Driving Permit, and in what order?",
            False, "app_idp_grounded.png")
    if wanted("app_fees_compare.png"):
        ask(app, "What is the total normal-processing fee for a first CNIC, a 36-page 5-year adult e-passport and a learner permit in Islamabad?",
            True, "app_fees_compare.png")
    if wanted("app_ayesha_plan.png"):
        ask(app, "Ayesha is 17 and holds a birth certificate, a B-Form (CRC) and her parent's CNIC. What is she still missing for a learner permit in Islamabad, and is she old enough?",
            False, "app_ayesha_plan.png")
    if wanted("app_insufficient.png"):
        ask(app, "How do I apply for an arms licence in Islamabad?", False, "app_insufficient.png")
    if wanted("app_reasoner_prerequisites.png"):
        reasoner(app, None, "app_reasoner_prerequisites.png")
    if wanted("app_reasoner_plan.png"):
        reasoner(app, "Step-by-step plan for a citizen", "app_reasoner_plan.png")
    browser.close()
print("screenshots in", OUT)
