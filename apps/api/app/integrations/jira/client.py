from __future__ import annotations

from urllib.parse import urlparse

import httpx

from app.config import settings


class JiraNotConfigured(RuntimeError):
    """Raised when Jira credentials have not been configured."""


class JiraConfigurationError(RuntimeError):
    """Raised when the configured Jira URL is unsafe or invalid."""


class JiraAPIError(RuntimeError):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        super().__init__(message)


def jira_is_configured() -> bool:
    return bool(settings.jira_base_url and settings.jira_email and settings.jira_api_token)


def normalized_jira_base_url() -> str:
    raw = (settings.jira_base_url or "").strip().rstrip("/")
    if not raw:
        raise JiraNotConfigured("Jira connection is not configured.")
    parsed = urlparse(raw)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise JiraConfigurationError("JIRA_BASE_URL must be an HTTPS URL without embedded credentials.")
    if parsed.query or parsed.fragment:
        raise JiraConfigurationError("JIRA_BASE_URL must not contain a query string or fragment.")
    return raw


class JiraClient:
    """Small Jira Cloud REST v3 client; credentials are read only from server settings."""

    def __init__(self) -> None:
        if not jira_is_configured():
            raise JiraNotConfigured("Configure JIRA_BASE_URL, JIRA_EMAIL and JIRA_API_TOKEN.")
        self.base_url = normalized_jira_base_url()
        self.auth = httpx.BasicAuth(settings.jira_email, settings.jira_api_token)

    async def _get(self, path: str, params: dict | None = None):
        url = f"{self.base_url}/rest/api/3/{path.lstrip('/')}"
        timeout = httpx.Timeout(20.0, connect=8.0)
        async with httpx.AsyncClient(
            auth=self.auth,
            timeout=timeout,
            follow_redirects=False,
            headers={"Accept": "application/json"},
        ) as client:
            try:
                response = await client.get(url, params=params)
            except httpx.RequestError:
                raise JiraAPIError(503, "Could not reach Jira. Check the base URL and network access.") from None
        if response.status_code in (401, 403):
            raise JiraAPIError(response.status_code, "Jira rejected the credentials or the account lacks permission.")
        if response.status_code == 404:
            raise JiraAPIError(404, "The Jira resource was not found or is not accessible to this account.")
        if response.status_code == 429:
            raise JiraAPIError(429, "Jira rate limit reached. Retry after the provider's cooldown.")
        if response.is_error:
            raise JiraAPIError(response.status_code, f"Jira returned HTTP {response.status_code}.")
        try:
            return response.json()
        except ValueError:
            raise JiraAPIError(502, "Jira returned an unexpected non-JSON response.") from None

    async def current_user(self) -> dict:
        return await self._get("myself")

    async def projects(self, limit: int = 50) -> list[dict]:
        payload = await self._get("project/search", {"maxResults": min(max(limit, 1), 100), "startAt": 0})
        return [
            {"id": item.get("id"), "key": item.get("key"), "name": item.get("name"),
             "projectTypeKey": item.get("projectTypeKey")}
            for item in payload.get("values", [])
        ]

    async def project_metadata(self, project_key: str) -> dict:
        project = await self._get(f"project/{project_key}")
        issue_types = project.get("issueTypes", [])
        return {
            "id": project.get("id"),
            "key": project.get("key"),
            "name": project.get("name"),
            "project_type": project.get("projectTypeKey"),
            "simplified": project.get("simplified"),
            "issue_types": [
                {"id": item.get("id"), "name": item.get("name"),
                 "description": item.get("description"), "subtask": item.get("subtask")}
                for item in issue_types
            ],
            "bug_issue_type_available": any(
                str(item.get("name", "")).strip().lower() == "bug" for item in issue_types
            ),
        }
