#!/usr/bin/env python3
"""Baut _site/ aus site/ und erzeugt die JSON-API aus allen GitHub Releases."""
import glob
import hashlib
import json
import os
import plistlib
import re
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

REPO = os.environ["GITHUB_REPOSITORY"]
API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
BASE = os.environ["BASE_URL"].rstrip("/").replace("http://", "https://")
OUT = Path("_site")


def releases():
    page, result = 1, []
    while True:
        req = urllib.request.Request(
            f"{API}/repos/{REPO}/releases?per_page=100&page={page}",
            headers={
                "Authorization": f"Bearer {os.environ['GH_TOKEN']}",
                "Accept": "application/vnd.github+json",
            },
        )
        with urllib.request.urlopen(req) as r:
            batch = json.load(r)
        result += batch
        if len(batch) < 100:
            return result
        page += 1


def cached():
    """Bereits ausgelesene Apps aus der letzten Version der Seite."""
    try:
        with urllib.request.urlopen(f"{BASE}/api/apps.json", timeout=20) as r:
            return {a["id"]: a for a in json.load(r)["apps"]}
    except Exception:
        return {}


def read_ipa(path):
    with zipfile.ZipFile(path) as z:
        name = next(
            n for n in z.namelist() if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", n)
        )
        info = plistlib.loads(z.read(name))
    return {
        "name": info.get("CFBundleDisplayName") or info.get("CFBundleName"),
        "package": info.get("CFBundleIdentifier"),
        "version": info.get("CFBundleShortVersionString"),
        "build": info.get("CFBundleVersion"),
        "minOS": info.get("MinimumOSVersion"),
    }


def read_apk(path):
    home = os.environ.get("ANDROID_HOME", "/usr/local/lib/android/sdk")
    tools = glob.glob(f"{home}/build-tools/*/aapt2")
    tools.sort(key=lambda p: [int(x) for x in re.findall(r"\d+", Path(p).parent.name)])
    text = subprocess.run(
        [tools[-1], "dump", "badging", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout

    def find(pattern):
        m = re.search(pattern, text, re.M)
        return m.group(1) if m else None

    return {
        "name": find(r"^application-label:'(.*)'$"),
        "package": find(r"^package: name='([^']*)'"),
        "version": find(r"versionName='([^']*)'"),
        "build": find(r"versionCode='([^']*)'"),
        "minOS": find(r"^(?:minSdkVersion|sdkVersion):'([^']*)'"),
    }


def inspect(asset):
    ext = asset["name"].rsplit(".", 1)[-1].lower()
    info = {}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"app.{ext}"
        digest = hashlib.sha256()
        with urllib.request.urlopen(asset["browser_download_url"]) as r, open(path, "wb") as f:
            while chunk := r.read(1 << 20):
                digest.update(chunk)
                f.write(chunk)
        try:
            info = read_ipa(path) if ext == "ipa" else read_apk(path)
        except Exception as e:
            print(f"::warning::Metadaten von {asset['name']} nicht lesbar: {e!r}")
    info = {k: info.get(k) for k in ("name", "package", "version", "build", "minOS")}
    info["name"] = info["name"] or asset["name"].rsplit(".", 1)[0]
    info["sha256"] = digest.hexdigest()
    return info


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree("site", OUT)
    known = cached()
    apps = []
    for rel in releases():
        if rel["draft"]:
            continue
        for asset in rel["assets"]:
            ext = asset["name"].rsplit(".", 1)[-1].lower()
            if ext not in ("apk", "ipa"):
                continue
            old = known.get(asset["id"])
            keys = ("name", "package", "version", "build", "minOS", "sha256")
            info = {k: old.get(k) for k in keys} if old else inspect(asset)
            app = {
                "id": asset["id"],
                "platform": "ios" if ext == "ipa" else "android",
                **info,
                "file": asset["name"],
                "size": asset["size"],
                "notes": rel["body"] or "",
                "tag": rel["tag_name"],
                "uploadedAt": asset["created_at"],
                "downloadUrl": asset["browser_download_url"],
                "installUrl": asset["browser_download_url"],
            }
            if ext == "ipa":
                app["installUrl"] = None
                if app["package"] and app["version"]:
                    manifest = OUT / "api" / "manifests" / f"{asset['id']}.plist"
                    manifest.parent.mkdir(parents=True, exist_ok=True)
                    manifest.write_bytes(plistlib.dumps({"items": [{
                        "assets": [{"kind": "software-package", "url": app["downloadUrl"]}],
                        "metadata": {
                            "bundle-identifier": app["package"],
                            "bundle-version": app["version"],
                            "kind": "software",
                            "title": app["name"],
                        },
                    }]}))
                    app["installUrl"] = (
                        "itms-services://?action=download-manifest&url="
                        f"{BASE}/api/manifests/{asset['id']}.plist"
                    )
            apps.append(app)

    apps.sort(key=lambda a: a["uploadedAt"], reverse=True)
    write_json(OUT / "api" / "apps.json", {"repo": REPO, "apps": apps})
    seen = set()
    for app in apps:
        package = app["package"]
        if not package or not re.fullmatch(r"[A-Za-z0-9_.-]+", package):
            continue
        key = f"{app['platform']}/{package}"
        if key not in seen:
            seen.add(key)
            write_json(OUT / "api" / "latest" / f"{key}.json", app)
    print(f"{len(apps)} Dateien veröffentlicht")


if __name__ == "__main__":
    main()
