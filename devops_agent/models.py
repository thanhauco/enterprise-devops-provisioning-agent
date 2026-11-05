from typing import Literal
import re
from pydantic import BaseModel, Field, field_validator, model_validator

EnvironmentName = Literal["dev", "qa", "staging", "production"]


class Project(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    description: str = Field(min_length=1, max_length=500)
    visibility: Literal["private", "internal", "public"] = "private"
    python_version: str = "3.12"
    package_manager: Literal["pip", "poetry", "uv"] = "pip"
    cost_center: str = Field(min_length=1, max_length=64)
    data_classification: str = "internal"


class Ruleset(BaseModel):
    required_approvals: int = Field(default=1, ge=1, le=6)
    require_code_owner_review: bool = True
    require_conversation_resolution: bool = True
    block_force_pushes: bool = True
    block_deletions: bool = True
    required_checks: list[str] = Field(default_factory=lambda: ["ci / quality"])


class GitHubEnvironment(BaseModel):
    name: EnvironmentName
    required_reviewers: list[str] = Field(default_factory=list)
    deployment_branches: list[str] = Field(default_factory=lambda: ["main"])


class GitHubConfig(BaseModel):
    owner: str
    repository: str
    default_branch: str = "main"
    create_initial_files: bool = True
    ruleset: Ruleset = Ruleset()
    environments: list[GitHubEnvironment]

    @field_validator("owner")
    @classmethod
    def valid_owner(cls, value: str) -> str:
        if not value.startswith("REPLACE_") and not re.fullmatch(r"[A-Za-z0-9-]{1,39}", value):
            raise ValueError("GitHub owner must be a valid user or organization login")
        return value

    @field_validator("repository")
    @classmethod
    def valid_repository_name(cls, value: str) -> str:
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
    resource_prefix: str = Field(min_length=3, max_length=15)
    environments: dict[EnvironmentName, AzureEnvironment]


class DeploymentConfig(BaseModel):
    target: Literal["container-apps", "aks", "app-service", "azure-ml", "manual"] = "manual"
    container_registry: str
    image_name: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{0,127}$")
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

