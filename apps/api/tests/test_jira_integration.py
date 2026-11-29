from app.integrations.jira.client import (
    JiraConfigurationError,
    JiraNotConfigured,
    normalized_jira_base_url,
)


def test_jira_base_url_requires_https(monkeypatch):
    from app.integrations.jira import client

    monkeypatch.setattr(client.settings, "jira_base_url", "http://example.atlassian.net")
    try:
        normalized_jira_base_url()
        assert False, "Expected unsafe URL to be rejected"
    except JiraConfigurationError:
        pass


def test_jira_base_url_rejects_embedded_credentials(monkeypatch):
    from app.integrations.jira import client

    monkeypatch.setattr(client.settings, "jira_base_url", "https://user:token@example.atlassian.net")
    try:
        normalized_jira_base_url()
        assert False, "Expected embedded credentials to be rejected"
    except JiraConfigurationError:
        pass


def test_jira_base_url_requires_configuration(monkeypatch):
    from app.integrations.jira import client

    monkeypatch.setattr(client.settings, "jira_base_url", "")
    try:
        normalized_jira_base_url()
        assert False, "Expected missing configuration to be rejected"
    except JiraNotConfigured:
        pass
