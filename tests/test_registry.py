import pytest
from backend.app.pipeline.errors import DuplicateStageError
from backend.app.pipeline.registry import PipelineRegistry
from tests.fixtures.dummy_stages import DownloadStage, MetadataStage, TranscriptStage


def test_registry_register_and_get():
    registry = PipelineRegistry()
    registry.register_stage(DownloadStage)
    registry.register_stage(MetadataStage)
    registry.register_stage(TranscriptStage)
    assert registry.get_stage("Download") is DownloadStage
    assert registry.get_stage("Metadata") is MetadataStage
    assert registry.get_stage("Transcript") is TranscriptStage
    with pytest.raises(KeyError):
        registry.get_stage("NonExistent")


def test_registry_duplicate_registration():
    registry = PipelineRegistry()
    registry.register_stage(DownloadStage)
    with pytest.raises(DuplicateStageError):
        registry.register_stage(DownloadStage)  # duplicate name
