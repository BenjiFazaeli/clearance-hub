#!/usr/bin/env python3
"""Check that a served commanding model speaks the wire the AMP1 harness uses.

    python3 clearance-hub/scripts/check_commander_wire.py --base-url http://<host>:<port>/v1 \
        --model thinkingmachines/Inkling-2-Small

The harness (apple-aiml-research/ml-amp, src/amp/agents/llm/openai_chat.py) sends streamed
chat completions with four function tools and no tool_choice, puts camera images inside
tool-role messages, and replays the model's own turns (content, reasoning_content,
tool_calls). This script sends that shape without a simulator and checks that the server
and the model's chat template take it:

  1. the model is listed;
  2. a first turn returns a native tool call, with reasoning, usage and a closed stream;
  3. a second turn, with the first one replayed and six 1280 x 720 images in the tool
     result, returns a native tool call that shows the images were seen in order;
  4. (not with --quick) one request holding as many images as the harness keeps is accepted.

It also reports the prompt tokens one image costs, which the harness estimates at 920.
Standard library only, Python 3.9 or newer, so the host's python3 runs it. Exit status 0
when every check passes.
"""
from __future__ import annotations

import argparse
import base64
import json
import struct
import sys
import time
import urllib.error
import urllib.request
import zlib

COLOURS = {
    "red": (220, 30, 30),
    "green": (30, 170, 60),
    "blue": (40, 70, 220),
    "yellow": (240, 220, 40),
    "black": (10, 10, 10),
    "white": (245, 245, 245),
}
ORDER = ("blue", "yellow", "red", "white", "green", "black")
HARNESS_IMAGE_ESTIMATE = 920  # ceil(1280 / 32) * ceil(720 / 32), openai_chat.estimate_image_tokens

# The harness's four tools (src/amp/agents/tools.py), in the OpenAI function form it sends.
TOOLS = [
    {"type": "function", "function": {
        "name": "python",
        "description": "Run Python code in your persistent kernel (state survives between calls). "
                       "Returns stdout, stderr and the traceback and the images you show()ed.",
        "parameters": {"type": "object", "properties": {
            "code": {"type": "string", "description": "Python source to run."},
            "timeout_s": {"type": "number", "description": "Interrupt after this many seconds (default 600).",
                          "default": 600}}, "required": ["code"]}}},
    {"type": "function", "function": {
        "name": "view_image",
        "description": "Attach an image file from your working directory (e.g. images/0003_x.png).",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "finish_episode",
        "description": "End the episode. Call it once, when the task is done or cannot be done.",
        "parameters": {"type": "object", "properties": {"reason": {"type": "string"}}, "required": ["reason"]}}},
    {"type": "function", "function": {
        "name": "submit_report",
        "description": "Report on the episode after it has ended.",
        "parameters": {"type": "object", "properties": {
            "outcome_belief": {"type": "string", "enum": ["success", "failure", "unsure"]},
            "interpretation": {"type": "string"},
            "plan": {"type": "string"},
            "steps": {"type": "array", "items": {"type": "object", "properties": {
                "what": {"type": "string"}, "worked": {"type": "boolean"}}, "required": ["what", "worked"]}},
            "key_images": {"type": "array", "items": {"type": "string"}},
            "lessons": {"type": "array", "items": {"type": "string"}}},
            "required": ["outcome_belief", "interpretation", "plan", "steps"]}}},
]

SYSTEM = ("You command a robot arm by writing Python. Use the tools; do not describe what you "
          "would do. Follow the user's steps exactly.")
FIRST_USER = ("Step 1: call the python tool with exactly this code: print(6 * 7)\n"
              "Step 2: the tool result will hold six images, each one solid colour. Call "
              "finish_episode with reason set to the six colour names in the order the images "
              "appear, lower case, separated by commas, and nothing else.")


