import os
from typing import Any

import httpx


class GitHubClient:
    """Small synchronous GitHub REST client; caller owns its lifecycle."""

    def __init__(self, token: str | None = None, base_url: str | None = None) -> None:
        token = token or os.getenv("GITHUB_TOKEN")
        if not token:
            raise RuntimeError("GITHUB_TOKEN is required for GitHub operations")
        self.base_url = (base_url or os.getenv("GITHUB_API_URL", "https://api.github.com")).rstrip("/")
        self.client = httpx.Client(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            timeout=httpx.Timeout(30.0, connect=10.0),
        )

    def close(self) -> None:
        self.client.close()

    def __enter__(self) -> "GitHubClient":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def request(self, method: str, path: str, **kwargs: Any) -> Any:
        response = self.client.request(method, path, **kwargs)
        response.raise_for_status()
        return response.json() if response.content else {}

    def create_repository(self, owner: str, name: str, description: str, visibility: str) -> dict[str, Any]:
        return self.request(
            "POST", f"/orgs/{owner}/repos",
            json={"name": name, "description": description, "private": visibility == "private",
                  "visibility": visibility, "auto_init": True, "delete_branch_on_merge": True,
                  "has_issues": True, "has_projects": False, "has_wiki": False},
        )

    def create_environment(self, owner: str, repo: str, name: str, reviewers: list[str]) -> dict[str, Any]:
        if reviewers:
            raise NotImplementedError("Resolve reviewer slugs to numeric GitHub IDs before applying protection")
        return self.request("PUT", f"/repos/{owner}/{repo}/environments/{name}", json={})

    def create_ruleset(self, owner: str, repo: str, ruleset: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", f"/repos/{owner}/{repo}/rulesets", json=ruleset)
