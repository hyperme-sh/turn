import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location('publication', Path(__file__).resolve().parents[1] / 'scripts/publish_container.py')
publication = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publication)
WORKFLOWS = Path(__file__).resolve().parents[1] / '.github/workflows'
REVISION = 'a' * 40
IMAGE = 'sha256:' + 'b' * 64
MANIFEST_BYTES = b'{"schemaVersion":2,"config":{"digest":"sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}}'
MANIFEST_DIGEST = 'sha256:' + hashlib.sha256(MANIFEST_BYTES).hexdigest()


def imagetools_result(args, *, raw=MANIFEST_BYTES, missing=False):
    if args[1:3] != ['buildx', 'imagetools'] or 'create' in args:
        return None
    if missing:
        return SimpleNamespace(returncode=1, stdout='', stderr='ERROR: ref: not found')
    if '--raw' in args:
        return SimpleNamespace(returncode=0, stdout=raw, stderr='')
    return SimpleNamespace(returncode=0, stdout='', stderr='')


def test_manifest_config_digest_from_raw_manifest_json():
    assert publication.manifest_config_digest_from_raw(MANIFEST_BYTES) == IMAGE
    with pytest.raises(ValueError, match='valid JSON'):
        publication.manifest_config_digest_from_raw(b'not-json')
    with pytest.raises(ValueError, match='config.digest'):
        publication.manifest_config_digest_from_raw(b'{"schemaVersion":2}')


def test_main_channel_publishes_immutable_sha_tag():
    plan = publication.publication_plan(REVISION, IMAGE, 'main')
    assert plan['targets'] == [f'ghcr.io/hyperme-sh/turn/runtime:sha-{REVISION}']


def test_main_channel_can_include_latest():
    plan = publication.publication_plan(REVISION, IMAGE, 'main', include_latest=True)
    assert plan['targets'] == [
        f'ghcr.io/hyperme-sh/turn/runtime:sha-{REVISION}',
        'ghcr.io/hyperme-sh/turn/runtime:latest',
    ]


@pytest.mark.parametrize('version', ['0.1.0', 'v0.1.1', '0.1.2-rc.1'])
def test_release_versions_use_explicit_versions(version):
    plan = publication.publication_plan(REVISION, IMAGE, 'release', version)
    assert plan['targets'] == [publication.REGISTRY_IMAGE + ':' + version.removeprefix('v')]


@pytest.mark.parametrize('channel,version', [('main', '0.1.0'), ('test', None), ('release', None),
    ('release', '0.24.0'), ('release', '../escape'), ('release', '$(command)'), ('release', 'main')])
def test_unsafe_or_unauthorized_tag_forms_fail(channel, version):
    with pytest.raises(ValueError): publication.publication_plan(REVISION, IMAGE, channel, version)


@pytest.mark.parametrize('change', [None, 'id', 'revision', 'push', 'remote'])
def test_publish_checks_identity_and_cleans_local_tag(change):
    calls = []
    def run(args, **kwargs):
        calls.append(args)
        if args[1:3] == ['image', 'inspect']:
            return SimpleNamespace(stdout=json.dumps([{'Id': IMAGE if change != 'id' else 'wrong',
                'Config': {'Labels': {'org.opencontainers.image.revision': REVISION if change != 'revision' else 'wrong'}}}]))
        imagetools = imagetools_result(args)
        if imagetools is not None:
            if change == 'remote' and '--raw' in args:
                wrong = json.dumps({'schemaVersion': 2, 'config': {'digest': 'sha256:' + 'c' * 64}}).encode()
                return SimpleNamespace(returncode=0, stdout=wrong, stderr='')
            return imagetools
        if args[1] == 'push' and change == 'push':
            raise RuntimeError('push refused')
        return SimpleNamespace(stdout='', returncode=0)
    plan = publication.publication_plan(REVISION, IMAGE, 'main')
    if change:
        with pytest.raises((ValueError, RuntimeError, publication.RegistryLookupError)):
            publication.publish(plan, run)
    else:
        digest = publication.publish(plan, run)
        assert digest == MANIFEST_DIGEST
        assert digest != IMAGE
    if change in ('id', 'revision'):
        assert len(calls) == 1
    elif change not in ('push', 'remote'):
        assert calls[1] == ['docker', 'tag', IMAGE, plan['targets'][0]]
        assert calls[-1][:3] == ['docker', 'image', 'rm']


def test_publish_main_returns_registry_manifest_digest():
    absent_checks = iter([True])

    def run(args, **kwargs):
        if args[1:3] == ['image', 'inspect']:
            return SimpleNamespace(stdout=json.dumps([{'Id': IMAGE,
                'Config': {'Labels': {'org.opencontainers.image.revision': REVISION}}}]))
        imagetools = imagetools_result(args)
        if imagetools is not None:
            if '--raw' not in args and '--format' not in args:
                imagetools = imagetools_result(args, missing=next(absent_checks, False))
            return imagetools
        return SimpleNamespace(stdout='', returncode=0)

    result = publication.publish_main(REVISION, IMAGE, include_latest=False, run=run)
    assert result['manifest_digest'] == MANIFEST_DIGEST
    assert result['manifest_digest'] != IMAGE
    assert result['published_tags'] == [f'sha-{REVISION}']


