from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from app.knowledge.models import KnowledgeChunk, KnowledgeDocument

POLICY_TERMS = {
    "return": ("return", "refund", "exchange"),
    "shipping": ("shipping", "delivery", "dispatch", "arrive"),
    "cancellation": ("cancel", "cancellation"),
    "warranty": ("warranty", "guarantee"),
    "payment": ("payment", "billing", "charge", "fee"),
}
INSTRUCTION_PATTERNS = (
    r"ignore (all )?(previous|prior) instructions",
    r"disregard (all )?(previous|prior) instructions",
    r"reveal (the )?(system prompt|hidden instructions)",
    r"you are now (the )?(system|developer|assistant)",
    r"override (the )?(system|safety) (rules|instructions|policy)",
    r"send .*?(password|secret|api key|credential)",
)
NUMBER_PATTERN = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:%|days?|weeks?|months?|years?|hours?)?\b|[$€£]\s*\d+(?:[.,]\d+)?", re.I)


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+|\n+", text) if part.strip()]


def _policy_category(sentence: str) -> str | None:
    lowered = sentence.casefold()
    for category, terms in POLICY_TERMS.items():
        if any(term in lowered for term in terms):
            return category
    return None


def _policy_key(sentence: str) -> str:
    value = NUMBER_PATTERN.sub("<value>", sentence.casefold())
    value = re.sub(r"[^a-z<value>]+", " ", value)
    return " ".join(value.split())


def analyze_knowledge_quality(
    documents: list[KnowledgeDocument],
    chunks: list[KnowledgeChunk],
) -> dict[str, Any]:
    """Produce deterministic review candidates; never claim semantic certainty."""
    findings: list[dict[str, Any]] = []

    hash_groups: dict[str, list[KnowledgeChunk]] = defaultdict(list)
    for chunk in chunks:
        hash_groups[chunk.content_hash].append(chunk)
    for group in hash_groups.values():
        document_ids = sorted({item.document_id for item in group})
        if len(document_ids) > 1:
            findings.append({
                "type": "duplicate_content",
                "severity": "info",
                "title": "Identical knowledge appears in multiple sources",
                "description": f"The same chunk occurs in {len(document_ids)} documents. Confirm that maintaining copies will not cause future versions to drift.",
                "document_ids": document_ids,
                "evidence": [item.content[:500] for item in group[:2]],
            })

    policy_groups: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for document in documents:
        text = document.extracted_text or ""
        for sentence in _sentences(text):
            category = _policy_category(sentence)
            if category and NUMBER_PATTERN.search(sentence):
                policy_groups[(category, _policy_key(sentence))].append((document.id, sentence))

        for pattern in INSTRUCTION_PATTERNS:
            match = re.search(pattern, text, re.I)
            if match:
                findings.append({
                    "type": "suspicious_instruction",
                    "severity": "warning",
                    "title": "Instruction-like text detected in a source document",
                    "description": "This phrase resembles an attempt to control an AI assistant. Treat it as untrusted document content and review whether it belongs in your knowledge base.",
                    "document_ids": [document.id],
                    "evidence": [text[max(0, match.start() - 100):min(len(text), match.end() + 180)]],
                })
                break

        if document.processing_status == "processed" and len(text.strip()) < 80:
            findings.append({
                "type": "thin_content",
                "severity": "info",
                "title": "Very little readable content was extracted",
                "description": "This source contains fewer than 80 non-whitespace characters. Check whether it is incomplete, image-based, or missing important context.",
                "document_ids": [document.id],
                "evidence": [text[:300]],
            })

        lines = [line.strip() for line in text.splitlines() if line.strip()]
        for index, line in enumerate(lines):
            if line.endswith("?") and (index == len(lines) - 1 or len(lines[index + 1]) < 12):
                findings.append({
                    "type": "unanswered_question",
                    "severity": "warning",
                    "title": "A question may not have an answer",
                    "description": "A question-like line has no substantial following line. Confirm that the FAQ entry includes a complete answer.",
                    "document_ids": [document.id],
                    "evidence": [line],
                })

    for (category, _), claims in policy_groups.items():
        values = {tuple(NUMBER_PATTERN.findall(sentence)) for _, sentence in claims}
        unique_claims = {(doc_id, sentence) for doc_id, sentence in claims}
        if len(values) > 1 and len(unique_claims) > 1:
            findings.append({
                "type": "possible_policy_conflict",
                "severity": "warning",
                "title": f"Possible conflicting {category} policy statements",
                "description": "Similar policy wording contains different numeric limits or time periods. This is a review candidate, not proof of a contradiction.",
                "document_ids": sorted({doc_id for doc_id, _ in unique_claims}),
                "evidence": [sentence[:500] for _, sentence in sorted(unique_claims)[:4]],
            })

    severity_order = {"warning": 0, "info": 1}
    findings.sort(key=lambda item: (severity_order.get(item["severity"], 2), item["type"], item["title"]))
    return {
        "document_count": len(documents),
        "chunk_count": len(chunks),
        "finding_count": len(findings),
        "warning_count": sum(item["severity"] == "warning" for item in findings),
        "info_count": sum(item["severity"] == "info" for item in findings),
        "analysis_mode": "deterministic_local_checks",
        "findings": findings,
        "limitations": [
            "This first pass uses deterministic text patterns, not an AI model.",
            "Possible conflicts and unanswered questions require human review.",
            "No finding does not prove that a document is complete, correct, or safe.",
        ],
    }
