#!/usr/bin/env python3
"""Check that a served model speaks the wire the AMP1 text agent uses, in one of its two seats.

    python scripts/check_wire.py --role coder  --base-url http://<host>:<port>/v1 --model ricursiveAI/Ripple-65B-Preview
    python scripts/check_wire.py --role vision --base-url http://<host>:<port>/v1 --model google/gemma-4-31B-it

Adapted from clearance-hub scripts/check_commander_wire.py (which tests an image-reading coder).
In vision mode `vdm` the coder is text-only and a separate vision model describes the cameras:

coder (agents_text/loop.py through agents/llm/openai_chat.py, native history, no
chat_template_kwargs, no images anywhere):
  1. the model is listed;
  2. a first turn returns a native `python` tool call, streamed, with usage and no tool-call text
     left in the content;
  3. a second turn, with the first replayed (content, reasoning_content, tool_calls) and a text
     tool result, returns a native `finish_episode` call carrying the printed number;
  4. how many tokens the replayed reasoning adds when rendered (POST /tokenize; INFO only);
  5. a prompt longer than the context is refused with a 400 whose text the patched harness
     recognises as a context overflow (patches/0007);
  6. decode speed.

vision (agents_text/loop.py vdm_ask: one system text and one user message of text and images,
no tools, chat_template_kwargs {"enable_thinking": false}, max_tokens 4096):
  1. the model is listed;
  2. six solid-colour 1280 x 720 images in one user message are named in order;
  3. an annotated view (boxes labelled obj3 and obj5, as ep.annotate draws them) is answered
     with the label, under the words-only rule of vision mode `vdm`;
  4. max_tokens above the context is refused (why the registry caps it; INFO only).

Standard library only, except that the vision role needs Pillow to draw the annotated view (run
it with the amp-split environment's python). Exit status 0 when every check passes.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import re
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

# The text agent's tools in vision mode vdm (agents_text/tools.py: view_image is dropped).
TOOLS = [
    {"type": "function", "function": {
        "name": "python",
        "description": "Run Python code in your persistent kernel (state survives between calls). "
                       "Returns stdout, stderr and the traceback.",
        "parameters": {"type": "object", "properties": {
            "code": {"type": "string", "description": "Python source to run."},
            "timeout_s": {"type": "number", "description": "Interrupt after this many seconds (default 600).",
                          "default": 600}}, "required": ["code"]}}},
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

CODER_SYSTEM = ("You command a robot arm by writing Python. Use the tools; do not describe what you "
                "would do. Follow the user's steps exactly.")
CODER_USER = ("Step 1: call the python tool with exactly this code: print(6 * 7)\n"
              "Step 2: after the tool result arrives, call finish_episode with reason set to the "
              "number the code printed, and nothing else.")

# The words-only rule as vision mode vdm sends it (patches/0004, surface.VDM_PROMPTS
# "qualitative_vdm"); keep the two in step.
QUALITATIVE_VDM = (
    "Describe positions, sizes and distances only in words: relative to the gripper, the robot "
    "and the other objects (left of, behind, touching, about as wide as the open gripper). Give no "
    "pixel coordinates, distances, angles or sizes: the agent measures those itself. Where labels "
    "are drawn on an image (such as obj3), name the labelled objects by those labels.")
VISION_SYSTEM = ("You are a helpful assistant that describes what the robot's cameras show, with "
                 "the goal of the task in mind. Do *NOT* write any code. " + QUALITATIVE_VDM)

# vLLM's 400 for a prompt over the context (vllm/renderers/params.py, _token_len_check), as
# patches/0007 matches it in agents/llm/openai_chat.py.
VLLM_OVERFLOW_RE = re.compile(r"maximum context length is (\d+) tokens\. However, your prompt "
                              r"contains (?:at least )?(\d+) input tokens", re.DOTALL)


def png(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    row = b"\x00" + bytes(rgb) * width
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(row * height, 6)) + chunk(b"IEND", b""))


def image_part(data: bytes) -> dict:
    return {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(data).decode()}}


def annotated_view() -> bytes:
    """A table-top view with two boxes and their ids drawn beside them, as ep.annotate draws them."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (1280, 720), (150, 130, 110))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default(size=48)
    except TypeError:          # Pillow < 10.1
        font = ImageFont.load_default()
    d.rectangle((220, 300, 420, 470), fill=COLOURS["red"], outline=(255, 255, 255), width=4)
    d.text((240, 230), "obj3", fill=(255, 255, 255), font=font)
    d.rectangle((820, 320, 1000, 480), fill=COLOURS["blue"], outline=(255, 255, 255), width=4)
    d.text((840, 250), "obj5", fill=(255, 255, 255), font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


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

    def text(self) -> str:
        return "".join(self.content)

    def calls(self) -> list[dict]:
        return [self.tool_calls[i] for i in sorted(self.tool_calls)]

    def assistant_message(self) -> dict:
        msg: dict = {"role": "assistant", "content": self.text()}
        if self.reasoning:
            msg["reasoning_content"] = "".join(self.reasoning)
        if self.tool_calls:
            msg["tool_calls"] = [{"id": c["id"], "type": "function",
                                  "function": {"name": c["name"], "arguments": c["arguments"]}}
                                 for c in self.calls()]
        return msg


class HTTPFail(RuntimeError):
    def __init__(self, code: int, text: str) -> None:
        super().__init__(f"HTTP {code}: {text[:2000]}")
        self.code, self.text = code, text


def post(url: str, body: dict, timeout: float) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        raise HTTPFail(e.code, e.read().decode("utf-8", "replace")) from e


def chat(base_url: str, body: dict, timeout: float) -> Stream:
    body = {**body, "stream": True, "stream_options": {"include_usage": True}}
    req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "accept": "text/event-stream"})
    out = Stream()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            for raw in resp:
                out.feed(raw.decode("utf-8", "replace").rstrip("\r\n"))
    except urllib.error.HTTPError as e:
        raise HTTPFail(e.code, e.read().decode("utf-8", "replace")) from e
    return out


