#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pytest"]
# ///
from pathlib import Path

import pytest
from compare_words import compare, index


def test_inline_blocks_and_frequency(tmp_path: Path):
    source = tmp_path / "page.txt"
    source.write_text("Cafe\u0301 café pan otro")
    book = tmp_path / "chapter.xhtml"
    book.write_text(
        '<html xmlns="http://www.w3.org/1999/xhtml"><head><title>otro</title></head><body><p>ca<i>fé</i></p><p>pan</p><p>nuevo</p></body></html>'
    )
    report = compare(index([source]), index([book]), "ocr")
    assert report["source_type"] == "ocr"
    assert [(d["word"], d["source"], d["book"]) for d in report["differences"]] == [
        ("café", 2, 1),
        ("nuevo", 0, 1),
        ("otro", 1, 0),
    ]
    assert report["differences"][1]["book_examples"][0]["context"] == "café pan nuevo"
    assert source.read_text() == "Cafe\u0301 café pan otro"


def test_empty_page_is_not_a_match(tmp_path: Path):
    p = tmp_path / "blank.txt"
    p.write_text("123¹")
    with pytest.raises(ValueError):
        index([p])
