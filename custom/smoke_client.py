"""Onboard the throwaway Home Assistant that smoke.sh started and use what this fork changes."""

import asyncio
import sys

import aiohttp

URL = "http://127.0.0.1:8123"
CLIENT = f"{URL}/"
EV = {"type": "ev", "stat_energy_from": "sensor.smoke_ev_energy"}


async def main() -> None:
    """Run the checks."""
    async with aiohttp.ClientSession(raise_for_status=True) as http:
        user = {
            "client_id": CLIENT,
            "name": "smoke",
            "username": "smoke",
            "password": "smoke",
            "language": "en",
        }
        async with http.post(f"{URL}/api/onboarding/users", json=user) as response:
            code = (await response.json())["auth_code"]
        grant = {
            "client_id": CLIENT,
            "grant_type": "authorization_code",
            "code": code,
        }
        async with http.post(f"{URL}/auth/token", data=grant) as response:
            token = (await response.json())["access_token"]

        async with http.ws_connect(f"{URL}/api/websocket") as ws:
            await ws.receive_json()
            await ws.send_json({"type": "auth", "access_token": token})
            assert (await ws.receive_json())["type"] == "auth_ok"
            number = 0

            async def call(command: str, **data: object) -> dict:
                nonlocal number
                number += 1
                await ws.send_json({"id": number, "type": command, **data})
                while (reply := await ws.receive_json()).get("id") != number:
                    pass
                assert reply["success"], (command, reply)
                return reply["result"]

            for _ in range(120):
                if (state := (await call("get_config"))["state"]) == "RUNNING":
                    break
                await asyncio.sleep(2)
            assert state == "RUNNING", state

            # Other integrations register their panels through the stock frontend module.
            panels = await call("get_panels")
            missing = {"config", "energy", "history", "profile"} - set(panels)
            assert not missing, f"panels missing: {missing}, got {sorted(panels)}"
            await call("frontend/get_themes")
            await call("frontend/get_translations", language="en", category="title")

            saved = await call("energy/save_prefs", energy_sources=[EV])
            assert saved["energy_sources"][0]["type"] == "ev", saved
            await call("energy/validate")

        async with http.get(f"{URL}/") as response:
            page = await response.text()
        assert "frontend_latest/" in page, "the dashboard page is empty"
    sys.stdout.write("panels, themes and the EV energy source work\n")


asyncio.run(main())
