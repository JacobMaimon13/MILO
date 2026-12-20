"""Read-only Google Drive adapter using the official Drive API."""

from __future__ import annotations

from typing import Any, Protocol

from agenthub.integrations.errors import IntegrationError

_EXPORTABLE = {
    "application/vnd.google-apps.document": "text/plain",
    "application/vnd.google-apps.spreadsheet": "text/csv",
}


class DriveClient(Protocol):
    """Minimal Drive API surface used by the adapter."""

    def list_files(self, query: str, limit: int) -> list[dict[str, Any]]:
        """Return files matching a Drive query."""

    def get_file(self, file_id: str) -> dict[str, Any]:
        """Return file metadata."""

    def export_text(self, file_id: str, mime_type: str) -> str:
        """Export a Google Workspace file as text."""

    def download_text(self, file_id: str) -> str:
        """Download a text-like file."""


class GoogleDriveClient:
    """Official Drive API client wrapper."""

    def __init__(self, service: Any) -> None:
        self._service = service

    def list_files(self, query: str, limit: int) -> list[dict[str, Any]]:
        response = (
            self._service.files()
            .list(
                q=query,
                pageSize=limit,
                spaces="drive",
                fields="files(id, name, mimeType, modifiedTime, webViewLink)",
            )
            .execute()
        )
        return list(response.get("files", []))

    def get_file(self, file_id: str) -> dict[str, Any]:
        return (
            self._service.files()
            .get(fileId=file_id, fields="id, name, mimeType, modifiedTime, webViewLink")
            .execute()
        )

    def export_text(self, file_id: str, mime_type: str) -> str:
        data = self._service.files().export(fileId=file_id, mimeType=mime_type).execute()
        return data.decode("utf-8", errors="replace") if isinstance(data, bytes) else str(data)

    def download_text(self, file_id: str) -> str:
        data = self._service.files().get_media(fileId=file_id).execute()
        return data.decode("utf-8", errors="replace") if isinstance(data, bytes) else str(data)


class DriveAdapter:
    """Search Drive files and return bounded metadata or text previews."""

    def __init__(self, client: DriveClient) -> None:
        self._client = client

    def search(self, query: str, *, limit: int = 5) -> list[dict[str, str]]:
        cleaned = query.strip()
        if not cleaned:
            raise ValueError("Drive query must not be empty.")
        if not 1 <= limit <= 10:
            raise ValueError("Limit must be between 1 and 10.")
        escaped = cleaned.replace("\\", "\\\\").replace("'", "\\'")
        drive_query = (
            f"(name contains '{escaped}' or fullText contains '{escaped}') "
            "and trashed = false"
        )
        try:
            files = self._client.list_files(drive_query, limit)
        except Exception as exc:
            raise IntegrationError("Drive search failed.") from exc
        return [_file_summary(item) for item in files]

    def read(self, file_id: str) -> dict[str, str]:
        cleaned = file_id.strip()
        if not cleaned:
            raise ValueError("File ID must not be empty.")
        try:
            metadata = self._client.get_file(cleaned)
            preview = self._preview(metadata)
        except Exception as exc:
            raise IntegrationError("Drive file could not be read.") from exc
        summary = _file_summary(metadata)
        summary["preview"] = preview[:2_000]
        return summary

    def _preview(self, metadata: dict[str, Any]) -> str:
        mime_type = str(metadata.get("mimeType", ""))
        file_id = str(metadata.get("id", ""))
        if mime_type in _EXPORTABLE:
            return self._client.export_text(file_id, _EXPORTABLE[mime_type])
        if mime_type.startswith("text/") or mime_type in {"application/json", "application/xml"}:
            return self._client.download_text(file_id)
        return "Preview is unavailable for this file type. Use the Drive link instead."


def _file_summary(item: dict[str, Any]) -> dict[str, str]:
    return {
        "id": str(item.get("id", "")),
        "name": str(item.get("name", "")),
        "mime_type": str(item.get("mimeType", "")),
        "modified_time": str(item.get("modifiedTime", "")),
        "link": str(item.get("webViewLink", "")),
    }
