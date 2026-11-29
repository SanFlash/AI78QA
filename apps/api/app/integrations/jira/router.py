from fastapi import APIRouter, HTTPException, Query
import re

from app.config import settings
from app.integrations.jira.client import (
    JiraAPIError,
    JiraClient,
    JiraConfigurationError,
    JiraNotConfigured,
    jira_is_configured,
    normalized_jira_base_url,
)

router = APIRouter(prefix="/api/v1/integrations/jira", tags=["integrations:jira"])


def _client_or_503() -> JiraClient:
    try:
        return JiraClient()
    except JiraNotConfigured as exc:
        raise HTTPException(503, str(exc)) from exc
    except JiraConfigurationError as exc:
        raise HTTPException(503, str(exc)) from exc


def _raise_jira_error(exc: JiraAPIError):
    raise HTTPException(exc.status_code, str(exc)) from exc


@router.get("/status")
async def jira_connection_status():
    configured = jira_is_configured()
    host = None
    if configured:
        try:
            host = normalized_jira_base_url()
        except JiraConfigurationError:
            raise HTTPException(503, "JIRA_BASE_URL must be a valid HTTPS URL.") from None
    if not configured:
        return {
            "provider": "jira-cloud",
            "configured": False,
            "connected": False,
            "required_environment": ["JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN"],
            "message": "Jira credentials have not been configured.",
        }
    try:
        user = await JiraClient().current_user()
        return {
            "provider": "jira-cloud",
            "configured": True,
            "connected": True,
            "base_url": host,
            "account": {"display_name": user.get("displayName"), "account_id": user.get("accountId")},
        }
    except JiraAPIError as exc:
        return {
            "provider": "jira-cloud",
            "configured": True,
            "connected": False,
            "base_url": host,
            "error": str(exc),
            "status_code": exc.status_code,
        }


@router.get("/projects")
async def list_jira_projects(limit: int = Query(default=50, ge=1, le=100)):
    client = _client_or_503()
    try:
        return {"items": await client.projects(limit), "count_limit": limit}
    except JiraAPIError as exc:
        _raise_jira_error(exc)


@router.get("/projects/{project_key}/metadata")
async def get_jira_project_metadata(project_key: str):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", project_key or ""):
        raise HTTPException(422, "Invalid Jira project key.")
    client = _client_or_503()
    try:
        return await client.project_metadata(project_key)
    except JiraAPIError as exc:
        _raise_jira_error(exc)


@router.get("/zephyr/detection")
async def detect_zephyr_configuration():
    """Report configured Zephyr mode; never guess an edition from an inconclusive probe."""
    configured = (settings.zephyr_product or "").strip().lower()
    supported = {"scale-cloud", "scale-dc", "squad"}
    if configured and configured not in supported:
        raise HTTPException(503, "ZEPHYR_PRODUCT must be scale-cloud, scale-dc or squad.")
    return {
        "provider": "zephyr",
        "configured": configured in supported,
        "product": configured or None,
        "supported_products": ["scale-cloud", "scale-dc", "squad"],
        "detection": "operator_configured",
        "message": (
            "Zephyr edition is configured. Validate its credentials and project access before enabling sync."
            if configured in supported else
            "Zephyr edition is not configured. Select the installed edition; automatic discovery is not yet authoritative."
        ),
    }
