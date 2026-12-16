#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow", "css-parser", "fonttools", "lxml"]
# ///
"""Ejecuta los cuatro motores de una instalación local de confianza."""

import argparse
import contextlib
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import types
from pathlib import Path


def java(bk, *args):
    """Conservar solo diagnósticos que el adaptador de cada motor puede leer."""
    run = subprocess.run(args, capture_output=True, text=True, timeout=120)
    if run.returncode:
        jar = Path(args[args.index("-jar") + 1]).name
        # EPUBCheck lee stderr. El validador CSS combina ambas salidas en español.
        output = "\n".join((run.stdout, run.stderr)).strip()
        if jar == "epubcheck.jar":
            diagnostic = re.search(r"^(?:ERROR|FATAL)\([A-Z]+-\d+\):", run.stderr, re.M)
        elif jar == "css-validator.jar":
            diagnostic = (
                "Disculpas! Hemos encontrado las siguientes errores" in output
                and re.search(r"^\s*Line\s+:\s+\d+\s+", output, re.M)
            )
        else:
            diagnostic = False
        if not diagnostic:
            raise RuntimeError(
                f"{jar}: Java terminó con código {run.returncode} sin diagnóstico "
                f"reconocible del validador: {output[:500]}"
            )
    return [run.stdout, run.stderr]


def validate(epub, plugin, launcher, root):
    private = root / "plugin"
    shutil.copytree(plugin, private)
    book = root / "input.epub"
    shutil.copyfile(epub, book)
    digest = hashlib.sha256(book.read_bytes()).hexdigest()
    sys.path[:0] = [str(private), str(launcher)]
    # Sustituir únicamente la salida de progreso de la interfaz gráfica.
    gui = types.ModuleType("utils.W_main")
    gui.log = lambda *args: None
    sys.modules[gui.__name__] = gui
    from utils.contenedor import Sigilbk as session
    from utils.ePLCombi import plugin as engines

    session.plugin = str(private)
    session.independiente = True
    session.outtemp = str(root / "work")
    session.ebook = str(root / "work/ebook")
    session.outdir = str(root / "work/out")
    session.Configura = dict(
        Extras=True, modificar=False, pantalla=False, warnings=True
    )
    from zipfile import ZipFile

    from bookcontainer import BookContainer
    from opf_parser import Opf_Parser
    from utils.contenedor import ePL_var
    from utils.ePLCount.plugin import cuenta_paginas
    from wrapper import Wrapper

    with ZipFile(book) as archive:
        archive.extractall(session.ebook)
    opf = "OEBPS/content.opf"
    op = Opf_Parser(str(Path(session.ebook) / opf), opf)
    out = Path(session.outdir)
    out.mkdir()
    cfg = [opf, str(launcher), str(root)]
    if sys.platform.startswith("linux"):
        cfg.append("")
    cfg += ["es", "es", "False", str(book), "light", "", "", "", "", "", "", ""]
    (out / "sigil.cfg").write_text("\n".join(cfg), encoding="utf8")
    bk = session.bk = BookContainer(
        Wrapper(session.ebook, session.outdir, op, str(root), private.name)
    )
    bk.Configura = session.Configura
    bk.ePL = session.ePL = ePL_var(bk)
    bk.ePL.epub_path = str(book)
    bk.ePL.epub = epub.name
    bk.ePL.pag = str(cuenta_paginas(bk))

    engines.jarWrapper = java
    results = {}
    for name, run in [
        ("FlightCrew", engines.mira_FC),
        ("EPUBCheck", engines.mira_epubcheck),
        ("CSS", engines.mira_cssv),
        ("ePLValidator", engines.mira_ePLV),
    ]:
        bk.ePL.lista_errores = []
        try:
            with contextlib.chdir(root):
                if run(bk):
                    raise RuntimeError("Motor incompatible")
        except Exception as exc:
            bk.ePL.lista_errores.append(
                ["error", None, None, f"{type(exc).__name__}: {exc}", None]
            )
        results[name] = bk.ePL.lista_errores
    return digest, results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("epub", type=Path)
    parser.add_argument("--plugin", required=True, type=Path)
    parser.add_argument("--launcher", required=True, type=Path)
    args = parser.parse_args()
    for path in (
        args.launcher / "wrapper.py",
        args.plugin / "utils/ePLCombi/plugin.py",
        args.epub,
    ):
        if not path.is_file():
            parser.error(f"Falta {path}")
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(sys.stderr):
        digest, results = validate(
            args.epub, args.plugin.resolve(), args.launcher.resolve(), Path(tmp)
        )
    print(
        json.dumps(dict(sha256=digest, results=results), ensure_ascii=False, indent=2)
    )
    return int(any(row[0] == "error" for rows in results.values() for row in rows))


if __name__ == "__main__":
    sys.exit(main())
