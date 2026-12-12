from pathlib import Path

import pytest

from wenyan.bootstrap import build_job_context
from wenyan.cli.serve import status_json
from wenyan.jobs.context import JobOptions
from wenyan.jobs.ingest_document import run_ingest_document
from wenyan.jobs.split_paragraphs import run_split_paragraphs
from conftest import install_sunzi_chapter_proposal


def test_status_json_resolves_refs_and_handles(tmp_workspace: Path) -> None:
    ctx = build_job_context(tmp_workspace)
    doc_id = run_ingest_document(ctx, tmp_workspace / "sources" / "documents" / "sunzi-bingfa", JobOptions()).artifact  # type: ignore[union-attr]
    chapter_id_value = install_sunzi_chapter_proposal(ctx, doc_id).chapters[0].id
    run_split_paragraphs(ctx, doc_id, chapter_id_value, JobOptions())

    body = status_json(tmp_workspace, "sunzi-bingfa", {"chapter": [str(chapter_id_value)]})

    assert body["scope"] == {"type": "chapter"}
    assert body["handles"] == {"chapter": "1", "paragraph": None, "segment": None}


def test_status_json_unknown_document_raises(tmp_workspace: Path) -> None:
    with pytest.raises(ValueError):
        status_json(tmp_workspace, "nope", {})
