# Pipeline Dependency Graph

This document illustrates the dependency graph produced by the `PipelineGraph` component. The graph visualises stage dependencies and execution order.

```mermaid
flowchart TD
    A[Download]
    B[Metadata]
    C[Transcript]
    A --> B
    B --> C
```

The above example shows a linear pipeline where `Download` produces an artifact consumed by `Metadata`, which in turn produces input for `Transcript`. The `PipelineGraph` can export similar Mermaid diagrams for any registered pipeline, facilitating debugging and documentation.
