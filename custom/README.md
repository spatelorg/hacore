# Custom Home Assistant

This branch is an upstream release plus one commit per custom feature. Each such commit has a `Custom-Feature: <id>`
trailer; moving to a new release cherry-picks them. To add a feature, add a commit with a new trailer.

- `release.json`: the custom dashboard and Matter server releases this branch uses. Written by the release tool.
- `stage.py`: builds the deployable bundle (changed integrations as custom integrations, with the pinned dashboard inside `frontend`).
- `smoke.sh`, `smoke_client.py`: boot the official image of the same release with the bundle and use it.
- `install_test_env.sh`: test environment for the changed integrations.
