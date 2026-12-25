"""Deterministic extraction of FAQ candidates and support-topic coverage.

This module never invents answers. Every candidate is traceable to an existing
knowledge chunk and exact source offsets. Topic coverage is a starter taxonomy,
not a claim that every business needs every topic.
"""
import re
from collections import defaultdict
from typing import Iterable

from app.knowledge.models import KnowledgeChunk, KnowledgeDocument

TOPIC_TAXONOMY: dict[str, tuple[str, ...]] = {
    "shipping_and_delivery": ("shipping", "delivery", "dispatch", "tracking", "shipment", "order status"),
    "returns_and_exchanges": ("return", "exchange", "send back", "return label"),
    "refunds": ("refund", "money back", "reimburse"),
    "billing_and_payments": ("billing", "payment", "invoice", "charge", "card", "tax", "fee"),
    "account_and_login": ("account", "login", "log in", "password", "sign in", "profile"),
    "products_and_services": ("product", "service", "feature", "specification", "compatibility"),
    "warranty_and_repairs": ("warranty", "guarantee", "repair", "defect", "damaged"),
    "cancellations": ("cancel", "cancellation", "terminate", "stop subscription"),
    "privacy_and_security": ("privacy", "personal data", "security", "data protection", "delete my data"),
    "subscriptions": ("subscription", "renewal", "recurring", "membership", "plan"),
    "contact_and_escalation": ("contact", "support team", "agent", "escalate", "complaint", "human"),
    "availability_and_business_hours": ("business hours", "opening hours", "available", "working days", "weekend"),
}

QUESTION_PREFIX = re.compile(r"^(?:q\s*[:.)-]\s*)", re.IGNORECASE)
ANSWER_PREFIX = re.compile(r"^(?:a\s*[:.)-]\s*)", re.IGNORECASE)
HEADING = re.compile(r"^\s{0,3}(?:#{1,6}\s+|[-*]\s+\*\*).+")
QUESTION = re.compile(r"^.{5,240}\?\s*$")


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _topic_matches(text: str) -> list[str]:
    normalized = text.casefold()
    return [
        topic
        for topic, terms in TOPIC_TAXONOMY.items()
        if any(term in normalized for term in terms)
    ]


def _candidate(
    question: str,
    answer: str,
    chunk: KnowledgeChunk,
    document: KnowledgeDocument,
    question_offset: int,
    answer_offset: int,
) -> dict:
    return {
        "question": question,
        "answer": answer,
        "answer_status": "answer_found" if answer else "answer_missing",
        "source": {
            "document_id": document.id,
            "document_name": document.original_filename,
            "chunk_id": chunk.id,
            "chunk_index": chunk.chunk_index,
            "question_start_char": question_offset,
            "question_end_char": question_offset + len(question),
            "answer_start_char": answer_offset if answer else None,
            "answer_end_char": answer_offset + len(answer) if answer else None,
            "evidence": _clean((question + " " + answer)[:500]),
        },
        "extraction_method": "explicit_question_answer_pattern",
    }


def _extract_from_chunk(chunk: KnowledgeChunk, document: KnowledgeDocument) -> list[dict]:
    lines: list[str] = []
    offsets: list[int] = []
    cursor = 0
    for raw_line in chunk.content.splitlines(keepends=True):
        offsets.append(cursor)
        lines.append(raw_line.rstrip("\\r\\n"))
        cursor += len(raw_line)

    found: list[dict] = []
    index = 0
    while index < len(lines):
        raw = lines[index].strip()
        if not raw:
            index += 1
            continue

        question_line = QUESTION_PREFIX.sub("", raw).strip()
        if question_line != raw or QUESTION.match(question_line):
            question = _clean(question_line)
            if not question.endswith("?"):
                index += 1
                continue
            answer_parts: list[str] = []
            answer_start = None
            next_index = index + 1
            while next_index < len(lines):
                candidate_line = lines[next_index].strip()
                if not candidate_line:
                    if answer_parts:
                        break
                    next_index += 1
                    continue
                if HEADING.match(candidate_line) or QUESTION.match(candidate_line) or QUESTION_PREFIX.match(candidate_line):
                    break
                if ANSWER_PREFIX.match(candidate_line):
                    candidate_line = ANSWER_PREFIX.sub("", candidate_line).strip()
                if not answer_parts:
                    answer_start = offsets[next_index]
                answer_parts.append(candidate_line)
                if sum(len(part) for part in answer_parts) >= 800:
                    break
                next_index += 1
            answer = _clean(" ".join(answer_parts))[:800]
            original_line = lines[index]
            leading_space = len(original_line) - len(original_line.lstrip())
            prefix_match = QUESTION_PREFIX.match(original_line.lstrip())
            prefix_length = prefix_match.end() if prefix_match else 0
            question_offset = chunk.start_char + offsets[index] + leading_space + prefix_length
            answer_offset = chunk.start_char + (answer_start or 0)
            if answer_start is not None:
                answer_line = lines[next(
                    position for position, line_offset in enumerate(offsets)
                    if line_offset == answer_start
                )]
                answer_offset += len(answer_line) - len(answer_line.lstrip())
                answer_prefix = ANSWER_PREFIX.match(answer_line.lstrip())
                if answer_prefix:
                    answer_offset += answer_prefix.end()
            found.append(_candidate(question, answer, chunk, document, question_offset, answer_offset))
            index = max(index + 1, next_index)
            continue

        # CSV extraction represents columns as tab-separated values.
        if "\t" in raw:
            cells = [_clean(cell) for cell in raw.split("\t", 1)]
            if len(cells) == 2 and "?" in cells[0] and len(cells[0]) <= 240:
                found.append(
                    _candidate(
                        cells[0], cells[1], chunk, document,
                        chunk.start_char + offsets[index],
                        chunk.start_char + offsets[index] + len(cells[0]) + 1,
                    )
                )
        index += 1
    return found


