#!/usr/bin/env bash
# Allowlisted credential-isolated local SAM wrapper (Doc 07 §8.1).
# Rejects deploy/sync/delete; never inherits real AWS credentials.
set -euo pipefail
umask 077

export PATH="$HOME/.local/bin:$PATH"
repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd -- "$repo_root"

if [[ $# -ne 1 ]]; then
    printf '%s\n' 'Usage: sam-local.sh {validate|build}' >&2
    exit 2
fi
command -v sam >/dev/null
case "$1" in
    validate) ;;
    build) command -v docker >/dev/null ;;
    *) printf '%s\n' 'Unsupported local SAM operation (deploy/sync/delete disallowed).' >&2; exit 2 ;;
esac

sandbox="$(mktemp -d)"
trap 'rm -f -- "$sandbox/config" "$sandbox/credentials" "$sandbox/samconfig.toml"; rmdir -- "$sandbox"' EXIT
cat > "$sandbox/config" <<'CONFIG'
[profile btm-local]
region = us-east-1
output = json
CONFIG
cat > "$sandbox/credentials" <<'CREDS'
[btm-local]
aws_access_key_id = BTMLOCALNOTREAL
aws_secret_access_key = BTMLOCALNOTREALSECRET
CREDS
cat > "$sandbox/samconfig.toml" <<'SAMCONFIG'
version = 0.1
SAMCONFIG

local_env=(env -i "PATH=$PATH" "HOME=$HOME" "LANG=C.UTF-8"
    "AWS_CONFIG_FILE=$sandbox/config"
    "AWS_SHARED_CREDENTIALS_FILE=$sandbox/credentials"
    "AWS_PROFILE=btm-local" "AWS_DEFAULT_REGION=us-east-1"
    "AWS_REGION=us-east-1" "AWS_EC2_METADATA_DISABLED=true"
    "AWS_SDK_LOAD_CONFIG=1" "SAM_CLI_TELEMETRY=0")
for name in DOCKER_HOST DOCKER_CONTEXT DOCKER_CONFIG XDG_RUNTIME_DIR; do
    if [[ -v "$name" ]]; then
        local_env+=("$name=${!name}")
    fi
done

case "$1" in
    validate)
        "${local_env[@]}" sam validate --lint --template-file template.yaml \
            --config-file "$sandbox/samconfig.toml"
        ;;
    build)
        "${local_env[@]}" sam build --use-container --template-file template.yaml \
            --config-file "$sandbox/samconfig.toml"
        ;;
esac
