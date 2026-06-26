import pytest
from backend.app.pipeline.registry import PipelineRegistry

@pytest.fixture(autouse=True)
def reset_registry():
    PipelineRegistry.reset()
    yield
    PipelineRegistry.reset()
