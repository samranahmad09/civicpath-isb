import re
import time
from pathlib import Path

from LLM_Application.linking import Linker
from LLM_Application.llm import MODEL, generate
from LLM_Application.retrieval import Retriever, context
from Multi_Hop_Reasoning.reasoner import Reasoner

PROMPTS = Path(__file__).resolve().parent / "prompts"
GROUNDED = (PROMPTS / "grounded_system.txt").read_text(encoding="utf-8")
LLM_ONLY = (PROMPTS / "llm_only_system.txt").read_text(encoding="utf-8")
NO_EVIDENCE = ("The CivicPath-ISB knowledge graph has no facts that match this question, so I cannot answer it without "
               "guessing. The graph covers 26 Islamabad government services (identity cards, passports, civil registration, "
               "domicile, driving licences, vehicles and police services): their documents, fees, offices and prerequisites.")


def citations(answer):
    found = []
    for group in re.findall(r"\[([^\]]+)\]", answer):
        for token in re.split(r"[,;\s]+", group):
            if re.fullmatch(r"[FP]\d+", token) and token not in found:
                found.append(token)
    return found


class GroundedQA:
    def __init__(self):
        self.reasoner = Reasoner()
        self.linker = Linker()
        self.retriever = Retriever(self.reasoner)

    def retrieve(self, question):
        entities = self.linker.link(question)
        facts, paths = self.retriever.retrieve(question, entities)
        return entities, facts, paths

    def ask(self, question):
        start = time.perf_counter()
        entities, facts, paths = self.retrieve(question)
        result = {"question": question, "entities": entities, "facts": facts, "paths": paths, "model": MODEL,
                  "prompt": "", "cited": [], "unknown_citations": []}
        if not facts and not paths:
            result.update(answer=NO_EVIDENCE, status="no evidence")
        else:
            result["prompt"] = f"Question: {question}\n\n{context(facts, paths)}"
            result["answer"] = generate(GROUNDED, result["prompt"])
            result["status"] = "answered"
            known = {f["id"] for f in facts} | {p["id"] for p in paths}
            result["cited"] = citations(result["answer"])
            result["unknown_citations"] = [c for c in result["cited"] if c not in known]
        result["seconds"] = round(time.perf_counter() - start, 1)
        return result


def ask_llm_only(question):
    return generate(LLM_ONLY, question)
