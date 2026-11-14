#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python=$(uv python find 3.13)
scratch=$(mktemp -d)
image="ghcr.io/hyperme-sh/turn/runtime:preparation-$(git rev-parse HEAD)-$(basename "$scratch" | tr '[:upper:]' '[:lower:]')"
qualified=false
cleanup() {
  if [[ "$qualified" != true || -z "${QUALIFIED_IMAGE_OUTPUT:-}" ]]; then
    docker image rm "$image" >/dev/null 2>&1 || true
  fi
  rm -rf -- "$scratch"
}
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
scan() {
  local status=0
  "$scratch/tool/gitleaks" dir "$1" --config "$PWD/.gitleaks.toml" --redact --no-banner \
    --max-archive-depth 3 --ignore-gitleaks-allow --report-format json --report-path "$scratch/findings.json" || status=$?
  if [[ "$status" == 1 && "$1" == "$scratch/layers" && -s "$scratch/findings.json" ]]; then
    "$python" scripts/classify_source_findings.py "$scratch/findings.json" "$scratch/layers" \
      licenses/sources.json .github/workflows/source-scan-baseline.json
    return
  fi
  if [[ "$status" != 0 && -f "$scratch/findings.json" ]]; then
    "$python" - "$scratch/findings.json" <<'PYSCAN'
import json,sys
for row in json.load(open(sys.argv[1])):
    print(json.dumps({key:row.get(key) for key in ('File','StartLine','RuleID')}))
PYSCAN
  fi
  return "$status"
}
scan "$scratch/source"
"$python" scripts/prepare_sources.py fetch "$scratch/source/licenses/sources.json" --output "$scratch/source/sources"
cp -R "$scratch/source/.github/workflows/source-provenance" "$scratch/source/sources/provenance"
# Build only the archived revision. Neither checkout credentials nor local files enter the context.
docker build --build-arg SOURCE_SHA="$(git rev-parse HEAD)" --tag "$image" "$scratch/source"
docker save --output "$scratch/image.tar" "$image"
"$python" scripts/distribution_audit.py image "$scratch/image.tar" --output "$scratch/layers"
scan "$scratch/layers"
# Static metadata only: no server, database, credentials or external requests.
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
  --mount "type=bind,src=$PWD/scripts/distribution_audit.py,dst=/audit.py,readonly" \
  --mount "type=bind,src=$scratch/source/src,dst=/audit-source,readonly" \
  --entrypoint /app/.venv/bin/python "$image" /audit.py installed /audit-source
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
  --mount "type=bind,src=$PWD/scripts/prepare_sources.py,dst=/sources-audit.py,readonly" \
  --entrypoint /app/.venv/bin/python "$image" -I /sources-audit.py verify /usr/share/doc/turn-service/sources
bash scripts/check-library-replacement.sh "$image"
printf 'Source and container checks passed for %s. Publication remains separately authorized.\n' "$(git rev-parse HEAD)"

# Opt-in handoff only after every qualification step has succeeded.
if [[ -n "${QUALIFIED_IMAGE_OUTPUT:-}" ]]; then
  "$python" - "$image" "$(git rev-parse HEAD)" "$QUALIFIED_IMAGE_OUTPUT" <<'PYTHON'
import json, subprocess, sys
from pathlib import Path
image, revision, output = sys.argv[1:]
image_id = subprocess.check_output(['docker', 'image', 'inspect', image, '--format', '{{.Id}}'], text=True).strip()
Path(output).write_text(json.dumps({'image': image, 'image_id': image_id, 'revision': revision}) + '\n')
PYTHON
  qualified=true
fi
