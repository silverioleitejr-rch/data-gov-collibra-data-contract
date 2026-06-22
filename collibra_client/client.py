"""
Thin client over the Collibra REST API (/rest/2.0).

Responsibilities:
- Authentication (Basic auth or bearer token).
- Listing assets (with paging and filters).
- Resolving asset types and relation types by name.
- Creating/updating assets, attributes, and relations.

The client is intentionally framework-agnostic: it takes plain config values so it
can be used from Django views, services, management commands, or tests.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from typing import Any
from urllib.parse import urljoin

import requests

from .exceptions import (
    CollibraAuthError,
    CollibraNotFoundError,
    CollibraRequestError,
)

logger = logging.getLogger(__name__)

_RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class CollibraClient:
    def __init__(
        self,
        base_url: str,
        username: str | None = None,
        password: str | None = None,
        token: str | None = None,
        timeout: int = 30,
        verify_ssl: bool = True,
        max_retries: int = 3,
        backoff_factor: float = 0.5,
    ):
        if not base_url:
            raise CollibraRequestError("COLLIBRA_BASE_URL is not configured.")

        self.base_url = base_url.rstrip("/")
        self.api_root = f"{self.base_url}/rest/2.0/"
        self.timeout = timeout
        self.verify_ssl = verify_ssl
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor

        self.session = requests.Session()
        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"
        elif username and password:
            self.session.auth = (username, password)
        else:
            raise CollibraAuthError(
                "Provide either COLLIBRA_TOKEN or COLLIBRA_USERNAME/COLLIBRA_PASSWORD."
            )
        self.session.headers.setdefault("Accept", "application/json")

    # ------------------------------------------------------------------ #
    # Low-level request handling
    # ------------------------------------------------------------------ #
    def _request(self, method: str, path: str, **kwargs) -> Any:
        url = urljoin(self.api_root, path.lstrip("/"))
        kwargs.setdefault("timeout", self.timeout)
        kwargs.setdefault("verify", self.verify_ssl)

        last_exc: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = self.session.request(method, url, **kwargs)
            except requests.RequestException as exc:
                last_exc = exc
                logger.warning("Collibra request error (attempt %s): %s", attempt, exc)
                self._sleep(attempt)
                continue

            if response.status_code in _RETRYABLE_STATUS and attempt < self.max_retries:
                logger.warning(
                    "Collibra %s %s -> %s, retrying (attempt %s)",
                    method,
                    url,
                    response.status_code,
                    attempt,
                )
                self._sleep(attempt)
                continue

            return self._handle_response(response, method, url)

        raise CollibraRequestError(f"Request failed after {self.max_retries} attempts: {last_exc}")

    def _sleep(self, attempt: int) -> None:
        time.sleep(self.backoff_factor * (2 ** (attempt - 1)))

    @staticmethod
    def _handle_response(response: requests.Response, method: str, url: str) -> Any:
        if response.status_code in (401, 403):
            raise CollibraAuthError(f"Authentication failed for {method} {url}.")
        if response.status_code == 404:
            raise CollibraNotFoundError(f"Resource not found: {method} {url}.")
        if not response.ok:
            payload = CollibraClient._safe_json(response)
            raise CollibraRequestError(
                f"{method} {url} failed with HTTP {response.status_code}.",
                status_code=response.status_code,
                payload=payload,
            )
        if not response.content:
            return None
        return CollibraClient._safe_json(response)

    @staticmethod
    def _safe_json(response: requests.Response) -> Any:
        try:
            return response.json()
        except ValueError:
            return {"raw": response.text}

    # ------------------------------------------------------------------ #
    # Health / connectivity
    # ------------------------------------------------------------------ #
    def ping(self) -> bool:
        """Validate connectivity by calling a lightweight endpoint."""
        self._request("GET", "application/info")
        return True

    # ------------------------------------------------------------------ #
    # Assets
    # ------------------------------------------------------------------ #
    def list_assets(
        self,
        type_name: str | None = None,
        type_id: str | None = None,
        name: str | None = None,
        domain_id: str | None = None,
        community_id: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> dict:
        """Return a single page of assets."""
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if type_id:
            params["typeIds"] = type_id
        elif type_name:
            resolved = self.get_asset_type_id(type_name)
            if resolved:
                params["typeIds"] = resolved
        if name:
            params["name"] = name
            params["nameMatchMode"] = "ANYWHERE"
        if domain_id:
            params["domainIds"] = domain_id
        if community_id:
            params["communityIds"] = community_id

        return self._request("GET", "assets", params=params) or {"results": [], "total": 0}

    def iter_assets(self, page_size: int = 100, **filters) -> Iterator[dict]:
        """Yield assets across all pages."""
        offset = 0
        while True:
            page = self.list_assets(limit=page_size, offset=offset, **filters)
            results = page.get("results", [])
            yield from results
            total = page.get("total", 0)
            offset += page_size
            if offset >= total or not results:
                break

    def get_asset(self, asset_id: str) -> dict:
        return self._request("GET", f"assets/{asset_id}")

    def find_asset_by_name(self, name: str, type_id: str | None = None) -> dict | None:
        """Return the first asset exactly matching name (and type, if given)."""
        params: dict[str, Any] = {"name": name, "nameMatchMode": "EXACT", "limit": 1}
        if type_id:
            params["typeIds"] = type_id
        page = self._request("GET", "assets", params=params) or {}
        results = page.get("results", [])
        return results[0] if results else None

    def create_asset(
        self,
        name: str,
        type_id: str,
        domain_id: str,
        status_id: str | None = None,
        display_name: str | None = None,
    ) -> dict:
        body: dict[str, Any] = {
            "name": name,
            "typeId": type_id,
            "domainId": domain_id,
        }
        if display_name:
            body["displayName"] = display_name
        if status_id:
            body["statusId"] = status_id
        return self._request("POST", "assets", json=body)

    def update_asset(self, asset_id: str, **fields) -> dict:
        return self._request("PATCH", f"assets/{asset_id}", json=fields)

    # ------------------------------------------------------------------ #
    # Attributes
    # ------------------------------------------------------------------ #
    def add_attribute(self, asset_id: str, type_id: str, value: Any) -> dict:
        body = {"assetId": asset_id, "typeId": type_id, "value": value}
        return self._request("POST", "attributes", json=body)

    # ------------------------------------------------------------------ #
    # Types
    # ------------------------------------------------------------------ #
    def get_asset_type_id(self, name: str) -> str | None:
        page = (
            self._request(
                "GET", "assetTypes", params={"name": name, "nameMatchMode": "EXACT", "limit": 1}
            )
            or {}
        )
        results = page.get("results", [])
        return results[0]["id"] if results else None

    def get_relation_type_id(
        self,
        role: str | None = None,
        source_type_id: str | None = None,
        target_type_id: str | None = None,
    ) -> str | None:
        params: dict[str, Any] = {"limit": 1}
        if role:
            params["role"] = role
        if source_type_id:
            params["sourceTypeId"] = source_type_id
        if target_type_id:
            params["targetTypeId"] = target_type_id
        page = self._request("GET", "relationTypes", params=params) or {}
        results = page.get("results", [])
        return results[0]["id"] if results else None

    # ------------------------------------------------------------------ #
    # Relations
    # ------------------------------------------------------------------ #
    def find_relation(self, source_id: str, target_id: str, relation_type_id: str) -> dict | None:
        params = {
            "sourceId": source_id,
            "targetId": target_id,
            "relationTypeId": relation_type_id,
            "limit": 1,
        }
        page = self._request("GET", "relations", params=params) or {}
        results = page.get("results", [])
        return results[0] if results else None

    def create_relation(self, source_id: str, target_id: str, relation_type_id: str) -> dict:
        body = {
            "sourceId": source_id,
            "targetId": target_id,
            "typeId": relation_type_id,
        }
        return self._request("POST", "relations", json=body)
