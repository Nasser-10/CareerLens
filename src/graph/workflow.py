from langgraph.graph import StateGraph, END
from src.graph.state import CareerState
from src.evaluation.scorer import evaluate_candidate


def evaluate_node(state: CareerState) -> CareerState:
    result = evaluate_candidate(
        state.get("parsed_cv", {}),
        state.get("target_position", "AI Engineer"),
    )
    return {"evaluation": result}


def build_workflow():
    graph = StateGraph(CareerState)
    graph.add_node("evaluate", evaluate_node)
    graph.set_entry_point("evaluate")
    graph.add_edge("evaluate", END)
    return graph.compile()
