"""Tests of the commander wire check's pure helpers (no server)."""
import importlib.util
import json
import struct
import zlib
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_commander_wire.py"
spec = importlib.util.spec_from_file_location("check_commander_wire", SCRIPT)
wire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wire)
stub_spec = importlib.util.spec_from_file_location("stub_commander", SCRIPT.with_name("stub_commander.py"))
stub = importlib.util.module_from_spec(stub_spec)
stub_spec.loader.exec_module(stub)


def sse(obj):
    return "data: " + json.dumps(obj)


def test_png_is_a_valid_solid_image():
    data = wire.png(8, 4, (1, 2, 3))
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height, depth, colour_type = struct.unpack(">IIBB", data[16:26])
    assert (width, height, depth, colour_type) == (8, 4, 8, 2)
    start = data.index(b"IDAT") + 4
    length = struct.unpack(">I", data[start - 8:start - 4])[0]
    raw = zlib.decompress(data[start:start + length])
    assert raw == (b"\x00" + bytes((1, 2, 3)) * 8) * 4


def test_stream_accumulates_reasoning_content_and_split_tool_calls():
    s = wire.Stream()
    s.feed(sse({"choices": [{"delta": {"reasoning_content": "think "}}]}))
    s.feed(sse({"choices": [{"delta": {"reasoning": "more"}}]}))
    s.feed(sse({"choices": [{"delta": {"tool_calls": [
        {"index": 0, "id": "c1", "function": {"name": "python", "arguments": '{"code": "pri'}}]}}]}))
    s.feed(sse({"choices": [{"delta": {"tool_calls": [
        {"index": 0, "function": {"arguments": 'nt(6 * 7)"}'}}]}, "finish_reason": "tool_calls"}]}))
    s.feed(sse({"choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 5}}))
    assert not s.done
    s.feed("data: [DONE]")
    assert s.done and s.finish_reason == "tool_calls" and s.usage["prompt_tokens"] == 10
    (call,) = s.calls()
    assert call["name"] == "python" and wire.arguments(call) == {"code": "print(6 * 7)"}
    msg = s.assistant_message()
    assert msg["reasoning_content"] == "think more"
    assert msg["tool_calls"][0]["function"]["arguments"] == '{"code": "print(6 * 7)"}'


def test_request_has_the_harness_shape():
    body = wire.request("m", [{"role": "user", "content": "x"}], "high", 100)
    assert body["stream"] is True and body["stream_options"] == {"include_usage": True}
    assert "tool_choice" not in body and "reasoning_effort" not in body
    assert body["chat_template_kwargs"] == {"reasoning_effort": "high"}
    assert [t["function"]["name"] for t in body["tools"]] == ["python", "view_image", "finish_episode", "submit_report"]


def test_colours_are_read_in_order():
    assert wire.colours_in("Blue, yellow,red , white\ngreen; black.") == list(wire.ORDER)
    assert wire.colours_in("the images are nice") == []
    assert wire.arguments({"arguments": "not json"}) == {}


def turn(messages, tools=wire.TOOLS):
    s = wire.Stream()
    for chunk in stub.chunks({"model": "m", "messages": messages, "tools": tools}):
        s.feed(sse(chunk))
    s.feed("data: [DONE]")
    return s


def test_stub_commander_follows_its_script_on_the_harness_wire():
    messages = [{"role": "user", "content": "task"}]
    names = []
    for _ in range(5):
        s = turn(messages)
        assert s.done and s.usage["prompt_tokens"] > 0
        calls = s.calls()
        names.append(calls[0]["name"] if calls else None)
        if calls:
            assert isinstance(wire.arguments(calls[0]), dict) and wire.arguments(calls[0])
            assert s.finish_reason == "tool_calls"
        messages.append(s.assistant_message())
    assert names == ["python", "python", "finish_episode", "submit_report", None]
    report = stub.REPORT
    assert set(report) == {"outcome_belief", "interpretation", "plan", "steps", "key_images", "diagnosis", "lessons"}


def test_stub_commander_answers_a_request_without_tools_in_text():
    s = turn([{"role": "user", "content": "Reply with the word ok."}], tools=[])
    assert "".join(s.content) == "ok" and not s.calls() and s.finish_reason == "stop"
