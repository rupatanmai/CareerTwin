"""
Domain Dataset Builder for CareerTwin Embedding Fine-Tuning.
Generates (student_query, curriculum_passage) training and validation pairs from
knowledge_base.json plus CareerTwin role/skill-gap templates.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config import Config

# Domain-aligned paraphrases mapping real CareerTwin learner questions, mistake
# patterns, and career roadmap gaps to knowledge_base.json document IDs.
CAREERTWIN_QUERY_PAIRS: list[tuple[str, str]] = [
    # Python Fundamentals
    ("How do I count frequency of items in a list without KeyError?", "kb_python_01"),
    ("Best way to increment dictionary counts safely in Python loop", "kb_python_01"),
    ("Avoid KeyError when updating counts in Python dictionary", "kb_python_01"),
    ("Replacing if key in dict checks with dict.get default or Counter", "kb_python_02"),
    ("Clean Python aggregation with default dictionary values", "kb_python_02"),
    ("How to use collections.Counter and dict.get cleanly?", "kb_python_02"),
    # DSA
    ("How to solve Two Sum in O(n) using a hash map instead of nested loops?", "kb_dsa_01"),
    ("Optimize O(n^2) pair search with Python dictionary lookup", "kb_dsa_01"),
    ("What is the time complexity difference between hash lookup and binary search?", "kb_dsa_02"),
    ("Big-O notation comparison O(1) O(log n) O(n) and O(n log n)", "kb_dsa_02"),
    # SQL & Relational Databases
    ("Combine SQLite tables with INNER JOIN and summarize using GROUP BY", "kb_sql_01"),
    ("How to compute student COUNT and AVG across joined SQL tables", "kb_sql_01"),
    ("Difference between WHERE and HAVING clauses in SQL aggregation", "kb_sql_02"),
    ("Filter grouped counts after GROUP BY in SQLite", "kb_sql_02"),
    ("Why must PRAGMA foreign_keys = ON be executed in SQLite connections?", "kb_interview_02"),
    ("How do foreign keys enforce referential integrity in SQLite?", "kb_interview_02"),
    # REST APIs with Flask
    ("How to structure Flask Blueprints and JSON error HTTP status codes?", "kb_flask_01"),
    ("Returning clean jsonify errors with 200 201 400 404 in Flask", "kb_flask_01"),
    ("Why run Flask behind Gunicorn wsgi:app in production instead of dev server?", "kb_flask_02"),
    ("Single-threaded Flask dev server vs multi-worker Gunicorn WSGI", "kb_flask_02"),
    # React & Modern Frontend
    ("Using React useState useEffect and Tailwind CSS for responsive components", "kb_react_01"),
    ("Fetch backend REST API inside React useEffect with local state", "kb_react_01"),
    ("Why wrap React fetch calls in try catch finally blocks?", "kb_react_02"),
    ("Stop loading spinner cleanly when API returns 4xx or 5xx error", "kb_react_02"),
    # Git & Security
    ("Why keep .env databases and node_modules out of GitHub using .gitignore?", "kb_git_01"),
    ("Preventing accidental API secret leaks in Git commits", "kb_git_01"),
]


def load_corpus_documents() -> list[dict[str, Any]]:
    """Load corpus documents from CareerTwin knowledge_base.json."""
    kb_path = Path(Config.KNOWLEDGE_BASE_PATH)
    if not kb_path.exists():
        raise FileNotFoundError(f"Knowledge base not found at {kb_path}")
    with open(kb_path, "r", encoding="utf-8") as f:
        docs = json.load(f)
    return docs if isinstance(docs, list) else []


def format_document_text(doc: dict[str, Any]) -> str:
    """Format a knowledge-base document identically to FAISSStore indexing."""
    return (
        f"{doc.get('topic', '')} | {doc.get('doc_type', '')} | "
        f"{doc.get('title', '')}: {doc.get('content', '')}"
    )


def build_finetuning_splits() -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, Any]]]:
    """
    Build deterministic train & validation retrieval splits from knowledge_base.json.
    Each item has keys: query, positive_text, doc_id.
    """
    docs = load_corpus_documents()
    docs_by_id = {d["id"]: d for d in docs if "id" in d}

    train_pairs: list[dict[str, str]] = []
    eval_pairs: list[dict[str, str]] = []

    # Track per-doc count so every doc keeps at least one training pair and one eval pair
    seen_per_doc: dict[str, int] = {}
    for query, doc_id in CAREERTWIN_QUERY_PAIRS:
        doc = docs_by_id.get(doc_id)
        if not doc:
            continue
        pos_text = format_document_text(doc)
        count = seen_per_doc.get(doc_id, 0)
        seen_per_doc[doc_id] = count + 1
        item = {"query": query, "positive_text": pos_text, "doc_id": doc_id}
        if count % 2 == 1:
            eval_pairs.append(item)
        else:
            train_pairs.append(item)

    # Also add title -> content self-supervision pairs to reinforce topic specificity
    for doc in docs:
        pos_text = format_document_text(doc)
        train_pairs.append(
            {
                "query": f"{doc.get('topic', '')}: {doc.get('title', '')}",
                "positive_text": pos_text,
                "doc_id": doc["id"],
            }
        )

    return train_pairs, eval_pairs, docs
