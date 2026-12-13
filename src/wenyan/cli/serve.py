from __future__ import annotations

import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Annotated
from urllib.parse import parse_qs, unquote, urlsplit

import typer

from wenyan.bootstrap import build_job_context
from wenyan.cli import app
from wenyan.cli.status_scope import build_status_payload

STATUS_PREFIX = "/api/status/"


def status_json(repo_root: Path, document: str, query: dict[str, list[str]]) -> dict[str, object]:
    """Live status payload for the web app's status view. Raises ValueError on unknown refs."""
    ctx = build_job_context(repo_root)
    entry = ctx.registry.resolve(document)
    if entry.document_id is None:
        raise ValueError(f"document {document} has not been ingested")
    payload, display = build_status_payload(
        ctx.artifacts,
        entry.document_id,
        entry.slug or document,
        chapter=query.get("chapter", [None])[0],
        paragraph=query.get("paragraph", [None])[0],
        segment=query.get("segment", [None])[0],
    )
    return payload.model_dump(mode="json", by_alias=True) | {
        "handles": {
            "chapter": display.chapter_handle,
            "paragraph": display.paragraph_handle,
            "segment": display.segment_handle,
        },
    }


class _Handler(SimpleHTTPRequestHandler):
    def end_headers(self) -> None:
        # Revalidate every file so newly packaged content shows up on a normal reload.
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if not url.path.startswith(STATUS_PREFIX):
            super().do_GET()
            return
        root = Path(self.directory)
        try:
            body: dict[str, object] = status_json(root, unquote(url.path.removeprefix(STATUS_PREFIX)), parse_qs(url.query))
            code = 200
        except ValueError as exc:
            body, code = {"error": str(exc)}, 404
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@app.command("serve")
def serve_cmd(
    port: Annotated[int, typer.Option(help="Port to listen on.")] = 8000,
    host: Annotated[str, typer.Option(help="Interface to bind.")] = "127.0.0.1",
) -> None:
    """Serve the repo root for the web app, plus live preprocessing status at /api/status/<document>."""
    server = ThreadingHTTPServer((host, port), partial(_Handler, directory=str(Path.cwd())))
    typer.echo(f"http://{host}:{port}/web/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
