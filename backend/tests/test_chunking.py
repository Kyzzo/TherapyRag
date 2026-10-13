from app.rag.chunking import build_chunks, clean_text, split_into_chunks


def test_clean_text_removes_extra_spaces():
    assert clean_text("  hello \n\n  world\t ") == "hello world"


def test_empty_text_gives_no_chunks():
    assert split_into_chunks("   ") == []


def test_short_text_is_one_chunk():
    assert split_into_chunks("one two three") == ["one two three"]


def test_long_text_is_split_with_overlap():
    words = [f"w{i}" for i in range(100)]
    chunks = split_into_chunks(" ".join(words), chunk_words=40, overlap_words=10)
    assert len(chunks) == 3
    # Each new chunk starts 10 words before the previous one ended
    assert chunks[1].split()[0] == "w30"
    assert chunks[-1].split()[-1] == "w99"  # nothing lost at the end


def test_build_chunks_labels_every_chunk_with_metadata():
    pages = [(1, "page one text"), (2, " ".join(["word"] * 500))]
    texts, payloads = build_chunks(pages, {"patient_id": 7, "document_id": 3})
    assert len(texts) == len(payloads) == 3  # page 1 = 1 chunk, page 2 = 2 chunks
    assert all(p["patient_id"] == 7 and p["document_id"] == 3 for p in payloads)
    assert [p["page_number"] for p in payloads] == [1, 2, 2]
    assert [p["chunk_index"] for p in payloads] == [0, 1, 2]
    assert payloads[0]["text"] == "page one text"
