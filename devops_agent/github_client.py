import os
import time
from typing import Any, Self, cast

import httpx


class GitHubClient:
    """Small synchronous GitHub REST client; caller owns its lifecycle."""

    def __init__(self, token: str | None = None, base_url: str | None = None,
                 transport: httpx.BaseTransport | None = None) -> None:
        token = token or self._installation_token_from_env() or os.getenv("GITHUB_TOKEN")
        if not token:
            raise RuntimeError("GITHUB_TOKEN is required for GitHub operations")
        self.base_url = (base_url or os.getenv("GITHUB_API_URL") or "https://api.github.com").rstrip("/")
        self.client = httpx.Client(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            timeout=httpx.Timeout(30.0, connect=10.0),
            transport=transport,
        )

    def close(self) -> None:
        self.client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    @staticmethod
    def _installation_token_from_env() -> str | None:
        app_id = os.getenv("GITHUB_APP_ID")
        installation_id = os.getenv("GITHUB_APP_INSTALLATION_ID")
        private_key = os.getenv("GITHUB_APP_PRIVATE_KEY")
        private_key_path = os.getenv("GITHUB_APP_PRIVATE_KEY_PATH")
        if not (app_id and installation_id and (private_key or private_key_path)):
            return None
        if private_key_path:
            from pathlib import Path
            private_key = Path(private_key_path).expanduser().read_text(encoding="utf-8")
        try:
            import jwt
        except ImportError as exc:
            raise RuntimeError("Install PyJWT[crypto] to use GitHub App authentication") from exc
        if private_key is None:
            raise RuntimeError("GitHub App private key could not be loaded")
        now = int(time.time())
        assertion = jwt.encode({"iat": now - 30, "exp": now + 540, "iss": app_id}, private_key, algorithm="RS256")
        base = (os.getenv("GITHUB_API_URL") or "https://api.github.com").rstrip("/")
        response = httpx.post(f"{base}/app/installations/{installation_id}/access_tokens",
                              headers={"Authorization": f"Bearer {assertion}",
                                       "Accept": "application/vnd.github+json",
                                       "X-GitHub-Api-Version": "2022-11-28"}, timeout=30)
        response.raise_for_status()
        return str(response.json()["token"])

    def request(self, method: str, path: str, **kwargs: Any) -> Any:
        response = self.client.request(method, path, **kwargs)
        response.raise_for_status()
        return response.json() if response.content else {}

    def create_repository(self, owner: str, name: str, description: str, visibility: str) -> dict[str, Any]:
        profile = self.request("GET", f"/users/{owner}")
        is_organization = profile.get("type") == "Organization"
        if visibility == "internal" and not is_organization:
            raise ValueError("GitHub internal visibility is supported only for organization repositories")
        path = f"/orgs/{owner}/repos" if is_organization else "/user/repos"
        existing = self.client.get(f"/repos/{owner}/{name}")
        if existing.status_code == 200:
            return cast(dict[str, Any], self.request(
                "PATCH", f"/repos/{owner}/{name}",
                json={"description": description, "private": visibility == "private",
                      "visibility": visibility, "delete_branch_on_merge": True,
                      "has_issues": True, "has_projects": False, "has_wiki": False},
            ))
        if existing.status_code != 404:
            existing.raise_for_status()
        return cast(dict[str, Any], self.request(
            "POST", path,
            json={"name": name, "description": description, "private": visibility == "private",
                  "visibility": visibility, "auto_init": True, "delete_branch_on_merge": True,
                  "has_issues": True, "has_projects": False, "has_wiki": False},
        ))

    def _resolve_reviewer(self, owner: str, reviewer: str) -> dict[str, Any]:
        kind, _, slug = reviewer.partition(":")
        if not slug:
            kind, slug = "user", reviewer
        if kind.lower() == "team":
            item = self.request("GET", f"/orgs/{owner}/teams/{slug}")
            return {"type": "Team", "id": item["id"]}
        item = self.request("GET", f"/users/{slug}")
        return {"type": "User", "id": item["id"]}

    def create_environment(self, owner: str, repo: str, name: str, reviewers: list[str],
                           deployment_branches: list[str] | None = None,
                           prevent_self_review: bool = False) -> dict[str, Any]:
        protection: dict[str, Any] = {}
        if reviewers:
            protection["reviewers"] = [self._resolve_reviewer(owner, item) for item in reviewers]
        protection["prevent_self_review"] = prevent_self_review
        if deployment_branches:
            protection["deployment_branch_policy"] = {
                "protected_branches": False, "custom_branch_policies": True}
        result = self.request("PUT", f"/repos/{owner}/{repo}/environments/{name}", json=protection)
        if deployment_branches:
            policies_path = f"/repos/{owner}/{repo}/environments/{name}/deployment-branch-policies"
            existing = self.request("GET", policies_path).get("branch_policies", [])
            existing_names = {item.get("name") for item in existing}
            for pattern in deployment_branches:
                if pattern not in existing_names:
                    self.request("POST", policies_path, json={"name": pattern, "type": "branch"})
        return cast(dict[str, Any], result)

    def set_default_branch(self, owner: str, repo: str, branch: str) -> dict[str, Any]:
        return cast(dict[str, Any], self.request("PATCH", f"/repos/{owner}/{repo}", json={"default_branch": branch}))

    def create_ruleset(self, owner: str, repo: str, ruleset: dict[str, Any]) -> dict[str, Any]:
        existing = self.request("GET", f"/repos/{owner}/{repo}/rulesets")
        match = next((item for item in existing if item.get("name") == ruleset.get("name")), None)
        if match:
            return cast(dict[str, Any], self.request("PUT", f"/repos/{owner}/{repo}/rulesets/{match['id']}", json=ruleset))
        return cast(dict[str, Any], self.request("POST", f"/repos/{owner}/{repo}/rulesets", json=ruleset))

    def commit_scaffold(self, owner: str, repo: str, branch: str, files: dict[str, str],
                        message: str = "chore: initialize enterprise repository scaffold",
                        executable_paths: set[str] | None = None) -> dict[str, Any]:
        """Commit changed scaffold files in one atomic Git tree/commit/ref update."""
        ref = self.request("GET", f"/repos/{owner}/{repo}/git/ref/heads/{branch}")
        parent_sha = ref["object"]["sha"]
        parent = self.request("GET", f"/repos/{owner}/{repo}/git/commits/{parent_sha}")
        current_tree = self.request("GET", f"/repos/{owner}/{repo}/git/trees/{parent['tree']['sha']}",
                                    params={"recursive": "1"})
        existing = {item["path"]: (item["sha"], item.get("mode", "100644"))
                    for item in current_tree.get("tree", []) if item.get("type") == "blob"}
        entries = []
        for path, content in sorted(files.items()):
            blob = self.request("POST", f"/repos/{owner}/{repo}/git/blobs",
                                json={"content": content, "encoding": "utf-8"})
            mode = "100755" if executable_paths and path in executable_paths else "100644"
            if existing.get(path) != (blob["sha"], mode):
                entries.append({"path": path, "mode": mode, "type": "blob", "sha": blob["sha"]})
        if not entries:
            return {"object": {"sha": parent_sha}, "unchanged": True}
        tree = self.request("POST", f"/repos/{owner}/{repo}/git/trees",
                            json={"base_tree": parent["tree"]["sha"], "tree": entries})
        commit = self.request("POST", f"/repos/{owner}/{repo}/git/commits",
                              json={"message": message, "tree": tree["sha"], "parents": [parent_sha]})
        return cast(dict[str, Any], self.request("PATCH", f"/repos/{owner}/{repo}/git/refs/heads/{branch}",
                                                 json={"sha": commit["sha"], "force": False}))
