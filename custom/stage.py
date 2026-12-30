#!/usr/bin/env python3
"""Stage the integrations this fork changes as custom integrations."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent.parent
COMPONENTS = "homeassistant/components/"
TRAILER = re.compile(r"^Custom-(Feature|Release): ", re.MULTILINE)


def git(*args: str) -> str:
    """Run git in this repository."""
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()


def upstream_base() -> str:
    """Return the newest commit without one of our trailers."""
    commit = "HEAD"
    while TRAILER.search(git("log", "-1", "--format=%B", commit)):
        commit += "^"
    return git("rev-parse", commit)


def release() -> str:
    """Return the Home Assistant release this branch is based on."""
    const = (ROOT / "homeassistant/const.py").read_text()
    major, minor, patch = (
        re.search(rf"^{name}_VERSION: Final = \"?([^\"\n]+)\"?$", const, re.MULTILINE)[
            1
        ]
        for name in ("MAJOR", "MINOR", "PATCH")
    )
    return f"{major}.{minor}.{patch}"


def changed_components(base: str) -> list[str]:
    """Return the integrations changed since base."""
    changed = git("diff", "--name-only", base, "HEAD", "--", COMPONENTS).splitlines()
    return sorted({path.split("/")[2] for path in changed if path.count("/") > 2})


def download(url: str, sha256: str | None = None) -> bytes:
    """Download a file and verify its checksum."""
    with urllib.request.urlopen(url, timeout=300) as response:
        data = response.read()
    if sha256 and hashlib.sha256(data).hexdigest() != sha256:
        raise SystemExit(f"checksum mismatch for {url}")
    return data


def custom_strings(base: str, current: str, compiled: dict) -> dict:
    """Merge strings we added or changed since base into upstream's translations."""

    def merge(old: dict, new: dict, target: dict, path: str) -> None:
        for key, value in new.items():
            if old.get(key) == value:
                continue
            if isinstance(value, dict):
                previous = old.get(key)
                merge(
                    previous if isinstance(previous, dict) else {},
                    value,
                    target.setdefault(key, {}),
                    f"{path}{key}::",
                )
            elif "[%key:" in value:
                raise SystemExit(f"{path}{key}: custom strings cannot use [%key:...%]")
            else:
                target[key] = value

    merge(json.loads(base), json.loads(current), compiled, "")
    return compiled


def stage(out: Path) -> None:
    """Write the bundle."""
    base, version = upstream_base(), release()
    revision = git("rev-parse", "--short=10", "HEAD")
    components = changed_components(base)
    pins = json.loads((ROOT / "custom/release.json").read_text())

    # Releases compile translations at build time, so they come from the published package.
    index = json.loads(download(f"https://pypi.org/pypi/homeassistant/{version}/json"))
    wheel = next(u for u in index["urls"] if u["packagetype"] == "bdist_wheel")
    package = zipfile.ZipFile(
        io.BytesIO(download(wheel["url"], wheel["digests"]["sha256"]))
    )

    for name in components:
        source, target = ROOT / COMPONENTS / name, out / "custom_components" / name
        shutil.copytree(
            source, target, ignore=shutil.ignore_patterns("__pycache__", "translations")
        )
        manifest = json.loads((target / "manifest.json").read_text())
        manifest["version"] = f"{version}+{revision}"
        (target / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

        prefix = f"{COMPONENTS}{name}/translations/"
        members = [m for m in package.namelist() if m.startswith(prefix)]
        if f"{prefix}en.json" not in members:
            raise SystemExit(f"{name}: no translations in the published package")
        (target / "translations").mkdir()
        for member in members:
            data = package.read(member)
            if member == f"{prefix}en.json":
                merged = custom_strings(
                    git("show", f"{base}:{COMPONENTS}{name}/strings.json"),
                    (source / "strings.json").read_text(),
                    json.loads(data),
                )
                data = json.dumps(merged, indent=2, ensure_ascii=False).encode()
            (target / "translations" / Path(member).name).write_bytes(data)

    # The dashboard travels inside the frontend integration, which serves it from there.
    pinned = pins["frontend"]
    dashboard = zipfile.ZipFile(io.BytesIO(download(pinned["url"], pinned["sha256"])))
    dashboard.extractall(
        out / "custom_components/frontend",
        [m for m in dashboard.namelist() if m.startswith("hass_frontend/")],
    )
    built = out / "custom_components/frontend/hass_frontend/custom-release.txt"
    if built.read_text().strip() != pinned["version"]:
        raise SystemExit(
            f"the dashboard is {built.read_text().strip()}, not the pinned one"
        )

    bundle = {
        "release": version,
        "revision": revision,
        "components": components,
        **pins,
    }
    (out / "bundle.json").write_text(json.dumps(bundle, indent=2) + "\n")
    print(json.dumps(bundle, indent=2))


def main() -> None:
    """Run the script."""
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--out", type=Path)
    group.add_argument("--list-components", action="store_true")
    args = parser.parse_args()
    if args.list_components:
        print("\n".join(changed_components(upstream_base())))
        return
    if args.out.exists():
        raise SystemExit(f"{args.out} already exists")
    stage(args.out)


if __name__ == "__main__":
    main()
