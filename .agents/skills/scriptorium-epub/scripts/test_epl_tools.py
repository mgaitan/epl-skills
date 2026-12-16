#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pytest", "pcre2>=0.7.1"]
# ///
import json
import sys

import pytest

import epl_regex
import epl_validate


def test_ini_review(tmp_path, monkeypatch, capsys):
    pytest.importorskip("pcre2")
    ini = tmp_path / "rules.ini"
    ini.write_text(r"""[search_entries]
1\Name=Prueba \xf3
1\Find="(?<word>hola)"
1\Replace=\\U\\g{word}\\E
size=1""")
    assert epl_regex.read_rules(ini)[1]["Name"] == "Prueba ó"
    file = tmp_path / "cap01.xhtml"
    file.write_text("<html><head><title>hola</title></head><body>hola</body></html>")
    argv = ["review", str(ini), str(file)]
    monkeypatch.setattr(sys, "argv", argv)
    assert epl_regex.main() == 0
    assert json.loads(capsys.readouterr().out)["after"] == "HOLA"
    out = tmp_path / "copy"
    monkeypatch.setattr(sys, "argv", argv + ["--rule", "1", "--review", str(out)])
    monkeypatch.setattr("builtins.input", lambda prompt: "s")
    assert epl_regex.main() == 0
    assert (out / file.name).read_text() == file.read_text().replace(
        ">hola</body>", ">HOLA</body>"
    )
    assert "HOLA" not in file.read_text()


def test_fixed_pages_and_incomplete_ini(tmp_path):
    for name in ["TOC", "titulo", "info", "sinopsis", "cubierta", "autor", "notas"]:
        assert not epl_regex.chapter(tmp_path / (name + ".xhtml"))
    ini = tmp_path / "bad.ini"
    ini.write_text("size=2")
    with pytest.raises(ValueError):
        epl_regex.read_rules(ini)


@pytest.mark.parametrize("level,status", [("warning", 0), ("error", 1)])
def test_validation_exit(tmp_path, monkeypatch, capsys, level, status):
    for name in ("book.epub", "wrapper.py", "utils/ePLCombi/plugin.py"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "validate",
            str(tmp_path / "book.epub"),
            "--launcher",
            str(tmp_path),
            "--plugin",
            str(tmp_path),
        ],
    )
    monkeypatch.setattr(
        epl_validate,
        "validate",
        lambda *args: ("hash", {"engine": [[level, None, None, "test", None]]}),
    )
    assert epl_validate.main() == status
    assert json.loads(capsys.readouterr().out)["results"]["engine"][0][0] == level


def test_private_script(tmp_path):
    import runpy

    rules = {1: {"Name": "Caso", "Find": r"(a)", "Replace": r"\1"}}
    out = tmp_path / "local.py"
    epl_regex.embed(rules, out)
    assert runpy.run_path(str(out))["PRIVATE_RULES"] == rules
    with pytest.raises(FileExistsError):
        epl_regex.embed(rules, out)
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "HEAD").touch()
    with pytest.raises(ValueError):
        epl_regex.embed(rules, tmp_path / "tracked.py")


@pytest.mark.parametrize("jar", ["epubcheck.jar", "css-validator.jar"])
@pytest.mark.parametrize(
    "stdout,stderr",
    [
        (
            "Error occurred during initialization of VM\nCould not reserve enough space",
            "",
        ),
        ("", "Unable to access jarfile"),
        ("Validating using EPUB version 2.0.1 rules.", "Exception in thread main"),
        ("", ""),
    ],
)
def test_java_failure(monkeypatch, jar, stdout, stderr):
    result = epl_validate.subprocess.CompletedProcess([], 1, stdout, stderr)
    monkeypatch.setattr(epl_validate.subprocess, "run", lambda *a, **kw: result)
    with pytest.raises(RuntimeError, match="sin diagnóstico") as error:
        epl_validate.java(None, "java", "-jar", jar)
    assert (stdout or stderr) in str(error.value)


@pytest.mark.parametrize(
    "jar,code,stdout,stderr",
    [
        ("epubcheck.jar", 0, "No errors or warnings detected.", ""),
        (
            "epubcheck.jar",
            1,
            "Validation finished",
            "ERROR(RSC-005): book.epub: invalid",
        ),
        ("epubcheck.jar", 1, "", "FATAL(PKG-008): book.epub: unreadable"),
        (
            "css-validator.jar",
            1,
            "Disculpas! Hemos encontrado las siguientes errores\nLine : 4 invalid",
            "",
        ),
    ],
)
def test_java_forwards_validator_output(monkeypatch, jar, code, stdout, stderr):
    result = epl_validate.subprocess.CompletedProcess([], code, stdout, stderr)
    monkeypatch.setattr(epl_validate.subprocess, "run", lambda *a, **kw: result)
    assert epl_validate.java(None, "java", "-jar", jar) == [stdout, stderr]
