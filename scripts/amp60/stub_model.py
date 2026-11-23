#!/usr/bin/env python3
"""A scripted stand-in for both seats of vision mode vdm. For pipeline tests only.

    python3 scripts/stub_model.py --port 8123 [--log requests.jsonl]

It is NOT a model and its episodes are NOT results. Adapted from clearance-hub
scripts/stub_commander.py. ops/episode.sbatch runs two of these, one per server of the models
file (coder and vision), so both routes are exercised.

A request with tools is the coder seat; the script step is chosen by how many assistant turns
the request already holds:
  0  python LOOK: perceived objects, a frame and depth, a camera question, an annotated view
  1  python MOVE: a 5 cm lift (amp1_basic) or an assisted pick_verified of the yellow object
     (amp1_assistive), then a wrist question and an annotated view of a second camera
  2  finish_episode
  3  submit_report (key_images names the annotated view the code saved)
  4+ plain text
When the request asks for usage on every chunk (the coder's --thinking-budget, patch 0010), each
step's reasoning streams in REASONING_PIECES pieces of PIECE_TOKENS tokens, so a small budget cuts
it; the resumed request (continue_final_message) gets that step's call without reasoning.
A request without tools is the vision seat (or `amp doctor`): the answer says how many images
it received. With --log, every request is recorded as one JSON line: seat, max_tokens,
chat_template_kwargs, image count, and the text parts of a vision request (first 300 characters
each), so the episode check can see what each seat was sent.

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOOK = '''import os
obs = ep.observe()
print("instruction:", obs.get("instruction"), "| budget:", ep.budget())
cams = sorted(ep.cameras(obs))
print("cameras:", cams)
objs = ep.objects(obs)
for o in objs:
    c = None if o.centroid is None else [round(float(v), 3) for v in o.centroid]
    print("object", o.id, repr(o.label), "centroid", c)
print("perception notes:", getattr(objs, "notes", None))
cam = "ego_l" if "ego_l" in cams else cams[0]
print("frame", ep.rgb(cam).shape, "depth", ep.depth(cam).shape)
show(camera=cam, caption="Which object is the banana and which is the bowl?")
img = ep.annotate(cam, objects=True)
os.makedirs("images", exist_ok=True)
img.save("images/stub_ids.png")
show(img, caption="ids on " + cam + ": which id is the banana, which the bowl?")
'''
MOVE = '''cams = sorted(ep.cameras())
if hasattr(ep, "pick_verified"):          # amp1_assistive: an assisted, verified pick
    objs = list(ep.objects())
    pick = next((o for o in objs if "yellow" in str(o.label)), objs[0] if objs else None)
    print("assisted pick of", None if pick is None else (pick.id, pick.label))
    v = ep.pick_verified(pick.id, max_tries=1) if pick is not None else None
    print("pick ok", getattr(v, "ok", None), "|", getattr(v, "message", None))
else:                                     # amp1_basic: a 5 cm lift
    tcp = ep.observe()["robot"]["tcp_pose"]
    pv = ep.preview([rh.waypoint(3.0, rh.offset_pose(tcp, dz=0.05))])
    print("preview ok", pv["ok"], rh.explain(pv))
    if pv["ok"]:
        r = ep.execute(pv)
        print("chunk", (r.get("last_chunk") or {}).get("status"))
obs = ep.observe()
print("tcp z after", round(float(obs["robot"]["tcp_pose"][2]), 3), "| held", obs.get("held"))
show(camera="wrist" if "wrist" in cams else cams[-1], caption="Is anything between the fingers?")
side = "ego_r" if "ego_r" in cams else cams[0]
show(ep.annotate(side, objects=True), caption="ids on " + side + " after the motion")
'''
REPORT = {
    "outcome_belief": "failure",
    "interpretation": "Scripted stand-in: the instruction was read but not acted on.",
    "plan": "Pipeline test of vision vdm: perceive, ask the vision model, lift 5 cm, end.",
    "steps": [
        {"what": "read objects, depth and a frame; asked about a camera and an annotated view",
         "why": "exercise vision mode vdm", "result": "see agent.vdm.* in the trace"},
        {"what": "lifted 5 cm; asked about the wrist camera and a second annotated view",
         "why": "a diff with views", "result": "see the trace"},
        {"what": "finish_episode", "why": "the script is over", "result": "episode ended"},
    ],
    "key_images": [{"path": "images/stub_ids.png", "caption": "perceived ids, first scene camera"}],
    "diagnosis": "Not attempted: a fixed script, not a model.",
    "lessons": "none",
}

REASONING_PIECES, PIECE_TOKENS = 8, 15     # 120 reasoning tokens per step with per-chunk usage
_log_lock = threading.Lock()
LOG: str | None = None


def image_count(body: dict) -> int:
    return sum(1 for m in body.get("messages") or [] if isinstance(m.get("content"), list)
               for p in m["content"] if isinstance(p, dict) and p.get("type") == "image_url")


def record(body: dict, seat: str) -> None:
    if not LOG:
        return
    row = {"t": round(time.time(), 3), "seat": seat, "model": body.get("model"),
           "max_tokens": body.get("max_tokens"), "chat_template_kwargs": body.get("chat_template_kwargs"),
           "images": image_count(body), "messages": len(body.get("messages") or []),
           "continuous_usage": bool((body.get("stream_options") or {}).get("continuous_usage_stats")),
           "continue_final_message": bool(body.get("continue_final_message"))}
    if seat == "vision":
        row["texts"] = [p.get("text", "")[:300] for m in body.get("messages") or []
                        for p in (m["content"] if isinstance(m.get("content"), list) else
                                  [{"text": m.get("content") or ""}])
                        if isinstance(p, dict) and "text" in p]
    with _log_lock, open(LOG, "a") as f:
        f.write(json.dumps(row) + "\n")


def step(body: dict) -> tuple[str, str, dict | None]:
    """(reasoning, content, tool call or None) for the next turn of the script; a resumed reply
    (continue_final_message) is the turn its final assistant message began."""
    tools = [t["function"]["name"] for t in body.get("tools") or []]
    if not tools:
        record(body, "vision")
        return "", f"Stub vision model: I received {image_count(body)} image(s). This is a fixed reply, not a description.", None
    record(body, "coder")
    turn = sum(1 for m in body.get("messages") or [] if m.get("role") == "assistant")
    if body.get("continue_final_message"):
        turn -= 1
    if turn == 0:
        return "Scripted step 1: look.", "", {"name": "python", "arguments": {"code": LOOK}}
    if turn == 1:
        return "Scripted step 2: one small motion.", "", {"name": "python", "arguments": {"code": MOVE}}
    if turn == 2:
        return "Scripted step 3: end.", "", {
            "name": "finish_episode", "arguments": {"reason": "stub: vdm pipeline test, task not attempted"}}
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
    resumed = bool(body.get("continue_final_message"))
    per_chunk = bool((body.get("stream_options") or {}).get("continuous_usage_stats"))
    if reasoning and resumed:
        reasoning = ""            # the reply's reasoning is already in its final message
    if reasoning and per_chunk:   # long enough for a small --thinking-budget to cut
        for i in range(REASONING_PIECES):
            c = chunk({"reasoning_content": f"{reasoning} (piece {i + 1}) " if i == 0 else f"(piece {i + 1}) "})
            c["usage"] = {"prompt_tokens": 0, "completion_tokens": PIECE_TOKENS * (i + 1)}
            out.append(c)
    elif reasoning:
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

    def log_message(self, fmt: str, *args) -> None:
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
    global LOG
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--log", default=None, help="append one JSON line per request here")
    a = ap.parse_args(argv)
    LOG = a.log
    print(f"[stub] scripted stand-in for vision mode vdm on http://{a.host}:{a.port}/v1 (not a model)", flush=True)
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
