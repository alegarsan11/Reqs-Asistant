import pytest

from reqs_asistant.core.standard_assistant import StandardAssistant
from reqs_asistant.errors import ReqsAsistantError


def test_answers_with_the_relevant_summary_sections(make_engine):
    engine = make_engine("MC/DC se exige en nivel A.")

    result = StandardAssistant(engine).ask("¿Qué cobertura estructural MC/DC exige el nivel A?")

    assert result.answer == "MC/DC se exige en nivel A."
    assert any("§6.4.4" in source for source in result.sources)
    assert not result.uses_local_copy
    assert "MC/DC" in engine.calls[0]["prompt"]


def test_local_copy_is_added_to_the_context(make_engine, tmp_path):
    copy = tmp_path / "do-178c.txt"
    copy.write_text("Structural coverage analysis: local marker text.", encoding="utf-8")
    engine = make_engine("ok")

    result = StandardAssistant(engine, copy).ask("structural coverage")

    assert result.uses_local_copy
    assert "local marker text" in engine.calls[0]["prompt"]


def test_every_document_of_a_folder_is_searched(make_engine, tmp_path):
    folder = tmp_path / "standards"
    (folder / "faa").mkdir(parents=True)
    (folder / "faa" / "ac-20-115d.txt").write_text("Tool qualification marker.", "utf-8")
    (folder / "notes.md").write_text("Unrelated cooking notes.", "utf-8")
    (folder / "image.png").write_bytes(b"tool qualification")
    engine = make_engine("ok")

    result = StandardAssistant(engine, folder).ask("tool qualification")

    assert result.uses_local_copy
    assert "faa/ac-20-115d.txt, líneas 1-1" in result.sources
    assert "cooking" not in engine.calls[0]["prompt"]


def test_pdf_copy_is_rejected(make_engine, tmp_path):
    copy = tmp_path / "do-178c.txt"
    copy.write_bytes(b"%PDF-1.7")

    with pytest.raises(ReqsAsistantError, match="pdftotext"):
        StandardAssistant(make_engine(), copy).ask("coverage")
