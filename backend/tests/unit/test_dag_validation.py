import pytest

from app.core.exceptions import DomainConflictError, DomainValidationError
from app.modules.learners.repository import validate_acyclic_dag
from app.modules.learners.schemas import DAGEdgeDTO, DAGNodeDTO


def _node(key: str, remedial: bool = False) -> DAGNodeDTO:
    return DAGNodeDTO(
        node_key=key,
        title=f"Node {key}",
        description="Concept module",
        bloom_level="Understand",
        status="active" if key == "n1" else "locked",
        mastery_score=0.0,
        is_remedial=remedial,
        source_citation="Unit 1",
        order_index=0,
    )


def test_valid_acyclic_dag_passes() -> None:
    nodes = [_node("n1"), _node("n2"), _node("n3")]
    edges = [
        DAGEdgeDTO(source_node_key="n1", target_node_key="n2"),
        DAGEdgeDTO(source_node_key="n2", target_node_key="n3"),
    ]
    validate_acyclic_dag(nodes, edges)


def test_cyclic_dag_raises_conflict_error() -> None:
    nodes = [_node("n1"), _node("n2")]
    edges = [
        DAGEdgeDTO(source_node_key="n1", target_node_key="n2"),
        DAGEdgeDTO(source_node_key="n2", target_node_key="n1"),
    ]
    with pytest.raises(DomainConflictError) as exc_info:
        validate_acyclic_dag(nodes, edges)
    assert exc_info.value.code == "DAG_CYCLE_DETECTED"


def test_edge_referencing_unknown_node_raises_validation_error() -> None:
    nodes = [_node("n1")]
    edges = [DAGEdgeDTO(source_node_key="n1", target_node_key="missing")]
    with pytest.raises(DomainValidationError):
        validate_acyclic_dag(nodes, edges)
