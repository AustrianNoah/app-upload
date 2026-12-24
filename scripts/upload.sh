#!/usr/bin/env bash
# Upload über die GitHub-API, z. B. aus einer CI.
#   GITHUB_TOKEN=... ./scripts/upload.sh user/repo app.apk "Was ist neu"
# Benötigt: curl, jq
set -euo pipefail

repo=${1:?Repo fehlt (user/repo)}
file=${2:?Datei fehlt}
notes=${3:-}
: "${GITHUB_TOKEN:?GITHUB_TOKEN fehlt}"

name=$(basename "$file" | tr -c 'A-Za-z0-9._\n-' '_')
case "$name" in *.apk|*.ipa) ;; *) echo "Nur .apk und .ipa" >&2; exit 1 ;; esac

gh_api() { curl -fsS -H "Authorization: Bearer $GITHUB_TOKEN" -H "Accept: application/vnd.github+json" "$@"; }

# Erst als Entwurf anlegen, damit das Release nie ohne Datei sichtbar ist
id=$(jq -n --arg t "app-$(date +%s)-cli$RANDOM" --arg n "$name" --arg b "$notes" \
      '{tag_name:$t, name:$n, body:$b, draft:true}' |
     gh_api -d @- "https://api.github.com/repos/$repo/releases" | jq -r .id)

gh_api -H "Content-Type: application/octet-stream" -T "$file" -X POST \
  "https://uploads.github.com/repos/$repo/releases/$id/assets?name=$name" >/dev/null

gh_api -X PATCH -d '{"draft":false}' \
  "https://api.github.com/repos/$repo/releases/$id" | jq -r '.assets[0].browser_download_url'
