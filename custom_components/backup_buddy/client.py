"""Talk to the add-on (status) and, through it, to the friend's WebDAV server."""

import base64
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import quote, unquote, urlsplit
from xml.etree import ElementTree

from aiohttp import ClientResponse, ClientSession, ClientTimeout

QUICK = ClientTimeout(total=15, connect=5)
# A backup can take hours on a slow line.
TRANSFER = ClientTimeout(total=43200, connect=30)
MAX_REPLY = 5 * 1024 * 1024
DAV = "{DAV:}"


class BuddyError(Exception):
    """The add-on or the friend did not answer as expected."""


class BuddyAuthError(BuddyError):
    """The password or token was refused."""


class BuddyNotFound(BuddyError):
    """The file is not there."""


def _check(response: ClientResponse, *expected: int) -> None:
    if response.status in expected:
        return
    if response.status in (401, 403):
        raise BuddyAuthError("Access refused")
    if response.status == 404:
        raise BuddyNotFound("Not found")
    if response.status == 507:
        raise BuddyError("your friend has no room left")
    raise BuddyError(f"Unexpected answer {response.status}")


async def _read(response: ClientResponse) -> bytes:
    """Read a small reply, never more than MAX_REPLY."""
    body = bytearray()
    async for chunk in response.content.iter_chunked(65536):
        body.extend(chunk)
        if len(body) > MAX_REPLY:
            raise BuddyError("Reply too large")
    return bytes(body)


async def async_fetch_status(
    session: ClientSession, host: str, port: int, token: str
) -> dict[str, Any]:
    async with session.get(
        f"http://{host}:{port}/api/status",
        headers={"Authorization": f"Bearer {token}"},
        timeout=QUICK,
    ) as response:
        _check(response, 200)
        return await response.json()


class WebDav:
    """The few WebDAV calls a backup needs, all in the root folder."""

    def __init__(
        self, session: ClientSession, url: str, username: str, password: str
    ) -> None:
        self._session = session
        self._url = url.rstrip("/")
        token = base64.b64encode(f"{username}:{password}".encode()).decode()
        self._auth = {"Authorization": f"Basic {token}"}

    def _file(self, name: str) -> str:
        return f"{self._url}/{quote(name, safe='')}"

    async def list(self) -> dict[str, int]:
        """Return file names and sizes."""
        async with self._session.request(
            "PROPFIND",
            f"{self._url}/",
            headers={**self._auth, "Depth": "1"},
            timeout=QUICK,
        ) as response:
            _check(response, 207)
            body = await _read(response)
        try:
            tree = ElementTree.fromstring(body)
        except ElementTree.ParseError as err:
            raise BuddyError("Unreadable file list") from err
        files = {}
        for item in tree.iter(f"{DAV}response"):
            if item.find(f".//{DAV}collection") is not None:
                continue
            href = item.findtext(f"{DAV}href") or ""
            size = item.findtext(f".//{DAV}getcontentlength") or "0"
            name = unquote(urlsplit(href).path.rstrip("/").rsplit("/", 1)[-1])
            if name and size.isdigit():
                files[name] = int(size)
        return files

    async def put(self, name: str, data: bytes | AsyncIterator[bytes]) -> None:
        async with self._session.put(
            self._file(name), data=data, headers=self._auth, timeout=TRANSFER
        ) as response:
            _check(response, 200, 201, 204)

    async def read(self, name: str) -> bytes:
        async with self._session.get(
            self._file(name), headers=self._auth, timeout=QUICK
        ) as response:
            _check(response, 200)
            return await _read(response)

    async def stream(self, name: str) -> AsyncIterator[bytes]:
        """Open a file and return its content piece by piece."""
        response = await self._session.get(
            self._file(name), headers=self._auth, timeout=TRANSFER
        )
        try:
            _check(response, 200)
        except BuddyError:
            response.release()
            raise

        async def chunks() -> AsyncIterator[bytes]:
            try:
                async for chunk in response.content.iter_chunked(1024 * 1024):
                    yield chunk
            finally:
                response.release()

        return chunks()

    async def delete(self, name: str) -> None:
        async with self._session.delete(
            self._file(name), headers=self._auth, timeout=QUICK
        ) as response:
            _check(response, 200, 204)
