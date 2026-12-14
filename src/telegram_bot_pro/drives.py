# Author: Houtan Marzi (هوتن مرزی)
# Copyright (c) 2026 Houtan Marzi. All Rights Reserved.
# نویسنده: هوتن مرزی | تمامی حقوق محفوظ است. © ۲۰۲۶ هوتن مرزی
"""Cloud-drive inbox adapters — ready to connect, secrets via env only.

One interface (`list_items`) for every provider:
- ``local``        working now (any synced folder: Drive/Dropbox/
                   OneDrive/Samsung desktop sync, NAS, …)
- ``google_drive`` OAuth access token in GOOGLE_DRIVE_ACCESS_TOKEN
- ``dropbox``      OAuth access token in DROPBOX_ACCESS_TOKEN
- ``onedrive``     OAuth access token in ONEDRIVE_ACCESS_TOKEN (Graph)
- ``webdav``       WEBDAV_URL + WEBDAV_USERNAME/WEBDAV_PASSWORD env
- ``samsung_cloud``no public third-party API — documented limitation,
                   workaround is the local synced folder (see docs)

Tokens are read from the environment (secure store) at call time and
never stored in config or repo. Without a token an adapter raises
``NotConfiguredError`` with bilingual setup instructions instead of
failing obscurely. Full guide: docs/DRIVES.md / docs/DRIVES.fa.md
"""
from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .config import DriveConfig
from .errors import ConfigError, NetworkError, TelegramError


class NotConfiguredError(ConfigError):
    """Adapter chosen but its credential/env is not set up yet."""


class UnsupportedDriveError(ConfigError):
    """Provider cannot be connected directly (e.g. Samsung Cloud)."""


@dataclass
class DriveItem:
    id: str
    name: str
    provider: str
    modified: str = ""
    size: int | None = None
    path: str = ""        # local path when available
    url: str = ""

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "provider": self.provider,
                "modified": self.modified, "size": self.size,
                "path": self.path, "url": self.url}


SETUP_HINTS = {
    "google_drive": (
        "Google Drive: create an OAuth client in Google Cloud Console, "
        "grant drive.readonly, put the access token in env "
        "GOOGLE_DRIVE_ACCESS_TOKEN (secure store). See docs/DRIVES.md. / "
        "گوگل درایو: کلاینت OAuth بسازید، دسترسی drive.readonly بدهید و "
        "توکن را در متغیر محیطی GOOGLE_DRIVE_ACCESS_TOKEN بگذارید."),
    "dropbox": (
        "Dropbox: create an app at dropbox.com/developers, generate an "
        "access token, put it in env DROPBOX_ACCESS_TOKEN. See "
        "docs/DRIVES.md. / دراپ‌باکس: در dropbox.com/developers اپ بسازید "
        "و توکن را در DROPBOX_ACCESS_TOKEN بگذارید."),
    "onedrive": (
        "OneDrive: register an app in Microsoft Entra, grant "
        "Files.Read, put the access token in env "
        "ONEDRIVE_ACCESS_TOKEN. See docs/DRIVES.md. / وان‌درایو: اپ در "
        "Microsoft Entra ثبت کنید، دسترسی Files.Read بدهید و توکن را "
        "در ONEDRIVE_ACCESS_TOKEN بگذارید."),
    "webdav": (
        "WebDAV: set WEBDAV_URL (folder URL), WEBDAV_USERNAME and "
        "WEBDAV_PASSWORD in env. / برای WebDAV متغیرهای WEBDAV_URL و "
        "WEBDAV_USERNAME و WEBDAV_PASSWORD را تنظیم کنید."),
    "samsung_cloud": (
        "Samsung Cloud has no public API for third-party bots and "
        "cannot be connected directly. Workaround: sync the folder to "
        "a computer (Samsung Cloud / OneDrive sync) or move files to "
        "Google Drive/OneDrive, then watch that synced folder with the "
        "'local' adapter. See docs/DRIVES.md. / سامسونگ کلاود API "
        "عمومی برای بات شخص ثالث ندارد و مستقیم وصل نمی‌شود؛ پوشه را "
        "با کامپیوتر همگام کنید و با آداپتور local پایش کنید."),
}


