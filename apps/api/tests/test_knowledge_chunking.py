from app.knowledge.chunking import split_text


def test_split_text_keeps_exact_source_offsets_and_overlap() -> None:
    source = "A" * 3_000
    chunks = split_text(source)

    assert len(chunks) == 3
    assert chunks[0]["start_char"] == 0
    assert chunks[-1]["end_char"] == len(source)
    for chunk in chunks:
        start = int(chunk["start_char"])
        end = int(chunk["end_char"])
        assert 0 < end - start <= 1_200
        assert chunk["content"] == source[start:end]

    assert int(chunks[1]["start_char"]) < int(chunks[0]["end_char"])


def test_split_text_prefers_paragraph_boundaries_when_possible() -> None:
    first = "First paragraph. " * 35
    second = "Second paragraph. " * 35
    chunks = split_text(first + "\n\n" + second, max_chars=800, overlap=100)

    assert chunks
    assert all(len(str(chunk["content"])) <= 800 for chunk in chunks)
    assert "".join(str(chunk["content"]) for chunk in chunks)


def test_split_text_rejects_invalid_limits() -> None:
    import pytest

    with pytest.raises(ValueError):
        split_text("some text", max_chars=50)
    with pytest.raises(ValueError):
        split_text("some text", max_chars=100, overlap=100)
