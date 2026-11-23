"""Live check of the coder's reasoning budget (patch 0010) against a Ripple server.

    python check_budget.py --base-url http://<host>:<port>/v1 [--budget 64]

It drives the harness's own OpenAIChatClient (the amp package on sys.path: $SPLIT_ENV's, or a dev
clone's src first on PYTHONPATH), so it checks the code an episode runs, against the server's
real chat template, reasoning parser and tool parser:

1. A reply that thinks and then calls python is cut at the budget and resumed: one turn whose
   thinking ends with the wrap-up sentence, with a parsed python call and native["thinking_cut"].
   Ripple decides per reply whether to think; a reply without reasoning is retried (3 prompts).
2. The next turn, with the cut turn and a tool result in the history, gets a normal answer.

Exit 0 when both pass. Run by ops/serve_one.sbatch for a coder with AMP_SPLIT_THINK_BUDGET, or by
hand through ops/check_budget.sbatch.
"""
from __future__ import annotations

import argparse
import sys
import time

from amp.agents.llm import openai_chat as OC

SYSTEM = ("You control a robot arm through a python tool. The arm's tool frame starts at "
          "position (0.40, 0.00, 0.30) m.")
TASKS = [
    "Work out, step by step, the quaternion that turns the gripper 35 degrees about the x axis "
    "and the TCP position 2 cm above a point at (0.56, 0.41, 0.06) m along that tilted approach. "
    "Then call python once to print your result.",
    "Think carefully about the order of three moves (lift 5 cm, translate 10 cm in +y, descend "
    "4 cm) and the TCP position after each. Then call python once to print the three positions.",
    "Reason through which of two grasps is safer, one with the pads 1 cm below an object's "
    "centroid and one 1 cm above it, for lifting a 3 cm tall banana. Then call python to print "
    "your choice.",
]
TOOLS = [{"name": "python", "description": "Run python code; returns stdout.",
          "input_schema": {"type": "object", "properties": {"code": {"type": "string"}},
                           "required": ["code"]}}]


def say(ok: bool, what: str) -> bool:
    print(f"{'PASS' if ok else 'FAIL'}  {what}", flush=True)
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", default=OC.RIPPLE_65B)
    ap.add_argument("--budget", type=int, default=64)
    a = ap.parse_args()
    c = OC.OpenAIChatClient(a.model, base_url=a.base_url, thinking="on", family=OC.RIPPLE_65B,
                            context_tokens=65536, thinking_budget=a.budget)
    system = [{"type": "text", "text": SYSTEM}]
    turn = messages = None
    for i, task in enumerate(TASKS, 1):
        messages = [{"role": "user", "content": [{"type": "text", "text": task}]}]
        t0 = time.monotonic()
        turn = c.create(system=system, messages=messages, tools=TOOLS)
        cut = (turn.native or {}).get("thinking_cut")
        print(f"prompt {i}: {time.monotonic() - t0:.1f} s, stop {turn.stop_reason}, "
              f"usage out {turn.usage.get('output_tokens')}, cut {cut}", flush=True)
        if cut:
            break
    ok = say(bool(cut), f"a reply was cut at the budget ({a.budget} tokens) and resumed")
    if not cut:
        return 1
    thinking = "".join(b["thinking"] for b in turn.content if b["type"] == "thinking")
    calls = [b for b in turn.content if b["type"] == "tool_use"]
    ok &= say(thinking.endswith(OC.THINKING_WRAP_UP.strip()) or
              thinking.rstrip().endswith(OC.THINKING_WRAP_UP.strip()),
              f"its reasoning ends with the wrap-up ({len(thinking)} characters)")
    ok &= say(len(calls) >= 1 and calls[0]["name"] == "python" and "code" in calls[0]["input"],
              f"the resumed reply holds a parsed python call: {calls[0]['input'] if calls else None}")
    if calls:
        history = messages + [
            {"role": "assistant", "content": turn.content},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": calls[0]["id"],
                                          "content": "printed: done"}]}]
        t0 = time.monotonic()
        nxt = c.create(system=system, messages=history, tools=TOOLS)
        kinds = [b["type"] for b in nxt.content]
        ok &= say(bool(kinds), f"the next turn, with the cut turn in its history, answers: "
                               f"{kinds}, stop {nxt.stop_reason}, {time.monotonic() - t0:.1f} s, "
                               f"cut {(nxt.native or {}).get('thinking_cut')}")
    print("overall:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