class DriveAdapter:
    provider = "base"

    def list_items(self, limit: int = 100) -> list[DriveItem]:
        raise NotImplementedError

    def status(self) -> dict:
        return {"provider": self.provider, "configured": True}


class LocalFolderAdapter(DriveAdapter):
    """Watch any local/synced folder. Works today, no account needed."""

    provider = "local"

    def __init__(self, folder: str):
        if not folder:
            raise NotConfiguredError(
                "Local adapter needs a folder path (setup wizard or "
                "config drive.folder). / مسیر پوشه محلی لازم است.")
        self.folder = Path(folder).expanduser()

    def list_items(self, limit: int = 100) -> list[DriveItem]:
        if not self.folder.is_dir():
            raise NotConfiguredError(
                f"Folder not found: {self.folder} / پوشه پیدا نشد.")
        items = []
        for p in sorted(self.folder.rglob("*")):
            if p.is_file() and not p.name.startswith("."):
                st = p.stat()
                items.append(DriveItem(
                    id=str(p.relative_to(self.folder)), name=p.name,
                    provider=self.provider,
                    modified=str(int(st.st_mtime)), size=st.st_size,
                    path=str(p)))
            if len(items) >= limit:
                break
        return items


class _OAuthAdapter(DriveAdapter):
    env_token = ""
    provider = "oauth"

    def __init__(self, folder: str = "",
                 opener: Callable = urllib.request.urlopen,
                 token: str | None = None):
        self.folder = folder
        self._opener = opener
        self._token = token  # tests only; production reads env

    def _get_token(self) -> str:
        token = self._token or os.environ.get(self.env_token, "").strip()
        if not token:
            raise NotConfiguredError(SETUP_HINTS[self.provider])
        return token

    def status(self) -> dict:
        configured = bool(self._token
                          or os.environ.get(self.env_token, "").strip())
        return {"provider": self.provider, "configured": configured,
                "env_token": self.env_token,
                "hint": None if configured else SETUP_HINTS[self.provider]}

    def _request_json(self, url: str, *, data: bytes | None = None,
                      headers: dict | None = None) -> dict:
        req = urllib.request.Request(
            url, data=data, method="POST" if data else "GET",
            headers={"Authorization": f"Bearer {self._get_token()}",
                     **(headers or {})})
        try:
            with self._opener(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise TelegramError(
                f"{self.provider} API HTTP {e.code}; check token/"
                "permissions. / خطای API؛ توکن و دسترسی را چک کنید.")
        except urllib.error.URLError as e:
            raise NetworkError(f"{self.provider} network error: {e.reason}")


class GoogleDriveAdapter(_OAuthAdapter):
    provider = "google_drive"
    env_token = "GOOGLE_DRIVE_ACCESS_TOKEN"

    def list_items(self, limit: int = 100) -> list[DriveItem]:
        q = f"'{self.folder}' in parents and trashed=false" \
            if self.folder else "trashed=false"
        params = urllib.parse.urlencode({
            "q": q, "pageSize": min(limit, 1000),
            "fields": "files(id,name,modifiedTime,size,webViewLink)",
            "orderBy": "modifiedTime desc"})
        data = self._request_json(
            f"https://www.googleapis.com/drive/v3/files?{params}")
        return [DriveItem(id=f["id"], name=f.get("name", ""),
                          provider=self.provider,
                          modified=f.get("modifiedTime", ""),
                          size=int(f["size"]) if f.get("size") else None,
                          url=f.get("webViewLink", ""))
                for f in data.get("files", [])]


class DropboxAdapter(_OAuthAdapter):
    provider = "dropbox"
    env_token = "DROPBOX_ACCESS_TOKEN"

    def list_items(self, limit: int = 100) -> list[DriveItem]:
        body = json.dumps({"path": self.folder or "",
                           "limit": min(limit, 2000)}).encode()
        data = self._request_json(
            "https://api.dropboxapi.com/2/files/list_folder", data=body,
            headers={"Content-Type": "application/json"})
        return [DriveItem(id=e.get("id", e.get("path_lower", "")),
                          name=e.get("name", ""), provider=self.provider,
                          modified=e.get("server_modified", ""),
                          size=e.get("size"), path=e.get("path_display", ""))
                for e in data.get("entries", []) if e.get(".tag") == "file"]


class OneDriveAdapter(_OAuthAdapter):
    provider = "onedrive"
    env_token = "ONEDRIVE_ACCESS_TOKEN"

    def list_items(self, limit: int = 100) -> list[DriveItem]:
        base = "https://graph.microsoft.com/v1.0/me/drive"
        path = (f"/root:/{urllib.parse.quote(self.folder)}:/children"
                if self.folder else "/root/children")
        data = self._request_json(f"{base}{path}?$top={min(limit, 999)}")
        return [DriveItem(id=e["id"], name=e.get("name", ""),
                          provider=self.provider,
                          modified=e.get("lastModifiedDateTime", ""),
                          size=e.get("size"), url=e.get("webUrl", ""))
                for e in data.get("value", []) if "file" in e]


class WebDAVAdapter(DriveAdapter):
    provider = "webdav"

    def __init__(self, folder: str = "",
                 opener: Callable = urllib.request.urlopen):
        self.folder = folder
        self._opener = opener

    def status(self) -> dict:
        configured = bool(os.environ.get("WEBDAV_URL", "").strip())
        return {"provider": self.provider, "configured": configured,
                "hint": None if configured else SETUP_HINTS["webdav"]}

    def list_items(self, limit: int = 100) -> list[DriveItem]:
        url = os.environ.get("WEBDAV_URL", "").strip()
        if not url:
            raise NotConfiguredError(SETUP_HINTS["webdav"])
        if self.folder:
            url = url.rstrip("/") + "/" + self.folder.strip("/")
        headers = {"Depth": "1", "Content-Type": "application/xml"}
        user = os.environ.get("WEBDAV_USERNAME", "")
        password = os.environ.get("WEBDAV_PASSWORD", "")
        if user:
            cred = base64.b64encode(f"{user}:{password}".encode()).decode()
            headers["Authorization"] = f"Basic {cred}"
        req = urllib.request.Request(url, method="PROPFIND",
                                     headers=headers)
        try:
            with self._opener(req, timeout=30) as resp:
                xml = resp.read().decode("utf-8", "replace")
        except urllib.error.URLError as e:
            raise NetworkError(f"WebDAV network error: {e.reason}")
        items = []
        ns = {"d": "DAV:"}
        for resp_el in ET.fromstring(xml).findall("d:response", ns):
            href = resp_el.findtext("d:href", "", ns)
            name = urllib.parse.unquote(href.rstrip("/").rsplit("/", 1)[-1])
            if not name or href.rstrip("/") == urllib.parse.urlparse(url).path.rstrip("/"):
                continue
            size_el = resp_el.find(".//d:getcontentlength", ns)
            items.append(DriveItem(
                id=href, name=name, provider=self.provider,
                modified=resp_el.findtext(".//d:getlastmodified", "", ns),
                size=int(size_el.text) if size_el is not None
                and size_el.text else None, url=href))
            if len(items) >= limit:
                break
        return items


class SamsungCloudAdapter(DriveAdapter):
    provider = "samsung_cloud"

    def status(self) -> dict:
        return {"provider": self.provider, "configured": False,
                "supported": False, "hint": SETUP_HINTS["samsung_cloud"]}

    def list_items(self, limit: int = 100) -> list[DriveItem]:
        raise UnsupportedDriveError(SETUP_HINTS["samsung_cloud"])


def make_adapter(drive: DriveConfig, **kwargs) -> DriveAdapter | None:
    provider = drive.provider
    if provider == "none":
        return None
    if provider == "local":
        return LocalFolderAdapter(drive.folder)
    if provider == "google_drive":
        return GoogleDriveAdapter(drive.folder, **kwargs)
    if provider == "dropbox":
        return DropboxAdapter(drive.folder, **kwargs)
    if provider == "onedrive":
        return OneDriveAdapter(drive.folder, **kwargs)
    if provider == "webdav":
        return WebDAVAdapter(drive.folder, **kwargs)
    if provider == "samsung_cloud":
        return SamsungCloudAdapter()
    raise ConfigError(f"Unknown drive provider {provider!r}")
