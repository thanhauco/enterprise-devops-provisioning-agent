# AI/ML and LLM governance starter controls

The generated repository contains templates for model cards, dataset lineage, and LLM evaluation/release records. Complete them for every model, fine-tune, embedding model, RAG index, and material prompt change.

Recommended release evidence:

- Dataset and model artifact immutable identifiers, licenses/consent, data classification, lineage, and retention.
- Training/inference code commit, dependency lock, container digest, MLflow run, and provenance attestation.
- Offline quality, safety, privacy, retrieval, groundedness, latency, and cost evaluations against versioned datasets.
- Prompt/system instruction versions and tool/MCP permission scopes for agentic systems.
- Human approval, known limitations, rollout criteria, monitoring thresholds, and rollback model/prompt version.

Do not put raw customer data, secrets, or private prompts into source control or evaluation reports. Store evaluation datasets in governed storage and keep only references, aggregate metrics, and approved redacted examples in Git.
