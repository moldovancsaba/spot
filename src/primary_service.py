"""Shared primary-lane service: ONE resident copy of the 8B primary serves every worker over HTTP.

The memory crisis was rooted in each segment worker loading its own 8B copy (16 GB for two workers).
This service keeps a single resident copy (~8 GB) and answers /v1/classify on loopback; the workers
route their primary lane (and deliberation re-votes) through it and fall back to in-process MLX if it
is ever down. Single-threaded on purpose: MLX generation is stream-affine and two concurrent requests
would only serialize inside the process anyway; the primary generation is short (~2-4 s).

Supervised by launchd (com.spot.primary-service, KeepAlive). The judge (JEV) is the proven pattern this
follows.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 8771


def _build_handler(model, tokenizer, prompt_builder, parse_json):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):  # noqa: A002 - no request logging (source text)
            return

        def _send(self, status: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802 - HTTPServer API
            if self.path == "/health":
                self._send(200, {"status": "ok", "model_version": MODEL_VERSION,
                                 "adapter_version": ADAPTER_VERSION})
                return
            self._send(404, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802 - HTTPServer API
            if self.path != "/v1/classify":
                self._send(404, {"error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
                request = json.loads(self.rfile.read(length).decode("utf-8"))
                prompt = str(request.get("prompt") or "")
                if not prompt:
                    raise ValueError("missing prompt")
                obj = _generate(prompt)
                self._send(200, obj)
            except Exception as exc:  # noqa: BLE001 - a service must answer, never crash
                self._send(500, {"error": type(exc).__name__, "detail": str(exc)[:200]})

    return Handler


def _generate(prompt: str) -> dict:
    from mlx_lm import generate
    from mlx_lm.sample_utils import make_sampler

    formatted = (
        TOKENIZER.apply_chat_template([{"role": "user", "content": prompt}],
                                      add_generation_prompt=True, tokenize=False)
        if getattr(TOKENIZER, "chat_template", None) else prompt
    )
    raw = generate(MODEL, TOKENIZER, prompt=formatted, max_tokens=96,
                   sampler=make_sampler(temp=0.0), verbose=False)
    from src.classifier import _extract_last_json_object, strip_reasoning_artifacts

    txt = strip_reasoning_artifacts(raw)
    obj = _extract_last_json_object(txt)
    return obj if obj else {"raw_text": txt}


def main() -> int:
    """Single-threaded HTTPServer on --port (default 8771); one resident 8B copy serves all workers."""
    global MODEL, TOKENIZER, MODEL_VERSION, ADAPTER_VERSION

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", required=True)
    ap.add_argument("--adapter", default="")
    ap.add_argument("--port", type=int, default=PORT)
    args = ap.parse_args()

    from mlx_lm import load

    MODEL, TOKENIZER = load(args.model, adapter_path=args.adapter or None)
    MODEL_VERSION = args.model
    ADAPTER_VERSION = os.path.basename(args.adapter.rstrip("/")) if args.adapter else "base-only"

    server = HTTPServer(("127.0.0.1", args.port), _build_handler(MODEL, TOKENIZER, None, None))
    print(f"primary service on 127.0.0.1:{args.port} model={MODEL_VERSION} adapter={ADAPTER_VERSION}",
          flush=True)
    server.serve_forever()
    return 0


MODEL = None
TOKENIZER = None
MODEL_VERSION = ""
ADAPTER_VERSION = ""


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    raise SystemExit(main())