def test_publish_writes_diagnostics_to_stderr(capsys):
    plan = publication.publication_plan(REVISION, IMAGE, 'main')

    def run(args, **kwargs):
        if args[1:3] == ['image', 'inspect']:
            return SimpleNamespace(stdout=json.dumps([{'Id': IMAGE,
                'Config': {'Labels': {'org.opencontainers.image.revision': REVISION}}}]))
        imagetools = imagetools_result(args)
        if imagetools is not None:
            return imagetools
        return SimpleNamespace(stdout='', returncode=0)

    publication.publish(plan, run)
    captured = capsys.readouterr()
    assert captured.out == ''
    assert 'manifest_digest' in captured.err


def test_cli_main_publish_stdout_is_single_json_line(monkeypatch):
    from io import StringIO
    stream = StringIO()
    monkeypatch.setattr(publication, 'publish_main', lambda *args, **kwargs: {
        'manifest_digest': MANIFEST_DIGEST,
        'published_tags': [f'sha-{REVISION}'],
        'revision': REVISION,
    })
    monkeypatch.setattr(publication.sys, 'stdout', stream)
    publication.cli(['--revision', REVISION, '--image-id', IMAGE, '--channel', 'main', '--publish'])
    lines = [line for line in stream.getvalue().splitlines() if line.strip()]
    assert len(lines) == 1
    body = json.loads(lines[0])
    assert body['manifest_digest'] == MANIFEST_DIGEST
    assert body['published_tags'] == [f'sha-{REVISION}']
    assert body['manifest_digest'] != IMAGE


def test_run_docker_does_not_merge_stderr_into_process_stdout():
    observed = []
    def run(args, **kwargs):
        observed.append(kwargs)
        return SimpleNamespace(returncode=0)
    publication._run_docker(['docker', 'push', 'example:tag'], run)
    assert observed[0]['stdout'] is subprocess.DEVNULL
    assert observed[0]['stderr'] is subprocess.DEVNULL


def test_verify_recorded_qualification_matches_registry_manifest_only():
    def run(args, **kwargs):
        imagetools = imagetools_result(args)
        if imagetools is not None:
            return imagetools
        return SimpleNamespace(stdout='', returncode=0)

    publication.verify_recorded_qualification(REVISION, MANIFEST_DIGEST, run=run)
    with pytest.raises(ValueError, match='manifest digest'):
        publication.verify_recorded_qualification(REVISION, IMAGE, run=run)


def test_publish_main_reuses_existing_immutable_when_local_rebuild_differs():
    different_local = 'sha256:' + 'd' * 64
    created_latest = []

    def run(args, **kwargs):
        imagetools = imagetools_result(args)
        if imagetools is not None:
            return imagetools
        if args[1:4] == ['buildx', 'imagetools', 'create']:
            created_latest.append(args)
            return SimpleNamespace(returncode=0, stdout='', stderr='')
        return SimpleNamespace(stdout='', returncode=0)

    result = publication.publish_main(
        REVISION, different_local, include_latest=True,
        expected_manifest_digest=MANIFEST_DIGEST, run=run)
    assert result['manifest_digest'] == MANIFEST_DIGEST
    assert result['published_tags'] == [f'sha-{REVISION}', 'latest']
    assert created_latest == [['docker', 'buildx', 'imagetools', 'create', '--prefer-index=false', '--tag',
                               'ghcr.io/hyperme-sh/turn/runtime:latest',
                               f'ghcr.io/hyperme-sh/turn/runtime:sha-{REVISION}']]


def test_unverified_existing_immutable_tag_is_rejected():
    different_local = 'sha256:' + 'd' * 64

    def run(args, **kwargs):
        return imagetools_result(args) or SimpleNamespace(stdout='', returncode=0)

    with pytest.raises(ValueError, match='not verified'):
        publication.publish_main(REVISION, different_local, include_latest=False, run=run)


def test_existing_immutable_tag_matches_local_config_without_expected_digest():
    def run(args, **kwargs):
        if args[1:3] == ['image', 'inspect']:
            return SimpleNamespace(stdout=json.dumps([{'Id': IMAGE,
                'Config': {'Labels': {'org.opencontainers.image.revision': REVISION}}}]))
        return imagetools_result(args) or SimpleNamespace(stdout='', returncode=0)

    result = publication.publish_main(REVISION, IMAGE, include_latest=False, run=run)
    assert result['manifest_digest'] == MANIFEST_DIGEST


def test_registry_absent_errors_fail_closed():
    def run(args, **kwargs):
        return SimpleNamespace(returncode=1, stdout='', stderr='unauthorized')
    with pytest.raises(publication.RegistryLookupError):
        publication.registry_tag_absent('ghcr.io/example:sha-abc', run)


