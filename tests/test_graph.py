import pytest
from backend.app.pipeline.graph import PipelineGraph
from backend.app.pipeline.registry import PipelineRegistry
from backend.app.pipeline.base_stage import BaseStage
from backend.app.pipeline.stage_definition import StageDefinition

# Simple dummy stages for graph testing

def make_stage(name: str, consumes: set[str], produces: set[str]):
    class _Stage(BaseStage):
        definition = StageDefinition(name=name, version="0.1", consumes=consumes, produces=produces)
        async def execute(self, context):
            return None
    return _Stage

# Linear pipeline: A -> B -> C
class LinearA(make_stage("A", set(), {"a"})):
    pass

class LinearB(make_stage("B", {"a"}, {"b"})):
    pass

class LinearC(make_stage("C", {"b"}, set())):
    pass


def test_pipelinegraph_linear():
    registry = PipelineRegistry()
    registry.register_stage(LinearA)
    registry.register_stage(LinearB)
    registry.register_stage(LinearC)
    graph = PipelineGraph.build(registry)
    order = graph.topological_sort()
    assert order == ["A", "B", "C"]

# Branching: A -> B and A -> D (both consume a)
class BranchA(make_stage("BranchA", set(), {"a"})):
    pass

class BranchB(make_stage("BranchB", {"a"}, {"b"})):
    pass

class BranchD(make_stage("BranchD", {"a"}, {"d"})):
    pass

def test_pipelinegraph_branching():
    registry = PipelineRegistry()
    registry.register_stage(BranchA)
    registry.register_stage(BranchB)
    registry.register_stage(BranchD)
    graph = PipelineGraph.build(registry)
    order = graph.topological_sort()
    # A must come before B and D, but B and D order not fixed
    assert order[0] == "BranchA"
    assert set(order[1:]) == {"BranchB", "BranchD"}

# Diamond: A -> B, A -> C, B & C -> D
class DiamondA(make_stage("DiamondA", set(), {"a"})):
    pass

class DiamondB(make_stage("DiamondB", {"a"}, {"b"})):
    pass

class DiamondC(make_stage("DiamondC", {"a"}, {"c"})):
    pass

class DiamondD(make_stage("DiamondD", {"b", "c"}, set())):
    pass

def test_pipelinegraph_diamond():
    registry = PipelineRegistry()
    for stage in (DiamondA, DiamondB, DiamondC, DiamondD):
        registry.register_stage(stage)
    graph = PipelineGraph.build(registry)
    order = graph.topological_sort()
    # A first, D last, B and C in middle any order
    assert order[0] == "DiamondA"
    assert order[-1] == "DiamondD"
    middle = order[1:-1]
    assert set(middle) == {"DiamondB", "DiamondC"}

# Cycle detection
class CycleA(make_stage("CycleA", {"c"}, {"a"})):
    pass

class CycleB(make_stage("CycleB", {"a"}, {"b"})):
    pass

class CycleC(make_stage("CycleC", {"b"}, {"c"})):
    pass

def test_pipelinegraph_cycle_detection():
    registry = PipelineRegistry()
    for stage in (CycleA, CycleB, CycleC):
        registry.register_stage(stage)
    with pytest.raises(RuntimeError):
        PipelineGraph.build(registry)

# Missing dependency
class MissingDepStage(make_stage("MissingDepStage", {"unknown"}, set())):
    pass

def test_pipelinegraph_missing_dependency():
    registry = PipelineRegistry()
    registry.register_stage(MissingDepStage)
    with pytest.raises(RuntimeError):
        PipelineGraph.build(registry)
