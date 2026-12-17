"""Stage 4: LangGraph multi-agent review graph.

Topology
--------
                ┌─────────┐
                │  START  │
                └────┬────┘
       ┌─────────────┼─────────────┐─────────────┐
       ▼             ▼             ▼              ▼
   bug_agent  security_agent  maint_agent  test_gap_agent
       └─────────────┼─────────────┘─────────────┘
                     ▼
                 critic_node
                     ▼
                   END
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from langchain_core.runnables import RunnableConfig
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from codesentinel.agents.models import Finding, ReviewState
from codesentinel.agents import prompts
from codesentinel.config import Settings

log = logging.getLogger(__name__)

_JSON_RE = re.compile(r"\[.*?\]|\[.*\]", re.DOTALL)


def _parse(raw: str, file_path: str, category: str) -> list[dict[str, Any]]:
    m = _JSON_RE.search(raw)
    if not m:
        return []
    try:
        items = json.loads(m.group())
    except json.JSONDecodeError:
        return []
    results = []
    for item in items:
        item.setdefault("file", file_path)
        item.setdefault("category", category)
        try:
            results.append(Finding(**item).to_dict())
        except Exception:  # noqa: BLE001
            pass
    return results


def _make_llm(settings: Settings) -> ChatOllama:
    return ChatOllama(
        model=settings.llm_model,
        base_url=settings.ollama_base_url,
        temperature=0,
        format="",
    )


def _agent_node(system_prompt: str, category: str, output_key: str):
    """Factory: returns a LangGraph node function for one specialist."""

    def node(state: ReviewState, config: RunnableConfig) -> dict:
        settings: Settings = config["configurable"]["settings"]
        llm = _make_llm(settings)
        user_content = f"## Patch\n```\n{state['patch']}\n```"
        if state.get("context"):
            user_content += f"\n\n## Repository context\n{state['context']}"
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_content),
        ]
        try:
            resp = llm.invoke(messages)
            findings = _parse(resp.content, state["file_path"], category)
        except Exception as exc:  # noqa: BLE001
            log.warning("%s agent failed: %s", category, exc)
            findings = []
        log.info("%s: %d finding(s)", category, len(findings))
        return {output_key: findings}

    node.__name__ = f"{category}_agent"
    return node


def _critic_node(state: ReviewState, config: RunnableConfig) -> dict:
    settings: Settings = config["configurable"]["settings"]
    llm = _make_llm(settings)
    all_raw = (
        state.get("bug_findings", [])
        + state.get("security_findings", [])
        + state.get("maintainability_findings", [])
        + state.get("test_gap_findings", [])
    )
    if not all_raw:
        return {"final_findings": []}

    user_content = f"## All specialist findings\n```json\n{json.dumps(all_raw, indent=2)}\n```"
    messages = [
        SystemMessage(content=prompts.CRITIC),
        HumanMessage(content=user_content),
    ]
    try:
        resp = llm.invoke(messages)
        findings = _parse(resp.content, state["file_path"], "")
    except Exception as exc:  # noqa: BLE001
        log.warning("Critic failed: %s — returning raw findings", exc)
        findings = all_raw
    log.info("Critic: %d final finding(s)", len(findings))
    return {"final_findings": findings}


def build_graph() -> StateGraph:
    g = StateGraph(ReviewState)

    g.add_node("bug_agent",   _agent_node(prompts.BUG,             "bug",             "bug_findings"))
    g.add_node("sec_agent",   _agent_node(prompts.SECURITY,        "security",        "security_findings"))
    g.add_node("maint_agent", _agent_node(prompts.MAINTAINABILITY, "maintainability", "maintainability_findings"))
    g.add_node("test_agent",  _agent_node(prompts.TEST_GAP,        "test-gap",        "test_gap_findings"))
    g.add_node("critic",      _critic_node)

    # Fan-out: all four specialists run in parallel from START
    for node in ("bug_agent", "sec_agent", "maint_agent", "test_agent"):
        g.add_edge(START, node)
        g.add_edge(node, "critic")

    g.add_edge("critic", END)
    return g


# Module-level compiled graph (reused across calls)
_GRAPH = build_graph().compile()


def run_graph(
    patch: str,
    context: str,
    file_path: str,
    settings: Settings,
) -> list[dict[str, Any]]:
    """Run the full multi-agent graph for one file and return final findings."""
    initial: ReviewState = {
        "patch": patch,
        "context": context,
        "file_path": file_path,
        "bug_findings": [],
        "security_findings": [],
        "maintainability_findings": [],
        "test_gap_findings": [],
        "final_findings": [],
    }
    result = _GRAPH.invoke(initial, config={"configurable": {"settings": settings}})
    return result.get("final_findings", [])
