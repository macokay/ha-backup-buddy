"""The friend's Home Assistant as a place to store backups."""

import logging
from collections.abc import AsyncIterator, Callable, Coroutine
from contextlib import suppress
from functools import wraps
from typing import Any

from aiohttp import ClientError
from homeassistant.components.backup import (
    AgentBackup,
    BackupAgent,
    BackupAgentError,
    BackupNotFound,
    OnProgressCallback,
    suggested_filename,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.json import json_dumps
from homeassistant.util.json import json_loads_object

from .client import BuddyAuthError, BuddyError, BuddyNotFound
from .const import DATA_BACKUP_AGENT_LISTENERS, DOMAIN
from .coordinator import BuddyConfigEntry

_LOGGER = logging.getLogger(__name__)
METADATA = ".metadata.json"


async def async_get_backup_agents(
    hass: HomeAssistant, **kwargs: Any
) -> list[BackupAgent]:
    entries: list[BuddyConfigEntry] = hass.config_entries.async_loaded_entries(DOMAIN)
    return [
        BuddyBackupAgent(entry)
        for entry in entries
        if entry.runtime_data.data.get("send")
    ]


@callback
def async_register_backup_agents_listener(
    hass: HomeAssistant, *, listener: Callable[[], None], **kwargs: Any
) -> Callable[[], None]:
    hass.data.setdefault(DATA_BACKUP_AGENT_LISTENERS, []).append(listener)

    @callback
    def remove_listener() -> None:
        hass.data[DATA_BACKUP_AGENT_LISTENERS].remove(listener)

    return remove_listener


def _as_backup_error[**P, R](
    func: Callable[P, Coroutine[Any, Any, R]],
) -> Callable[P, Coroutine[Any, Any, R]]:
    @wraps(func)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return await func(*args, **kwargs)
        except BuddyAuthError as err:
            raise BackupAgentError(
                "Your friend refused the password. Ask for a new code."
            ) from err
        except BuddyNotFound as err:
            raise BackupNotFound(str(err)) from err
        except (BuddyError, ClientError, TimeoutError) as err:
            raise BackupAgentError(
                f"Could not reach your friend, or there is no room: {err}"
            ) from err

    return wrapper


def _filenames(backup: AgentBackup) -> tuple[str, str]:
    """Same names as the WebDAV integration, so its copies are still listed."""
    base = suggested_filename(backup).rsplit(".", 1)[0]
    # The name is typed by a person and must stay one file name on the friend's side.
    base = base.replace("/", "_").replace("\\", "_").lstrip(".") or "backup"
    return f"{base}.tar", f"{base}{METADATA}"


class BuddyBackupAgent(BackupAgent):
    domain = DOMAIN
    name = "Backup Buddy"

    def __init__(self, entry: BuddyConfigEntry) -> None:
        self.unique_id = entry.entry_id
        self._coordinator = entry.runtime_data

    async def _backups(self) -> dict[str, AgentBackup]:
        dav = self._coordinator.dav
        files = await dav.list()
        backups = {}
        for name in files:
            if (
                not name.endswith(METADATA)
                or f"{name.removesuffix(METADATA)}.tar" not in files
            ):
                continue
            try:
                backup = AgentBackup.from_dict(json_loads_object(await dav.read(name)))
            except (KeyError, TypeError, ValueError) as err:
                _LOGGER.warning("Skipping unreadable backup details %s: %s", name, err)
                continue
            backups[backup.backup_id] = backup
        return backups

    async def _backup(self, backup_id: str) -> AgentBackup:
        if backup := (await self._backups()).get(backup_id):
            return backup
        raise BackupNotFound(f"Backup {backup_id} not found")

    @_as_backup_error
    async def async_list_backups(self, **kwargs: Any) -> list[AgentBackup]:
        return list((await self._backups()).values())

    @_as_backup_error
    async def async_get_backup(self, backup_id: str, **kwargs: Any) -> AgentBackup:
        return await self._backup(backup_id)

    @_as_backup_error
    async def async_upload_backup(
        self,
        *,
        open_stream: Callable[[], Coroutine[Any, Any, AsyncIterator[bytes]]],
        backup: AgentBackup,
        on_progress: OnProgressCallback,
        **kwargs: Any,
    ) -> None:
        dav = self._coordinator.dav
        archive, details = _filenames(backup)
        sent = 0

        async def counted() -> AsyncIterator[bytes]:
            nonlocal sent
            async for chunk in await open_stream():
                sent += len(chunk)
                on_progress(bytes_uploaded=sent)
                yield chunk

        try:
            await dav.put(archive, counted())
            if (stored := (await dav.list()).get(archive)) != sent:
                raise BuddyError(f"only {stored or 0} of {sent} bytes arrived")
            await dav.put(details, json_dumps(backup.as_dict()).encode())
        except Exception:
            # A half file would only take up the friend's room.
            with suppress(BuddyError, ClientError, TimeoutError):
                await dav.delete(archive)
            raise

    @_as_backup_error
    async def async_download_backup(
        self, backup_id: str, **kwargs: Any
    ) -> AsyncIterator[bytes]:
        backup = await self._backup(backup_id)
        return await self._coordinator.dav.stream(_filenames(backup)[0])

    @_as_backup_error
    async def async_delete_backup(self, backup_id: str, **kwargs: Any) -> None:
        backup = await self._backup(backup_id)
        dav = self._coordinator.dav
        for name in _filenames(backup):
            await dav.delete(name)
