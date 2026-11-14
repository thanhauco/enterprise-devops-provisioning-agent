# AI Platform Service

Python 3.12 FastAPI service starter for AI/ML/LLM workloads.

## Local development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,ai]"
uvicorn app.main:app --reload
pytest --cov=app
```

The base container installs `requirements.txt` and `requirements-ai.txt`. Install `requirements-ml.txt` only in training/evaluation images that need NumPy, pandas, scikit-learn, and MLflow. Select CPU/GPU-specific PyTorch wheels separately for your execution target.

## Health endpoints

- `GET /health/live`
- `GET /health/ready`

Extend readiness checks to validate the dependencies required by this service (database, vector store, model endpoint, etc.). Do not report ready when a mandatory dependency is unavailable.

## Delivery

- `ci.yml`: lint, type checks, tests, secret scan, dependency audit.
- `codeql.yml`: scheduled and PR static analysis.
- `build-publish.yml`: Azure OIDC, ACR image build, Trivy scan, SBOM/provenance.
- `terraform.yml`: environment-specific saved-plan Terraform pipeline with a separate protected apply job.
- `deploy.yml`: sequential DEV -> QA -> STAGING -> PRODUCTION promotion of one immutable digest.
- `rollback.yml`: protected rollback to a previously approved digest.

Configure GitHub environment variables and reviewers before enabling cloud workflows. Commit `.terraform.lock.hcl`; never commit `.env`, `*.tfvars`, Terraform state, saved plans, model data, or secrets.

## AI/ML governance

Use `docs/MODEL_CARD_TEMPLATE.md`, `docs/LLM_EVALUATION_TEMPLATE.md`, and `docs/DATA_LINEAGE_TEMPLATE.md` for model, prompt, and dataset release evidence. Keep sensitive data in governed storage, not Git.
