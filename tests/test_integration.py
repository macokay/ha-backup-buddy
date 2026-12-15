"""The integration inside a test Home Assistant, with a stand-in add-on and friend."""

import base64
import dataclasses
from urllib.parse import quote, unquote

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from homeassistant.components.backup import (
    AgentBackup,
    BackupAgentError,
    BackupNotFound,
)
from homeassistant.config_entries import SOURCE_HASSIO, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.hassio import HassioServiceInfo

from custom_components.backup_buddy.backup import async_get_backup_agents
from custom_components.backup_buddy.const import DOMAIN

TOKEN = "status-token"
AUTH = "Basic " + base64.b64encode(b"backup:friends-password-123").decode()


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations, socket_enabled):
    yield


class Friend:
    """The add-on's status page and the friend's WebDAV server in one."""

    def __init__(self):
        self.files = {}
        self.roles = {"send": True, "receive": True}
        self.truncate = False
        self.listings = 0

    async def status(self, request):
        if request.headers.get("Authorization") != f"Bearer {TOKEN}":
            return web.Response(status=401)
        url = f"http://127.0.0.1:{request.url.port}/dav"
        send = {"url": url, "username": "backup", "password": "friends-password-123"}
        receive = {
            "last_backup": "2026-12-15T04:00:00+00:00",
            "stored": 5,
            "paused": False,
        }
        return web.json_response(
            {
                "name": "Me",
                "buddy": "Anna",
                "send": send if self.roles["send"] else None,
                "receive": receive if self.roles["receive"] else None,
            }
        )

    async def dav(self, request):
        if request.headers.get("Authorization") != AUTH:
            return web.Response(status=401)
        name = unquote(request.match_info.get("name", ""))
        if request.method == "PROPFIND":
            self.listings += 1
            items = "".join(
                f"<D:response><D:href>/dav/{quote(n)}</D:href><D:propstat><D:prop>"
                f"<D:getcontentlength>{len(d)}</D:getcontentlength></D:prop></D:propstat></D:response>"
                for n, d in self.files.items()
            )
            body = f'<D:multistatus xmlns:D="DAV:">{items}</D:multistatus>'
            return web.Response(status=207, text=body)
        if request.method == "PUT":
            data = await request.read()
            self.files[name] = data[:-1] if self.truncate else data
            return web.Response(status=201)
        if name not in self.files:
            return web.Response(status=404)
        if request.method == "DELETE":
            del self.files[name]
            return web.Response(status=204)
        return web.Response(body=self.files[name])


@pytest.fixture
async def friend():
    fake = Friend()
    app = web.Application(client_max_size=10 * 1024 * 1024)
    app.router.add_get("/api/status", fake.status)
    app.router.add_route("*", "/dav/", fake.dav)
    app.router.add_route("*", "/dav/{name}", fake.dav)
    server = TestServer(app, host="127.0.0.1")
    await server.start_server()
    fake.port = server.port
    yield fake
    await server.close()


def discovery(port):
    config = {
        "host": "127.0.0.1",
        "port": port,
        "token": TOKEN,
        "addon": "Backup Buddy",
    }
    return HassioServiceInfo(
        config=config, name="Backup Buddy", slug="local_backup_buddy", uuid="1234"
    )


async def add(hass, friend):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_HASSIO}, data=discovery(friend.port)
    )
    assert result["type"] is FlowResultType.FORM
    assert not result["data_schema"], "nothing to fill in"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    return result["result"]


def backup(backup_id="abc", name="Automatic backup 2026.12.2"):
    return AgentBackup(
        addons=[],
        backup_id=backup_id,
        date="2026-12-15T05:00:00+01:00",
        database_included=True,
        extra_metadata={},
        folders=[],
        homeassistant_included=True,
        homeassistant_version="2026.12.2",
        name=name,
        protected=True,
        size=11,
    )


