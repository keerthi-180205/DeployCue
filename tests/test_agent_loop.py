from types import SimpleNamespace

from pydantic import BaseModel

from deploycue.agent import MaxTierPolicy, ModelResponse, run_agent
from deploycue.agent.anthropic_client import AnthropicModelClient
from deploycue.agent.types import TextBlock, ToolUseBlock
from deploycue.tools import Tier, Tool, ToolRegistry, ToolResult


class FakeClient:
    """A scripted model: returns the prepared responses one by one and records what it saw."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    def create(self, *, system, messages, tools):
        self.calls.append({"messages": [dict(m) for m in messages], "tools": tools})
        return self._responses.pop(0)


class NoInput(BaseModel):
    pass


class Ping(Tool):
    name = "ping"
    description = "Harmless read-only tool."
    tier = Tier.READ_ONLY
    input_model = NoInput

    def run(self, params):
        return ToolResult(ok=True, data={"pong": True})


class DangerousDelete(Tool):
    name = "delete_everything"
    description = "Pretend destructive tool."
    tier = Tier.DESTRUCTIVE
    input_model = NoInput

    def __init__(self):
        self.was_run = False

    def run(self, params):
        self.was_run = True
        return ToolResult(ok=True)


def use(name, id="t1", **input):
    return ModelResponse([ToolUseBlock(id, name, input)], "tool_use")


def say(text):
    return ModelResponse([TextBlock(text)], "end_turn")


def run(client, tools, **kwargs):
    return run_agent(
        client=client,
        registry=ToolRegistry(tools),
        policy=MaxTierPolicy(Tier.READ_ONLY),
        goal="check things",
        **kwargs,
    )


def test_model_calls_a_tool_then_finishes():
    client = FakeClient([use("ping"), say("All good.")])
    result = run(client, [Ping()])

    assert result.stop_reason == "completed"
    assert result.final_text == "All good."
    assert result.steps == 2
    # the tool result was sent back to the model
    last_user = client.calls[1]["messages"][-1]
    assert last_user["role"] == "user"
    assert last_user["content"][0]["type"] == "tool_result"
    assert last_user["content"][0]["tool_use_id"] == "t1"
    assert '"pong": true' in last_user["content"][0]["content"]


def test_denied_tool_is_never_executed():
    dangerous = DangerousDelete()
    client = FakeClient([use("delete_everything"), say("I could not do that.")])
    result = run(client, [dangerous])

    assert dangerous.was_run is False  # the core principle: the model proposed, code refused
    assert result.events[0]["decision"] == "denied"
    tool_result = client.calls[1]["messages"][-1]["content"][0]
    assert tool_result["is_error"] is True
    assert "denied by policy" in tool_result["content"]


def test_unknown_tool_is_reported_to_the_model():
    client = FakeClient([use("made_up_tool"), say("ok")])
    result = run(client, [Ping()])

    assert result.events[0]["decision"] == "unknown_tool"
    assert client.calls[1]["messages"][-1]["content"][0]["is_error"] is True


def test_step_limit_stops_a_runaway_loop():
    client = FakeClient([use("ping", id=f"t{i}") for i in range(10)])
    result = run(client, [Ping()], max_steps=3)

    assert result.stop_reason == "max_steps"
    assert result.steps == 3
    assert len(client.calls) == 3


def test_every_decision_is_recorded_in_the_audit_events():
    client = FakeClient([use("ping"), use("delete_everything", id="t2"), say("done")])
    result = run(client, [Ping(), DangerousDelete()])

    assert [(e["tool"], e["decision"]) for e in result.events] == [
        ("ping", "allowed"),
        ("delete_everything", "denied"),
    ]


def test_tools_are_described_to_the_model_every_turn():
    client = FakeClient([say("nothing to do")])
    run(client, [Ping()])
    assert [t["name"] for t in client.calls[0]["tools"]] == ["ping"]


# ------------------------------------------------------------------ anthropic adapter


def test_anthropic_adapter_converts_sdk_blocks_to_our_types():
    sdk_response = SimpleNamespace(
        stop_reason="tool_use",
        content=[
            SimpleNamespace(type="text", text="Checking."),
            SimpleNamespace(type="tool_use", id="abc", name="ping", input={"x": 1}),
        ],
    )
    created = {}

    class FakeSdk:
        class messages:  # noqa: N801
            @staticmethod
            def create(**kwargs):
                created.update(kwargs)
                return sdk_response

    client = AnthropicModelClient(client=FakeSdk())
    response = client.create(system="sys", messages=[], tools=[])

    assert response.stop_reason == "tool_use"
    assert response.content[0] == TextBlock("Checking.")
    assert response.content[1] == ToolUseBlock("abc", "ping", {"x": 1})
    assert created["system"] == "sys"