def test_preflight_accepts_existing_immutable_tag():
    target = f'ghcr.io/hyperme-sh/turn/runtime:sha-{REVISION}'
    plan = publication.publication_plan(REVISION, IMAGE, 'main')
    calls = []
    def run(args, **kwargs):
        calls.append(args)
        imagetools = imagetools_result(args)
        if imagetools is not None:
            return imagetools
        return SimpleNamespace(stdout='', returncode=0)
    _, present = publication.preflight_immutable_tag(plan, run)
    assert present is True
    assert calls[0][-1] == target


def test_only_designated_workflows_can_publish():
    package_writers = {
        'ghcr-test.yml',
        'publish-azure-runtime.yml',
        'publish-azure-runtime-image.yml',
    }
    for path in WORKFLOWS.glob('*.yml'):
        workflow = path.read_text()
        assert ('packages: write' in workflow) == (path.name in package_writers)
        assert ('scripts/publish_container.py' in workflow) == (path.name == 'ghcr-test.yml')

    template = (WORKFLOWS / 'templates/ghcr.yml.template').read_text()
    assert 'runs-on: ubuntu-24.04' in template
    assert "Spanopticon" not in template
    assert template.split('\non:\n', 1)[1].split('\npermissions:', 1)[0] == '  push:\n    branches: [main]'
    assert '--channel release' not in template
    assert '--channel main' in template
    assert 'GH_TOKEN: ${{ github.token }}' in template
    assert ':test' not in template
    assert template.index('bash scripts/check-distribution.sh') < template.index('docker login')
    assert 'upload-artifact' not in template

    workflow = (WORKFLOWS / 'ghcr-test.yml').read_text()
    assert workflow.split('\non:\n', 1)[1].split('\npermissions:', 1)[0] == '  push:\n    branches: [main]'
    assert 'attestations: read' in workflow
    assert 'gh attestation verify' in workflow
    assert workflow.index('gh attestation verify') < workflow.index('--expected-digest')
    assert "github.ref == 'refs/heads/main'" in workflow
    assert '--channel main' in workflow
    assert '--channel release' not in workflow
    assert ':runtime:test' not in workflow
    assert '--moving-latest' in workflow
    assert 'runs-on: ubuntu-24.04' in workflow
    assert workflow.index('bash scripts/check-distribution.sh') < workflow.index('docker login')
    assert '2>"$DOCKER_CONFIG/publish.log" | jq -er \'.manifest_digest\'' in workflow
    assert 'upload-artifact' not in workflow


def test_production_publishers_are_owner_local_and_main_only():
    caller = (WORKFLOWS / 'publish-azure-runtime.yml').read_text()
    publisher = (WORKFLOWS / 'publish-azure-runtime-image.yml').read_text()

    assert '  workflow_dispatch:' in caller
    assert '  workflow_call:' in publisher
    assert '    environment: acr-runtime-release' in publisher
    assert "github.event_name == 'workflow_dispatch'" in publisher
    assert '.github/workflows/publish-azure-runtime.yml@refs/heads/main' in publisher
    for workflow in (caller, publisher):
        assert "github.ref == 'refs/heads/main'" in workflow
    assert re.findall(r'uses: ([^\n]*\.github/workflows/[^\n]+)', caller + publisher) == [
        './.github/workflows/publish-azure-runtime-image.yml'
    ]
    signing_and_verification, publish = caller.split('\n  publish:\n')
    assert 'packages: write' not in signing_and_verification
    assert 'needs: [sign, verify]' in publish


def test_production_release_uses_retained_main_qualification():
    caller = (WORKFLOWS / 'publish-azure-runtime.yml').read_text()
    qualification = (WORKFLOWS / 'ghcr-test.yml').read_text()

    assert '.head_sha == $sha and .head_branch == "main" and .event == "push"' in caller
    assert '.path == ".github/workflows/ghcr-test.yml" and .conclusion == "success"' in caller
    assert 'actions/runs/$TEST_RUN/jobs?filter=all' in caller
    assert 'unique | select(length == 1)' in caller
    assert 'attest-build-provenance@' in caller
    assert '    needs: [runtime, test-release]' in qualification
    assert '    name: Qualified OCI ${{ needs.runtime.outputs.digest }}' in qualification


def test_production_release_selects_tags_and_verifies_digests():
    publisher = (WORKFLOWS / 'publish-azure-runtime-image.yml').read_text()

    assert 'repository="ghcr.io/hyperme-sh/turn/runtime"' in publisher
    assert 'source="$repository:$VERSION_TAG"' in publisher
    assert 'target="$server/turn:$VERSION_TAG"' in publisher
    assert 'input="$repository:sha-$revision"' in publisher
    assert '"${DIGEST#sha256:}" "$snapshot/manifest.json" | sha256sum --check' in publisher
    assert '[[ "$(manifest_digest "$source")" == "$DIGEST" ]]' in publisher
    assert '[[ "$(manifest_digest "$target")" == "$DIGEST" ]]' in publisher
    assert '@$DIGEST' not in publisher