async def upload(agent, item, content=b"hello world"):
    async def open_stream():
        async def chunks():
            yield content[:5]
            yield content[5:]

        return chunks()

    seen = []
    await agent.async_upload_backup(
        open_stream=open_stream,
        backup=item,
        on_progress=lambda *, bytes_uploaded: seen.append(bytes_uploaded),
    )
    return seen


async def test_discovered_added_and_shows_entities(hass, friend):
    entry = await add(hass, friend)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.title == "Backup Buddy: Anna"
    states = {state.entity_id: state.state for state in hass.states.async_all()}
    assert states["binary_sensor.backup_buddy_buddy_online"] == "on"
    assert states["binary_sensor.backup_buddy_receiving_paused"] == "off"
    assert (
        states["sensor.backup_buddy_last_backup_from_buddy"]
        == "2026-12-15T04:00:00+00:00"
    )


async def test_only_receive_offers_no_backup_location(hass, friend):
    friend.roles["send"] = False
    await add(hass, friend)
    assert await async_get_backup_agents(hass) == []
    assert hass.states.get("binary_sensor.backup_buddy_buddy_online") is None


async def test_upload_list_download_delete(hass, friend):
    await add(hass, friend)
    (agent,) = await async_get_backup_agents(hass)
    assert await upload(agent, backup()) == [5, 11]
    assert sorted(friend.files) == [
        "Automatic_backup_2026.12.2_2026-12-15_05.00_00000000.metadata.json",
        "Automatic_backup_2026.12.2_2026-12-15_05.00_00000000.tar",
    ]
    assert [b.backup_id for b in await agent.async_list_backups()] == ["abc"]
    stream = await agent.async_download_backup("abc")
    assert b"".join([chunk async for chunk in stream]) == b"hello world"
    await agent.async_delete_backup("abc")
    assert friend.files == {}
    with pytest.raises(BackupNotFound):
        await agent.async_get_backup("abc")


async def test_half_an_upload_is_removed(hass, friend):
    await add(hass, friend)
    (agent,) = await async_get_backup_agents(hass)
    friend.truncate = True
    with pytest.raises(BackupAgentError):
        await upload(agent, backup())
    assert friend.files == {}


async def test_a_name_cannot_leave_the_folder(hass, friend):
    await add(hass, friend)
    (agent,) = await async_get_backup_agents(hass)
    await upload(agent, backup(name="../../etc/passwd"))
    assert all(
        name.startswith(".._.._etc_passwd") or "/" not in name for name in friend.files
    )
    assert len(await agent.async_list_backups()) == 1


async def test_the_list_is_kept_for_a_while_and_forgotten_after_a_change(hass, friend):
    await add(hass, friend)
    (agent,) = await async_get_backup_agents(hass)
    await upload(agent, backup())
    friend.listings = 0
    assert len(await agent.async_list_backups()) == 1
    assert len(await agent.async_list_backups()) == 1
    assert await agent.async_get_backup("abc")
    assert friend.listings == 1
    await agent.async_delete_backup("abc")
    assert await agent.async_list_backups() == []


async def test_a_new_upload_shows_up_at_once(hass, friend):
    await add(hass, friend)
    (agent,) = await async_get_backup_agents(hass)
    assert await agent.async_list_backups() == []
    await upload(agent, backup())
    assert [b.backup_id for b in await agent.async_list_backups()] == ["abc"]


async def test_a_backup_that_is_not_encrypted_is_not_sent(hass, friend):
    await add(hass, friend)
    (agent,) = await async_get_backup_agents(hass)
    open_streams = []

    async def open_stream():
        open_streams.append(1)
        raise AssertionError("the backup must not even be opened")

    with pytest.raises(BackupAgentError, match="not encrypted"):
        await agent.async_upload_backup(
            open_stream=open_stream,
            backup=dataclasses.replace(backup(), protected=False),
            on_progress=lambda **_: None,
        )
    assert friend.files == {}
    assert open_streams == []