def arguments(call: dict) -> dict:
    try:
        parsed = json.loads(call["arguments"]) if call["arguments"].strip() else {}
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def colours_in(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", text.lower()) if w in COLOURS]


class Checks:
    def __init__(self) -> None:
        self.failed: list[str] = []

    def __call__(self, name: str, ok: bool, detail: str = "") -> bool:
        print(f"{'PASS' if ok else 'FAIL'}  {name}{': ' + detail if detail else ''}", flush=True)
        if not ok:
            self.failed.append(name)
        return ok

    @staticmethod
    def info(text: str) -> None:
        print(f"INFO  {text}", flush=True)


def served(base_url: str) -> dict:
    with urllib.request.urlopen(base_url.rstrip("/") + "/models", timeout=30) as resp:
        return {m.get("id"): m for m in json.load(resp).get("data", [])}


def coder(a, check: Checks) -> None:
    models = served(a.base_url)
    check("model is listed", a.model in models, f"served: {list(models)}")
    max_len = (models.get(a.model) or {}).get("max_model_len")
    check.info(f"max_model_len {max_len}")

    def body(messages, max_tokens=a.max_tokens, tools=True):
        b = {"model": a.model, "messages": messages, "max_tokens": max_tokens}
        if tools:
            b["tools"] = TOOLS
        return b       # no chat_template_kwargs: Ripple's template has no thinking switch

    messages = [{"role": "system", "content": CODER_SYSTEM}, {"role": "user", "content": CODER_USER}]
    t0 = time.time()
    try:
        first = chat(a.base_url, body(messages), a.timeout)
    except HTTPFail as e:
        check("turn 1 request accepted", False, str(e))
        return
    calls = first.calls()
    code = arguments(calls[0]).get("code", "") if calls else ""
    check("turn 1 stream closed with [DONE]", first.done)
    check("turn 1 reports usage", bool(first.usage), json.dumps(first.usage))
    check("turn 1 native tool call to python", bool(calls) and calls[0]["name"] == "python" and "6" in code,
          f"{[(c['name'], c['arguments'][:160]) for c in calls]} in {time.time() - t0:.1f} s, "
          f"finish_reason {first.finish_reason}")
    check("turn 1 no tool call left in the text", "<tool_call>" not in first.text(), first.text()[:300])
    check.info(f"turn 1 reasoning: {sum(map(len, first.reasoning))} characters; content: {first.text()[:200]!r}")
    if not calls:
        return

    messages += [first.assistant_message(), {"role": "tool", "tool_call_id": calls[0]["id"], "content": "42\n"}]
    t0 = time.time()
    try:
        second = chat(a.base_url, body(messages), a.timeout)
    except HTTPFail as e:
        check("turn 2 request accepted (turn 1 replayed, text tool result)", False, str(e))
        return
    check("turn 2 request accepted (turn 1 replayed, text tool result)", True)
    check("turn 2 stream closed with [DONE]", second.done)
    calls2 = second.calls()
    reason = arguments(calls2[0]).get("reason", "") if calls2 else ""
    check("turn 2 native tool call to finish_episode with the printed number",
          bool(calls2) and calls2[0]["name"] == "finish_episode" and "42" in str(reason),
          f"{[(c['name'], c['arguments'][:160]) for c in calls2]} in {time.time() - t0:.1f} s")
    check("turn 2 no tool call left in the text", "<tool_call>" not in second.text(), second.text()[:300])

    # Does the template render the replayed reasoning? Compare the tokenized history with and
    # without it. Information only: the harness replays it either way.
    root = a.base_url.rstrip("/").removesuffix("/v1")
    try:
        bare = [dict(m) for m in messages]
        bare[2].pop("reasoning_content", None)
        n_with = post(root + "/tokenize", {"model": a.model, "messages": messages, "tools": TOOLS}, 60)["count"]
        n_bare = post(root + "/tokenize", {"model": a.model, "messages": bare, "tools": TOOLS}, 60)["count"]
        check.info(f"replayed reasoning adds {n_with - n_bare} tokens to the rendered history "
                   f"({n_with} with, {n_bare} without)")
    except Exception as e:      # noqa: BLE001 - information only
        check.info(f"/tokenize unavailable: {e}")

    # A prompt over the context: the 400 the patched harness must read as an overflow.
    if max_len:
        filler = "word " * (int(max_len) + 2048)
        try:
            chat(a.base_url, body([{"role": "user", "content": filler}], max_tokens=16, tools=False), a.timeout)
            check("an over-long prompt is refused with a 400", False, "it was accepted")
        except HTTPFail as e:
            m = VLLM_OVERFLOW_RE.search(e.text)
            check("an over-long prompt is refused with a 400 the harness reads as an overflow",
                  e.code == 400 and bool(m), e.text[:400])

    # Decode speed, one stream, no tools.
    t0 = time.time()
    try:
        s = chat(a.base_url, body([{"role": "user", "content": "Count from 1 to 300, one number per line."}],
                                  max_tokens=1200, tools=False), a.timeout)
        dt = time.time() - t0
        n = (s.usage or {}).get("completion_tokens", 0)
        check.info(f"decode: {n} tokens in {dt:.1f} s, {n / dt:.1f} tokens/s (prefill included)")
    except HTTPFail as e:
        check.info(f"decode test failed: {e}")

    # A long tool call, streamed (as the harness sends it) and not: the ripple tool parser is
    # reported to re-parse the whole call on every streamed token (vLLM PR #67146, open), so a
    # long code cell would cost server time quadratic in its length. Information only.
    if a.long_call:
        long_user = ("Call the python tool once, with code that assigns a list named rows holding 250 "
                     "dictionaries written out literally, one per line, as {\"i\": k, \"sq\": k*k, "
                     "\"name\": \"item_k\"} for k from 1 to 250 with the values computed by you, then "
                     "print(len(rows)). Write every line out; no loops or comprehensions.")
        msgs = [{"role": "system", "content": CODER_SYSTEM}, {"role": "user", "content": long_user}]
        timed = {}
        for mode in ("stream", "plain"):
            b = {**body(msgs, max_tokens=12000), "temperature": 0}
            t0 = time.time()
            try:
                if mode == "stream":
                    s = chat(a.base_url, b, a.timeout)
                    n = (s.usage or {}).get("completion_tokens", 0)
                    args_len = sum(len(c["arguments"]) for c in s.calls())
                else:
                    r = post(a.base_url.rstrip("/") + "/chat/completions", b, a.timeout)
                    n = (r.get("usage") or {}).get("completion_tokens", 0)
                    args_len = sum(len((c.get("function") or {}).get("arguments") or "")
                                   for c in (r["choices"][0]["message"].get("tool_calls") or []))
                timed[mode] = (time.time() - t0, n)
                check.info(f"long tool call, {mode}: {n} tokens in {timed[mode][0]:.1f} s "
                           f"({n / max(timed[mode][0], 1e-9):.1f} tokens/s), {args_len} characters of arguments")
            except (HTTPFail, KeyError, IndexError) as e:
                check.info(f"long tool call, {mode}: failed: {e}")
        if len(timed) == 2 and all(v[1] for v in timed.values()):
            per = {k: v[0] / v[1] for k, v in timed.items()}
            check.info(f"long tool call: streaming costs {per['stream'] / per['plain']:.2f}x the time per token "
                       f"of a non-streamed call (1.0 = no parser overhead)")


def vision(a, check: Checks) -> None:
    models = served(a.base_url)
    check("model is listed", a.model in models, f"served: {list(models)}")
    max_len = (models.get(a.model) or {}).get("max_model_len")
    check.info(f"max_model_len {max_len}")

    def body(content, max_tokens=a.max_tokens):
        return {"model": a.model, "max_tokens": max_tokens,
                "chat_template_kwargs": {"enable_thinking": False},
                "messages": [{"role": "system", "content": VISION_SYSTEM},
                             {"role": "user", "content": content}]}

    content = [{"type": "text", "text": "Six camera views follow, each one solid colour."}]
    for i, name in enumerate(ORDER):
        content += [{"type": "text", "text": f"View {i + 1}:"}, image_part(png(1280, 720, COLOURS[name]))]
    content.append({"type": "text", "text": "Name the colour of each view, in order, lower case, separated by "
                                            "commas, and nothing else."})
    t0 = time.time()
    try:
        s = chat(a.base_url, body(content), a.timeout)
    except HTTPFail as e:
        check("six-image request accepted", False, str(e))
        return
    check("six-image request accepted", True, f"{time.time() - t0:.1f} s, usage {json.dumps(s.usage)}")
    check("content is not empty (thinking off)", bool(s.text().strip()),
          f"content {s.text()[:200]!r}, reasoning {sum(map(len, s.reasoning))} characters")
    check("the six views are named in order", tuple(colours_in(s.text())) == ORDER,
          f"answered {colours_in(s.text())}, shown {list(ORDER)}")

    try:
        view = annotated_view()
    except ImportError as e:
        check("annotated view drawn (needs Pillow)", False, str(e))
        return
    content = [{"type": "text", "text": "The robot's task: put the red box on the blue box."},
               {"type": "text", "text": "The agent controlling the robot looked at the current state through "
                                        "this view (images/0001_ids.png), captioned \"which id is the red box, "
                                        "which the blue box?\":"},
               image_part(view),
               {"type": "text", "text": 'The agent controlling the robot asks: "which id is the red box, which '
                                        'the blue box?". Pay particular attention to this in your description.'},
               {"type": "text", "text": QUALITATIVE_VDM}]
    t0 = time.time()
    try:
        s = chat(a.base_url, body(content), a.timeout)
    except HTTPFail as e:
        check("annotated-view request accepted", False, str(e))
        return
    text = s.text()
    red = re.search(r"red[^.;]*?obj\s*3|obj\s*3[^.;]*?red", text, re.IGNORECASE | re.DOTALL)
    check("the labelled ids are named (obj3 is the red box)", bool(red) and "obj5" in text.replace(" ", "").lower(),
          f"{time.time() - t0:.1f} s: {text[:400]!r}")

    if max_len:
        try:
            chat(a.base_url, body([{"type": "text", "text": "Say ok."}], max_tokens=int(max_len) + 1), a.timeout)
            check.info("max_tokens above the context was accepted")
        except HTTPFail as e:
            check.info(f"max_tokens above the context is refused ({e.code}): {e.text[:200]}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--role", choices=("coder", "vision"), required=True)
    ap.add_argument("--base-url", required=True, help="http://<host>:<port>/v1")
    ap.add_argument("--model", required=True, help="the served model name")
    ap.add_argument("--max-tokens", type=int, default=None,
                    help="completion cap (default: 16384 coder, 4096 vision, as the registry sets them)")
    ap.add_argument("--timeout", type=float, default=900.0)
    ap.add_argument("--no-long-call", dest="long_call", action="store_false",
                    help="coder: skip timing a long tool call streamed and not (a few minutes)")
    a = ap.parse_args(argv)
    if a.max_tokens is None:
        a.max_tokens = 16384 if a.role == "coder" else 4096
    check = Checks()
    (coder if a.role == "coder" else vision)(a, check)
    print(f"{'FAILED: ' + ', '.join(check.failed) if check.failed else 'all checks passed'}", flush=True)
    return 1 if check.failed else 0


if __name__ == "__main__":
    sys.exit(main())
