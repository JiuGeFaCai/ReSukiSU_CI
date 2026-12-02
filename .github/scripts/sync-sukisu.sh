#!/usr/bin/env bash
set -euo pipefail

: "${FORGEJO_URL:?}" "${CODEBERG_ARTIFACT_URL:?}"

export SYNC_NAME='SukiSU Nova'
export TAG_PREFIX=SukiSU_Forgejo
export ARTIFACT_NAME=Manager
export APK_PREFIX=SukiSU_Nova

exec bash "$(dirname -- "${BASH_SOURCE[0]}")/sync-manager.sh"
