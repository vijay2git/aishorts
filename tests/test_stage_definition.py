import pytest
from backend.app.pipeline.stage_definition import StageDefinition


def test_stage_definition_fields():
    sd = StageDefinition(name="TestStage", version="1.0.0", consumes={"input"}, produces={"output"})
    assert sd.name == "TestStage"
    assert sd.version == "1.0.0"
    assert sd.consumes == {"input"}
    assert sd.produces == {"output"}

def test_stage_definition_immutable():
    sd = StageDefinition(name="Immutable", version="0.1", consumes=set(), produces=set())
    with pytest.raises(AttributeError):
        sd.name = "Changed"
