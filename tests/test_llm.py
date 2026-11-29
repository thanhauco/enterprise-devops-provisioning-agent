import httpx

from devops_agent.llm import AzureOpenAIPlanner


def test_azure_openai_interpreter_returns_structured_json(monkeypatch):
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://example.openai.azure.com")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("AZURE_OPENAI_DEPLOYMENT", "planner")
    def fake_post(url, **kwargs):
        assert "/deployments/planner/" in url
        return httpx.Response(200, request=httpx.Request("POST", url),
                              json={"choices": [{"message": {"content":
                                  '{"summary":"FastAPI service","risks":[],"questions":[]}'}}]})
    monkeypatch.setattr("devops_agent.llm.httpx.post", fake_post)
    result = AzureOpenAIPlanner().interpret("Create a FastAPI service")
    assert result["summary"] == "FastAPI service"
