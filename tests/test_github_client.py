import httpx

from devops_agent.github_client import GitHubClient


def test_github_client_resolves_org_and_creates_repository_idempotently(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    calls = []
    def handler(request):
        calls.append((request.method, request.url.path))
        if request.url.path == "/users/example-org":
            return httpx.Response(200, json={"type": "Organization"})
        if request.url.path == "/repos/example-org/demo":
            return httpx.Response(404, json={"message": "Not Found"})
        if request.url.path == "/orgs/example-org/repos":
            return httpx.Response(201, json={"html_url": "https://github.com/example-org/demo"})
        return httpx.Response(200, json={})
    with GitHubClient(base_url="https://api.github.test", transport=httpx.MockTransport(handler)) as client:
        result = client.create_repository("example-org", "demo", "demo repo", "private")
    assert result["html_url"].endswith("/demo")
    assert ("POST", "/orgs/example-org/repos") in calls


def test_github_client_configures_environment_reviewers_and_branch_patterns(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    calls = []
    def handler(request):
        calls.append((request.method, request.url.path))
        if request.url.path == "/orgs/example-org/teams/release-approvers":
            return httpx.Response(200, json={"id": 1234})
        if request.url.path.endswith("deployment-branch-policies") and request.method == "GET":
            return httpx.Response(200, json={"branch_policies": []})
        return httpx.Response(200, json={})
    with GitHubClient(base_url="https://api.github.test", transport=httpx.MockTransport(handler)) as client:
        client.create_environment("example-org", "demo", "production", ["team:release-approvers"],
                                  ["main"], prevent_self_review=True)
    assert ("PUT", "/repos/example-org/demo/environments/production") in calls
    assert ("POST", "/repos/example-org/demo/environments/production/deployment-branch-policies") in calls


def test_scaffold_commit_preserves_executable_file_mode(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    tree_payloads = []
    def handler(request):
        path = request.url.path
        if path.endswith("/git/ref/heads/main"):
            return httpx.Response(200, json={"object": {"sha": "parent"}})
        if path.endswith("/git/commits/parent"):
            return httpx.Response(200, json={"tree": {"sha": "base-tree"}})
        if path.endswith("/git/trees/base-tree"):
            return httpx.Response(200, json={"tree": []})
        if path.endswith("/git/blobs"):
            return httpx.Response(201, json={"sha": "blob-sha"})
        if path.endswith("/git/trees") and request.method == "POST":
            import json
            tree_payloads.append(json.loads(request.content)["tree"])
            return httpx.Response(201, json={"sha": "new-tree"})
        if path.endswith("/git/commits"):
            return httpx.Response(201, json={"sha": "new-commit"})
        if path.endswith("/git/refs/heads/main"):
            return httpx.Response(200, json={"object": {"sha": "new-commit"}})
        return httpx.Response(200, json={})
    with GitHubClient(base_url="https://api.github.test", transport=httpx.MockTransport(handler)) as client:
        client.commit_scaffold("example-org", "demo", "main", {"infra/deploy.sh": "#!/bin/sh\n"},
                               executable_paths={"infra/deploy.sh"})
    assert tree_payloads[0][0]["mode"] == "100755"
