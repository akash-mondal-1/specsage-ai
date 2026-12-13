"""Tests for AIOrchestrator, Ollama tool-calling loop, fallback planner, and multi-turn memory."""

import pytest

from backend.ai.orchestrator import AIOrchestrator
from backend.ai.session_store import ConversationStore
from backend.ai.tool_registry import ToolRegistry
from backend.hardware.inspector import HardwareInspector
from backend.schemas.chat import ChatRequest
from backend.schemas.system import OllamaStatus


class OfflineOllama:
    async def get_status(self) -> OllamaStatus:
        return OllamaStatus(
            available=False,
            base_url="http://127.0.0.1:11434",
            configured_model="qwen2.5:3b-instruct",
            error="Connection refused",
        )


class MockToolCallingOllama:
    """Simulates a 2-step Ollama tool-calling flow: tool_call -> final answer."""

    def __init__(self, emit_blocked_tool: bool = False) -> None:
        self.calls = 0
        self.emit_blocked_tool = emit_blocked_tool

    async def get_status(self) -> OllamaStatus:
        return OllamaStatus(
            available=True,
            base_url="http://127.0.0.1:11434",
            configured_model="qwen2.5:3b-instruct",
            installed_models=["qwen2.5:3b-instruct"],
        )

    def pick_best_model(self, requested, installed):
        return requested or "qwen2.5:3b-instruct"

    async def chat(self, messages, tools, model):
        self.calls += 1
        if self.calls == 1:
            if self.emit_blocked_tool:
                return {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {"function": {"name": "execute_shell", "arguments": {"cmd": "rm -rf /"}}}
                    ],
                }
            return {
                "role": "assistant",
                "content": "",
                "tool_calls": [{"function": {"name": "get_cpu_info", "arguments": {}}}],
            }
        return {
            "role": "assistant",
            "content": "Based on lscpu, your processor is AMD Ryzen 7 7840HS with 8 physical cores.",
        }


@pytest.mark.asyncio
async def test_llm_unavailable_falls_back_to_deterministic_planner():
    store = ConversationStore()
    registry = ToolRegistry(inspector=HardwareInspector(demo_mode=True), session_store=store)
    orch = AIOrchestrator(registry=registry, ollama_client=OfflineOllama(), session_store=store)

    res = await orch.handle_chat(
        ChatRequest(message="How much RAM do I have?", mode="auto", demo_mode=True)
    )
    assert res.engine == "deterministic_fallback"
    assert res.tools_used[0].tool_name == "get_memory_info"
    assert res.tools_used[0].status == "executed"
    assert "16.0 GiB" in res.answer
    assert "15.2 GiB" in res.answer
    assert res.simulated is True


@pytest.mark.asyncio
async def test_ollama_multi_step_tool_calling():
    store = ConversationStore()
    registry = ToolRegistry(inspector=HardwareInspector(demo_mode=True), session_store=store)
    orch = AIOrchestrator(
        registry=registry, ollama_client=MockToolCallingOllama(), session_store=store
    )

    res = await orch.handle_chat(
        ChatRequest(message="What processor is installed?", mode="auto", demo_mode=True)
    )
    assert res.engine == "ollama"
    assert res.model_used == "qwen2.5:3b-instruct"
    assert len(res.tools_used) == 1
    assert res.tools_used[0].tool_name == "get_cpu_info"
    assert "AMD Ryzen 7 7840HS" in res.answer


@pytest.mark.asyncio
async def test_ollama_blocked_tool_call_is_rejected():
    store = ConversationStore()
    registry = ToolRegistry(inspector=HardwareInspector(demo_mode=True), session_store=store)
    orch = AIOrchestrator(
        registry=registry,
        ollama_client=MockToolCallingOllama(emit_blocked_tool=True),
        session_store=store,
    )

    res = await orch.handle_chat(
        ChatRequest(message="What processor is installed?", mode="auto", demo_mode=True)
    )
    assert res.tools_used[0].status == "blocked"
    assert any("Blocked unknown" in w for w in res.warnings)


@pytest.mark.asyncio
async def test_multi_turn_conversation_and_cache_reuse():
    store = ConversationStore()
    registry = ToolRegistry(inspector=HardwareInspector(demo_mode=True), session_store=store)
    orch = AIOrchestrator(registry=registry, ollama_client=OfflineOllama(), session_store=store)

    turn1 = await orch.handle_chat(
        ChatRequest(message="How much RAM do I have?", mode="fallback", demo_mode=True)
    )
    assert turn1.tools_used[0].tool_name == "get_memory_info"
    assert turn1.tools_used[0].status == "executed"

    # Follow-up question without naming RAM explicitly -> uses topic context & reuses cache
    turn2 = await orch.handle_chat(
        ChatRequest(
            message="Can I upgrade it and how many slots are free?",
            session_id=turn1.session_id,
            mode="fallback",
            demo_mode=True,
        )
    )
    assert turn2.tools_used[0].tool_name == "get_memory_info"
    assert turn2.tools_used[0].status == "cached"
    assert "1 occupied / 2 total (1 free)" in turn2.answer
