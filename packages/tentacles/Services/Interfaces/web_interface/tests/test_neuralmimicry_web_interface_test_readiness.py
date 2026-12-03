#  NeuralMimicry regression test for the web interface test fixture.
#
#  CI, 3 Dec 2026: on a loaded arm64 runner the backtesting route test was
#  refused a connection to its own test server. WebInterface.started is set
#  before uvicorn binds its socket, and the fixture yielded as soon as that flag
#  flipped. The fixture must only yield once the server accepts connections.
#
#  This library is free software; you can redistribute it and/or
#  modify it under the terms of the GNU Lesser General Public
#  License as published by the Free Software Foundation; either
#  version 3.0 of the License, or (at your option) any later version.
import asyncio
from unittest import mock

import aiohttp
import pytest
import uvicorn

import octobot.enums
import tentacles.Services.Interfaces.web_interface.tests as web_interface_tests


pytestmark = pytest.mark.asyncio

# Long enough that a request sent before uvicorn binds its socket is refused.
_DELAYED_BIND_SECONDS = 1.0


async def test_get_web_interface_yields_only_once_the_server_accepts_connections():
    original_startup = uvicorn.Server.startup

    async def delayed_startup(self, *args, **kwargs):
        # A loaded runner: WebInterface.started is already true while uvicorn
        # has not created its listening socket yet.
        await asyncio.sleep(_DELAYED_BIND_SECONDS)
        return await original_startup(self, *args, **kwargs)

    with mock.patch.object(uvicorn.Server, "startup", delayed_startup):
        async with web_interface_tests.get_web_interface(
            False, octobot.enums.OctoBotDistribution.DEFAULT
        ) as interface:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"http://127.0.0.1:{interface.port}/api/ping") as response:
                    assert response.status == 200
