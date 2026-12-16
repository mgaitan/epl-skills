#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pcre2>=0.7.1"]
# ///
"""Revisa capítulos XHTML con búsquedas guardadas de Sigil. Sin escritura por defecto."""

import argparse
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET


def decode(value):
    if value.startswith('"') and value.endswith('"'):
        value = value[1:-1]

    def unescape(match):
        key = match[1]
        if key.startswith("x"):
            return chr(int(key[1:], 16))
        return {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", '"': '"'}[key]

    return re.sub(r'\\(x[\da-fA-F]{1,4}|[nrt\\"])', unescape, value)


def read_rules(path):
    entries = {}
    size = None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        field, _, value = line.partition("=")
        if field == "size":
            size = int(value)
        m = re.fullmatch(r"(\d+)\\(Name|Find|Replace)", field)
        if m:
            entries.setdefault(int(m[1]), {})[m[2]] = decode(value)
    if (
        not size
        or sorted(entries) != list(range(1, size + 1))
        or any(
            not r.get("Find") or "Name" not in r or "Replace" not in r
            for r in entries.values()
        )
    ):
        raise ValueError("Catálogo incompleto o incompatible")
    return dict(sorted(entries.items()))


def expand(match, replacement):
    if replacement.strip() == "*** NO HAY ***":
        return None
    replacement = re.sub(r"\\g\{(\w+)\}", r"\\g<\1>", replacement)
    parts = re.split(r"\\([LU])(.*?)\\E", replacement)
    result = match.expand(parts[0])
    for pos in range(1, len(parts), 3):
        value = match.expand(parts[pos + 1])
        result += (
            value.upper() if parts[pos] == "U" else value.lower()
        ) + match.expand(parts[pos + 2])
    return result


def chapter(path):
    return path.suffix == ".xhtml" and path.stem.lower() not in {
        "cubierta",
        "titulo",
        "sinopsis",
        "info",
        "toc",
        "autor",
        "dedicatoria",
        "epigrafe",
        "notas",
        "portada",
        "creditos",
        "indice",
    }


def main():
    import pcre2 as regex

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ini", type=Path)
    parser.add_argument("files", type=Path, nargs="*")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--rule", type=int, help="Número mostrado por --list")
    parser.add_argument(
        "--review",
        type=Path,
        help="Confirmar cada cambio y guardar copias en una carpeta nueva",
    )
    args = parser.parse_args()
    rules = read_rules(args.ini)
    if args.list:
        for key, row in rules.items():
            print(key, row["Name"])
        return 0
    if args.rule is not None:
        if args.rule not in rules:
            parser.error("Regla desconocida")
        rules = {args.rule: rules[args.rule]}
    if not args.files or any(not chapter(f) for f in args.files):
        parser.error("Indica únicamente capítulos XHTML, sin páginas fijas")
    if args.review:
        if args.rule is None or len({f.name for f in args.files}) != len(args.files):
            parser.error("Revisar una sola regla y nombres únicos")
        args.review.mkdir()
    errors = 0
    for file in args.files:
        source = file.read_bytes().decode("utf8")
        body = re.search(r"<body\b[^>]*>", source)
        end = source.rfind("</body>")
        if not body or end < body.end():
            parser.error(f"{file.name}: falta body XHTML")
        for key, row in rules.items():
            try:
                # PCRE2 moderno prohíbe \K en la condición de una rama.
                # Si se exige una letra y luego se consume espacio en la misma
                # posición, la rama afirmativa es imposible con o sin el reset.
                find = row["Find"].replace(r"(?(?=\pL\K</p>", r"(?(?=\pL</p>")
                pattern = regex.compile(find)
                changes = []
                matches = pattern.finditer(source)
                for match in matches:
                    if match.start() < body.end() or match.end() > end:
                        continue
                    new = expand(match, row["Replace"])
                    if new == match[0]:
                        continue
                    a, b = match.span()
                    print(
                        json.dumps(
                            dict(
                                file=file.name,
                                line=source.count("\n", 0, a) + 1,
                                rule=key,
                                name=row["Name"],
                                before=match[0],
                                after=new,
                                context=source[max(0, a - 45) : b + 45],
                            ),
                            ensure_ascii=False,
                        )
                    )
                    if (
                        args.review
                        and new is not None
                        and input("¿Aplicar? [s/N] ").lower() == "s"
                    ):
                        changes.append((a, b, new))
                if args.review:
                    for a, b, new in reversed(changes):
                        source = source[:a] + new + source[b:]
                    ET.fromstring(source)
                    with (args.review / file.name).open("xb") as out:
                        out.write(source.encode("utf8"))
            except (
                regex.error,
                regex.LibraryError,
                IndexError,
                ET.ParseError,
                ValueError,
            ) as exc:
                print(file.name, key, type(exc).__name__, str(exc), file=sys.stderr)
                errors += 1
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