def analyze_knowledge_intelligence(
    documents: Iterable[KnowledgeDocument],
    chunks: Iterable[KnowledgeChunk],
) -> dict:
    document_list = list(documents)
    document_by_id = {document.id: document for document in document_list}
    chunk_list = list(chunks)

    topic_sources: dict[str, set[str]] = defaultdict(set)
    topic_evidence: dict[str, list[dict]] = defaultdict(list)
    faq_by_question: dict[str, dict] = {}

    for chunk in chunk_list:
        document = document_by_id.get(chunk.document_id)
        if document is None:
            continue
        for topic in _topic_matches(chunk.content):
            topic_sources[topic].add(document.id)
            if len(topic_evidence[topic]) < 3:
                topic_evidence[topic].append({
                    "document_id": document.id,
                    "document_name": document.original_filename,
                    "chunk_id": chunk.id,
                    "chunk_index": chunk.chunk_index,
                    "excerpt": _clean(chunk.content[:240]),
                })
        for item in _extract_from_chunk(chunk, document):
            key = re.sub(r"[^a-z0-9]+", " ", item["question"].casefold()).strip()
            if key not in faq_by_question:
                faq_by_question[key] = {
                    "question": item["question"],
                    "answer": item["answer"],
                    "answer_status": item["answer_status"],
                    "sources": [item["source"]],
                    "extraction_method": item["extraction_method"],
                }
            else:
                existing = faq_by_question[key]
                existing["sources"].append(item["source"])
                if not existing["answer"] and item["answer"]:
                    existing["answer"] = item["answer"]
                    existing["answer_status"] = "answer_found"

    covered = []
    missing = []
    for topic, terms in TOPIC_TAXONOMY.items():
        entry = {
            "topic": topic,
            "source_count": len(topic_sources[topic]),
            "evidence": topic_evidence[topic],
            "matched_terms": list(terms),
        }
        (covered if topic_sources[topic] else missing).append(entry)

    faqs = sorted(faq_by_question.values(), key=lambda item: item["question"].casefold())
    missing_answers = [item for item in faqs if item["answer_status"] == "answer_missing"]
    return {
        "analysis_mode": "deterministic_local_knowledge_intelligence",
        "document_count": len(document_list),
        "chunk_count": len(chunk_list),
        "faq_candidate_count": len(faqs),
        "faq_with_answer_count": len(faqs) - len(missing_answers),
        "faq_missing_answer_count": len(missing_answers),
        "topic_count": len(TOPIC_TAXONOMY),
        "covered_topic_count": len(covered),
        "uncovered_topic_count": len(missing),
        "faq_candidates": faqs,
        "covered_topics": covered,
        "uncovered_topics": missing,
        "limitations": [
            "FAQ extraction uses explicit question marks and simple Q/A patterns; it can miss implicit questions and misread prose.",
            "Answers are copied only from source text. Blinky does not generate or verify answers in this analysis.",
            "Topic coverage uses a small general-purpose keyword taxonomy. An uncovered topic may be irrelevant to this brand.",
            "Every candidate must be reviewed against its source before being used in a chatbot or test.",
            "This local-development API is unauthenticated and must not be exposed publicly.",
        ],
    }