def png(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    """A solid-colour RGB PNG."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    row = b"\x00" + bytes(rgb) * width
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(row * height, 6)) + chunk(b"IEND", b""))


def image_part(name: str, width: int = 1280, height: int = 720) -> dict:
    data = base64.b64encode(png(width, height, COLOURS[name])).decode()
    return {"type": "image_url", "image_url": {"url": "data:image/png;base64," + data}}


class Stream:
    """One streamed chat completion, accumulated the way the harness accumulates it."""

    def __init__(self) -> None:
        self.content: list[str] = []
        self.reasoning: list[str] = []
        self.tool_calls: dict[int, dict] = {}
        self.finish_reason: str | None = None
        self.usage: dict | None = None
        self.done = False

    def feed(self, line: str) -> None:
        if not line.startswith("data:"):
            return
        data = line[5:].strip()
        if data == "[DONE]":
            self.done = True
            return
        event = json.loads(data)
        if event.get("usage"):
            self.usage = event["usage"]
        for choice in event.get("choices") or []:
            delta = choice.get("delta") or {}
            if delta.get("content"):
                self.content.append(delta["content"])
            reasoning = delta.get("reasoning_content") or delta.get("reasoning")
            if reasoning:
                self.reasoning.append(reasoning)
            for tc in delta.get("tool_calls") or []:
                slot = self.tool_calls.setdefault(tc.get("index", 0), {"id": None, "name": None, "arguments": ""})
                fn = tc.get("function") or {}
                slot["id"] = tc.get("id") or slot["id"]
                slot["name"] = fn.get("name") or slot["name"]
                slot["arguments"] += fn.get("arguments") or ""
            if choice.get("finish_reason"):
                self.finish_reason = choice["finish_reason"]

    def calls(self) -> list[dict]:
        return [self.tool_calls[i] for i in sorted(self.tool_calls)]

    def assistant_message(self) -> dict:
        """The turn as the harness replays it for a native-history model."""
        msg: dict = {"role": "assistant", "content": "".join(self.content)}
        if self.reasoning:
            msg["reasoning_content"] = "".join(self.reasoning)
        if self.tool_calls:
            msg["tool_calls"] = [{"id": c["id"], "type": "function",
                                  "function": {"name": c["name"], "arguments": c["arguments"]}}
                                 for c in self.calls()]
        return msg


def chat(base_url: str, body: dict, timeout: float) -> Stream:
    req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "accept": "text/event-stream"})
    out = Stream()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            for raw in resp:
                out.feed(raw.decode("utf-8", "replace").rstrip("\r\n"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:2000]}") from e
    return out


def request(model: str, messages: list[dict], effort: str, max_tokens: int) -> dict:
    return {"model": model, "messages": messages, "tools": TOOLS, "max_tokens": max_tokens,
            "stream": True, "stream_options": {"include_usage": True},
            "chat_template_kwargs": {"reasoning_effort": effort}}


def arguments(call: dict) -> dict:
    try:
        parsed = json.loads(call["arguments"]) if call["arguments"].strip() else {}
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def colours_in(text: str) -> list[str]:
    words = [w.strip(" .\"'") for w in text.lower().replace(";", ",").replace("\n", ",").split(",")]
    return [w for w in words if w in COLOURS]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-url", required=True, help="http://<host>:<port>/v1")
    ap.add_argument("--model", required=True, help="the served model name")
    ap.add_argument("--effort", default="high", help="reasoning_effort sent in chat_template_kwargs")
    ap.add_argument("--max-tokens", type=int, default=8000)
    ap.add_argument("--history-images", type=int, default=80,
                    help="images in the large request (the harness keeps up to 80)")
    ap.add_argument("--timeout", type=float, default=900.0, help="seconds per request, as in the harness")
    ap.add_argument("--quick", action="store_true", help="skip the large request")
    a = ap.parse_args(argv)

    failed: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> bool:
        print(f"{'PASS' if ok else 'FAIL'}  {name}{': ' + detail if detail else ''}", flush=True)
        if not ok:
            failed.append(name)
        return ok

    with urllib.request.urlopen(a.base_url.rstrip("/") + "/models", timeout=30) as resp:
        served = [m.get("id") for m in json.load(resp).get("data", [])]
    check("model is listed", a.model in served, f"served: {served}")

    # Turn 1: text only, expect the python tool call.
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": FIRST_USER}]
    t0 = time.time()
    try:
        first = chat(a.base_url, request(a.model, messages, a.effort, a.max_tokens), a.timeout)
    except RuntimeError as e:
        check("turn 1 request accepted", False, str(e))
        return 1
    calls = first.calls()
    code = arguments(calls[0]).get("code", "") if calls else ""
    check("turn 1 stream closed with [DONE]", first.done)
    check("turn 1 reports usage", bool(first.usage), json.dumps(first.usage))
    check("turn 1 native tool call to python", bool(calls) and calls[0]["name"] == "python" and "6" in code,
          f"{[(c['name'], c['arguments'][:120]) for c in calls]} in {time.time() - t0:.1f} s")
    check("turn 1 no tool call left in the text", "<tool_call>" not in "".join(first.content)
          and "invoke_tool" not in "".join(first.content), "".join(first.content)[:200])
    check("turn 1 reasoning is returned separately", bool(first.reasoning),
          f"{sum(map(len, first.reasoning))} characters")
    if not calls:
        return 1

    # Turn 2: the first turn replayed, and the tool result with six images in a tool-role message.
    parts = [{"type": "text", "text": "42\n"}] + [image_part(name) for name in ORDER]
    messages += [first.assistant_message(), {"role": "tool", "tool_call_id": calls[0]["id"], "content": parts}]
    t0 = time.time()
    try:
        second = chat(a.base_url, request(a.model, messages, a.effort, a.max_tokens), a.timeout)
    except RuntimeError as e:
        check("turn 2 request accepted (replayed turn, images in a tool message)", False, str(e))
        return 1
    check("turn 2 request accepted (replayed turn, images in a tool message)", True)
    check("turn 2 stream closed with [DONE]", second.done)
    calls2 = second.calls()
    reason = arguments(calls2[0]).get("reason", "") if calls2 else ""
    check("turn 2 native tool call to finish_episode", bool(calls2) and calls2[0]["name"] == "finish_episode",
          f"{[(c['name'], c['arguments'][:160]) for c in calls2]} in {time.time() - t0:.1f} s")
    check("turn 2 images in the tool message were seen, in order", tuple(colours_in(reason)) == ORDER,
          f"answered {colours_in(reason)}, shown {list(ORDER)}")
    if first.usage and second.usage:
        grown = second.usage.get("prompt_tokens", 0) - first.usage.get("prompt_tokens", 0)
        per_image = grown / len(ORDER)
        print(f"INFO  prompt grew by {grown} tokens with six 1280 x 720 images: at most {per_image:.0f} per image "
              f"(the harness estimates {HARNESS_IMAGE_ESTIMATE})", flush=True)

    # The harness keeps up to 80 images in its history, six per tool result.
    if not a.quick:
        big = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "Look at the cameras repeatedly."}]
        shown = 0
        while shown < a.history_images:
            n = min(6, a.history_images - shown)
            call_id = f"call_{shown:04d}"
            big.append({"role": "assistant", "content": "", "tool_calls": [
                {"id": call_id, "type": "function",
                 "function": {"name": "python", "arguments": json.dumps({"code": "show(ep.rgb())"})}}]})
            big.append({"role": "tool", "tool_call_id": call_id,
                        "content": [{"type": "text", "text": "ok"}]
                        + [image_part(ORDER[(shown + i) % len(ORDER)]) for i in range(n)]})
            shown += n
        t0 = time.time()
        try:
            third = chat(a.base_url, request(a.model, big, "low", 512), a.timeout)
            check(f"a request with {a.history_images} images is accepted", third.done,
                  f"prompt {third.usage.get('prompt_tokens') if third.usage else '?'} tokens in {time.time() - t0:.1f} s")
        except RuntimeError as e:
            check(f"a request with {a.history_images} images is accepted", False, str(e))

    print(f"{'FAILED: ' + ', '.join(failed) if failed else 'all checks passed'}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
