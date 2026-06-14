"""
graph.py – LangGraph multi-agent medical workflow graph.
"""
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from app.state import MedicalState
from app.nodes.supervisor import supervisor_node
from app.nodes.diagnostic_agent import diagnostic_agent_node
from app.nodes.physician_review import physician_review_node
from app.nodes.report_agent import report_agent_node


def route_from_supervisor(state: MedicalState) -> str:
    """Conditional edge: routes based on supervisor's 'next' decision."""
    return state.get("next", "diagnostic_agent")


def build_graph(checkpointer=None) -> StateGraph:
    """
    Builds and compiles the medical multi-agent LangGraph workflow.

    Workflow:
        START
          └─► supervisor
                ├─► diagnostic_agent  (loop until 5 Q&A collected)
                ├─► physician_review  (Human-in-the-Loop interrupt)
                ├─► report_agent
                └─► END
    """
    builder = StateGraph(MedicalState)

    # ── Register nodes ─────────────────────────────────────────────────────
    builder.add_node("supervisor", supervisor_node)
    builder.add_node("diagnostic_agent", diagnostic_agent_node)
    builder.add_node("physician_review", physician_review_node)
    builder.add_node("report_agent", report_agent_node)

    # ── Entry point ────────────────────────────────────────────────────────
    builder.add_edge(START, "supervisor")

    # ── Conditional routing from supervisor ───────────────────────────────
    builder.add_conditional_edges(
        "supervisor",
        route_from_supervisor,
        {
            "diagnostic_agent": "diagnostic_agent",
            "physician_review": "physician_review",
            "report_agent": "report_agent",
            "FINISH": END,
        },
    )

    # ── All agents return to supervisor ───────────────────────────────────
    builder.add_edge("diagnostic_agent", "supervisor")
    builder.add_edge("physician_review", "supervisor")
    builder.add_edge("report_agent", "supervisor")

    # ── Compile with checkpointer for thread persistence ──────────────────
    cp = checkpointer or MemorySaver()
    graph = builder.compile(
        checkpointer=cp,
        interrupt_after=["diagnostic_agent"],   # pause after each question / synthesis
        interrupt_before=["physician_review"],  # pause before physician step
    )

    return graph


# Module-level compiled graph (used by FastAPI and LangGraph Studio)
memory_checkpointer = MemorySaver()
compiled_graph = build_graph(checkpointer=memory_checkpointer)
