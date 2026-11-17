#!/usr/bin/env python3
"""A scripted stand-in for an AMP1 commanding model. For pipeline tests only.

    python3 clearance-hub/scripts/stub_commander.py --port 8123

It is NOT a model and its episodes are NOT results: it answers every chat completion with
the next step of one fixed script, whatever the task. It exists so the AMP1 pipeline (the
harness on the host, RoboLab in the container, the kernel sandbox, one committed motion,
images in tool results, the traces) can be exercised on one simulator GPU without a
commander's GPUs. ops/amp_pilot.sbatch starts it with CLEARANCE_COMMANDER_STUB=1.

The script, chosen by how many assistant turns the request already holds:
  0  python: read the observation and show up to three camera images
  1  python: preview and execute a 5 cm lift of the tool, then show two images
  2  finish_episode
  3  submit_report (when that tool is offered)
  4+ plain text
A request without tools (the harness's `amp doctor` call) gets the word ok.

It speaks the part of the OpenAI chat-completions wire the harness uses: streamed chunks,
reasoning_content, native tool_calls, a usage chunk, [DONE]. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOOK = '''obs = ep.observe()
print("keys", sorted(obs))
print("instruction", obs.get("instruction"))
cams = sorted(ep.cameras(obs))
print("cameras", cams)
for c in cams[:3]:
    show(ep.rgb(c), c)
'''
LIFT = '''tcp = ep.observe()["robot"]["tcp_pose"]
pv = ep.preview([rh.waypoint(3.0, rh.offset_pose(tcp, dz=0.05))])
print("preview ok", pv["ok"], rh.explain(pv))
if pv["ok"]:
    print(ep.execute(pv))
for c in sorted(ep.cameras())[:2]:
    show(ep.rgb(c), c + " after")
'''
REPORT = {
    "outcome_belief": "failure",
    "interpretation": "Scripted stand-in commander: the instruction was read but not acted on.",
    "plan": "Pipeline test only: look, lift the tool 5 cm, end the episode.",
    "steps": [
        {"what": "observed and showed camera images", "why": "exercise sensing", "result": "see the trace"},
        {"what": "previewed and executed a 5 cm lift", "why": "exercise one committed motion",
         "result": "see the trace"},
        {"what": "ended the episode", "why": "the script is over", "result": "episode ended"},
    ],
    "key_images": [],
    "diagnosis": "The task was not attempted: this commander is a fixed script, not a model.",
    "lessons": "none",
}


def step(body: dict) -> tuple[str, str, dict | None]:
    """(reasoning, content, tool call or None) for the next turn of the script."""
    tools = [t["function"]["name"] for t in body.get("tools") or []]
    if not tools:
        return "", "ok", None
    turn = sum(1 for m in body.get("messages") or [] if m.get("role") == "assistant")
    if turn == 0:
        return "Scripted step 1: look.", "", {"name": "python", "arguments": {"code": LOOK}}
    if turn == 1:
        return "Scripted step 2: one small motion.", "", {"name": "python", "arguments": {"code": LIFT}}
    if turn == 2:
        return "Scripted step 3: end.", "", {
            "name": "finish_episode",
            "arguments": {"reason": "scripted stand-in commander: pipeline test, task not attempted"}}
    if turn == 3 and "submit_report" in tools:
        return "Scripted step 4: report.", "", {"name": "submit_report", "arguments": REPORT}
    return "", "The script is over.", None


def chunks(body: dict) -> list[dict]:
    reasoning, content, call = step(body)
    base = {"id": f"stub-{time.time_ns()}", "object": "chat.completion.chunk", "created": int(time.time()),
            "model": body.get("model", "stub")}

    def chunk(delta: dict, finish: str | None = None) -> dict:
        return {**base, "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}

    out = [chunk({"role": "assistant", "content": ""})]
    if reasoning:
        out.append(chunk({"reasoning_content": reasoning}))
    if content:
        out.append(chunk({"content": content}))
    if call:
        args = json.dumps(call["arguments"])
        half = len(args) // 2      # split, as a real server streams arguments in pieces
        out.append(chunk({"tool_calls": [{"index": 0, "id": f"call_{time.time_ns()}", "type": "function",
                                          "function": {"name": call["name"], "arguments": args[:half]}}]}))
        out.append(chunk({"tool_calls": [{"index": 0, "function": {"arguments": args[half:]}}]}))
    out.append(chunk({}, "tool_calls" if call else "stop"))
    prompt = len(json.dumps(body.get("messages") or [])) // 3
    completion = (len(reasoning) + len(content) + len(json.dumps(call or {}))) // 3 + 1
    out.append({**base, "choices": [], "usage": {"prompt_tokens": prompt, "completion_tokens": completion,
                                                 "total_tokens": prompt + completion}})
    return out


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args) -> None:  # one line per request on stdout
        print(f"[stub] {self.address_string()} {fmt % args}", flush=True)

    def _json(self, status: int, obj: dict) -> None:
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path.rstrip("/").endswith("/models"):
            self._json(200, {"object": "list", "data": [{"id": "stub", "object": "model"}]})
        else:
            self._json(404, {"error": {"message": f"no route {self.path}", "type": "not_found"}})

    def do_POST(self) -> None:
        if not self.path.rstrip("/").endswith("/chat/completions"):
            self._json(404, {"error": {"message": f"no route {self.path}", "type": "not_found"}})
            return
        body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
        payload = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks(body)) + "data: [DONE]\n\n"
        data = payload.encode()
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, required=True)
    a = ap.parse_args(argv)
    print(f"[stub] scripted stand-in commander on http://{a.host}:{a.port}/v1 (not a model)", flush=True)
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
