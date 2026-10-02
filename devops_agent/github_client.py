import os
import httpx


class GitHubClient:
    def __init__(self) -> None:
        token = os.getenv("GITHUB_TOKEN")
        if not token:
            raise RuntimeError("GITHUB_TOKEN is required for GitHub operations")
        self.base_url = os.getenv("GITHUB_API_URL", "https://api.github.com")
        self.client = httpx.Client(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            timeout=30.0,
        )

    def request(self, method: str, path: str, **kwargs):
        response = self.client.request(method, path, **kwargs)
        response.raise_for_status()
        return response.json() if response.content else {}

    def create_repository(self, owner: str, name: str, description: str, visibility: str):
        # Organization endpoint. Use /user/repos for personal accounts.
        return self.request(
            "POST", f"/orgs/{owner}/repos",
            json={
                "name": name,
                "description": description,
                "private": visibility != "public",
                "visibility": visibility,
                "auto_init": True,
                "delete_branch_on_merge": True,
                "has_issues": True,
                "has_projects": False,
                "has_wiki": False,
            },
        )

    def create_environment(self, owner: str, repo: str, name: str, reviewers: list[str]):
        # GitHub API reviewer IDs are numeric user/team IDs. Slugs must be resolved
        # separately; this starter deliberately refuses to guess IDs.
        if reviewers:
            raise NotImplementedError(
                f"Resolve reviewer slugs to GitHub numeric IDs before configuring {name}"
            )
        return self.request(
            "PUT", f"/repos/{owner}/{repo}/environments/{name}", json={}
        )

    def create_ruleset(self, owner: str, repo: str, ruleset: dict):
        return self.request("POST", f"/repos/{owner}/{repo}/rulesets", json=ruleset)
