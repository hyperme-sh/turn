#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python=$(uv python find 3.13)
scratch=$(mktemp -d)
image="turn-preparation:$(git rev-parse HEAD)-$(basename "$scratch" | tr '[:upper:]' '[:lower:]')"
cleanup() { docker image rm "$image" >/dev/null 2>&1 || true; rm -rf "$scratch"; }
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
mkdir "$scratch/source" "$scratch/tool" "$scratch/layers"
git archive HEAD | tar -xf - -C "$scratch/source"
"$python" scripts/distribution_audit.py source "$scratch/source"
version=8.30.1
archive="gitleaks_${version}_linux_x64.tar.gz"
curl --fail --silent --show-error --location "https://github.com/gitleaks/gitleaks/releases/download/v${version}/${archive}" -o "$scratch/$archive"
printf '%s  %s\n' 551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb "$scratch/$archive" | sha256sum --check
tar -xzf "$scratch/$archive" -C "$scratch/tool" gitleaks
"$scratch/tool/gitleaks" dir "$scratch/source" --config "$PWD/.gitleaks.toml" --redact --no-banner --max-archive-depth 3 --ignore-gitleaks-allow
# Build only the archived revision. Neither checkout credentials nor local files enter the context.
docker build --build-arg SOURCE_SHA="$(git rev-parse HEAD)" --tag "$image" "$scratch/source"
docker save --output "$scratch/image.tar" "$image"
"$python" scripts/distribution_audit.py image "$scratch/image.tar" --output "$scratch/layers"
"$scratch/tool/gitleaks" dir "$scratch/layers" --config "$PWD/.gitleaks.toml" --redact --no-banner --max-archive-depth 3 --ignore-gitleaks-allow
# Static metadata only: no server, database, credentials or external requests.
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
  --mount "type=bind,src=$PWD/scripts/distribution_audit.py,dst=/audit.py,readonly" \
  --entrypoint /app/.venv/bin/python "$image" /audit.py installed
printf 'Source and container checks passed for %s. Publication remains separately authorized.\n' "$(git rev-parse HEAD)"
