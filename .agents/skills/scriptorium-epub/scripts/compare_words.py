#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Contrasta vocabulario y frecuencias entre dos conjuntos de pasajes equivalentes."""

import argparse
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET


def body(path):
    if path.suffix.lower() == ".txt":
        return path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() != ".xhtml":
        raise ValueError(f"Se esperaba TXT o XHTML: {path}")
    root = ET.parse(path).find("{*}body")
    if root is None:
        raise ValueError(f"Sin body: {path}")
    blocks = {
        "p",
        "div",
        "section",
        "li",
        "td",
        "th",
        "tr",
        "br",
        "hr",
        "blockquote",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "sup",
    }

    def walk(node):
        yield node.text or ""
        for child in node:
            tag = child.tag.split("}")[-1]
            if tag in blocks:
                yield " "
            if tag not in {"style", "script"}:
                yield from walk(child)
            if tag in blocks:
                yield " "
            yield child.tail or ""

    return "".join(walk(root))


def index(paths):
    entries = defaultdict(list)
    for path in paths:
        text = " ".join(unicodedata.normalize("NFC", body(path)).split())
        letters = "".join(c if c.isalpha() else " " for c in text)
        matches = list(re.finditer(r"[^ ]+", letters))
        if not matches:
            raise ValueError(f"Sin palabras extraídas: {path}")
        for m in matches:
            entries[m[0].casefold()].append((str(path), m.start(), text))
    return entries


def sample(hits):
    return [
        dict(file=f, offset=i, context=t[max(0, i - 35) : i + 55])
        for f, i, t in hits[:3]
    ]


def compare(source, book, quality):
    rows = []
    for word in sorted(source.keys() | book.keys()):
        a, b = source.get(word, []), book.get(word, [])
        if len(a) != len(b):
            rows.append(
                dict(
                    word=word,
                    source=len(a),
                    book=len(b),
                    source_examples=sample(a),
                    book_examples=sample(b),
                )
            )
    return dict(
        source_type=quality,
        review="Cotejar con imagen de página u otro testimonio"
        if quality != "digital"
        else "Cotejar los pasajes con la edición fuente",
        source_tokens=sum(map(len, source.values())),
        book_tokens=sum(map(len, book.values())),
        differences=rows,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, nargs="+", required=True)
    parser.add_argument("--book", type=Path, nargs="+", required=True)
    parser.add_argument(
        "--source-type",
        choices=["digital", "transcription", "ocr", "unknown"],
        default="unknown",
    )
    args = parser.parse_args()
    try:
        report = compare(index(args.source), index(args.book), args.source_type)
    except (OSError, ValueError, ET.ParseError) as error:
        parser.error(str(error))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
