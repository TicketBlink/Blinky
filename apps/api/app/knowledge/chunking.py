from __future__ import annotations

import hashlib

DEFAULT_CHUNK_SIZE = 1_200
DEFAULT_OVERLAP = 150


def split_text(
    text: str,
    *,
    max_chars: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_OVERLAP,
) -> list[dict[str, int | str]]:
    """Split normalized text into bounded, overlapping chunks with source offsets."""
    if max_chars < 100:
        raise ValueError("max_chars must be at least 100")
    if overlap < 0 or overlap >= max_chars:
        raise ValueError("overlap must be non-negative and smaller than max_chars")

    chunks: list[dict[str, int | str]] = []
    start = 0
    text_length = len(text)

    while start < text_length:
        hard_end = min(start + max_chars, text_length)
        end = hard_end

        if hard_end < text_length:
            minimum_boundary = start + max_chars // 2
            for separator in ("\n\n", "\n", ". ", " "):
                boundary = text.rfind(separator, minimum_boundary, hard_end)
                if boundary > start:
                    end = boundary + (len(separator) if separator != " " else 0)
                    break

        while start < end and text[start].isspace():
            start += 1
        while end > start and text[end - 1].isspace():
            end -= 1

        if end > start:
            content = text[start:end]
            chunks.append(
                {
                    "chunk_index": len(chunks),
                    "start_char": start,
                    "end_char": end,
                    "content": content,
                    "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest(),
                }
            )

        if end >= text_length:
            break

        next_start = end - overlap
        if next_start <= start:
            next_start = end
        start = next_start

    return chunks
