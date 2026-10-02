from typing import Literal
from pydantic import BaseModel, Field, field_validator

EnvironmentName = Literal["dev", "qa", "staging", "production"]


class Project(BaseModel):
    name: str
    description: str
    visibility: Literal["private", "internal", "public"] = "private"
    python_version: str = "3.12"
    package_manager: Literal["pip", "poetry", "uv"] = "pip"
    cost_center: str
    data_classification: str = "internal"


class Ruleset(BaseModel):
    required_approvals: int = Field(default=1, ge=1, le=6)
    require_code_owner_review: bool = True
    require_conversation_resolution: bool = True
    block_force_pushes: bool = True
    block_deletions: bool = True
    required_checks: list[str] = ["ci / quality"]


class GitHubEnvironment(BaseModel):
    name: EnvironmentName
    required_reviewers: list[str] = []
    deployment_branches: list[str] = ["main"]


class GitHubConfig(BaseModel):
    owner: str
    repository: str
    default_branch: str = "main"
    create_initial_files: bool = True
    ruleset: Ruleset = Ruleset()
    environments: list[GitHubEnvironment]

    @field_validator("repository")
    @classmethod
    def valid_repository_name(cls, value: str) -> str:
        import re
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", value):
            raise ValueError("Repository name contains unsupported characters")
        return value


class AzureEnvironment(BaseModel):
    resource_group: str
    azure_client_id: str


class AzureConfig(BaseModel):
    tenant_id: str
    subscription_id: str
    location: str
    resource_prefix: str
    environments: dict[EnvironmentName, AzureEnvironment]


class DeploymentConfig(BaseModel):
    target: Literal["container-apps", "aks", "app-service", "azure-ml", "manual"] = "manual"
    container_registry: str
    image_name: str
    promote_same_digest: bool = True


class ApprovalConfig(BaseModel):
    production_required: bool = True
    destructive_changes_required: bool = True


class ProvisioningConfig(BaseModel):
    project: Project
    github: GitHubConfig
    azure: AzureConfig
    deployment: DeploymentConfig
    approvals: ApprovalConfig
