import importlib.util
import json
from pathlib import Path
import re
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location('publication', Path(__file__).resolve().parents[1] / 'scripts/publish_container.py')
publication = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publication)
WORKFLOWS = Path(__file__).resolve().parents[1] / '.github/workflows'
REVISION = 'a' * 40
IMAGE = 'sha256:' + 'b' * 64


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
            return SimpleNamespace(stdout=json.dumps([{'Id': IMAGE if change != 'id' and not (change == 'remote' and args[-1] != IMAGE) else 'wrong',
                'Config': {'Labels': {'org.opencontainers.image.revision': REVISION if change != 'revision' else 'wrong'}}}]))
        if args[1:3] == ['buildx', 'imagetools']:
            return SimpleNamespace(returncode=1, stdout='', stderr='ERROR: ref: not found')
        if args[1] == 'push' and change == 'push': raise RuntimeError('push refused')
        return SimpleNamespace(stdout='', returncode=0)
    plan = publication.publication_plan(REVISION, IMAGE, 'main')
    if change:
        with pytest.raises((ValueError, RuntimeError, publication.RegistryLookupError)): publication.publish(plan, run)
    else: publication.publish(plan, run)
    if change in ('id', 'revision'):
        assert len(calls) == 1
    else:
        assert calls[1] == ['docker', 'tag', IMAGE, plan['targets'][0]]
        assert calls[-1] == ['docker', 'image', 'rm', plan['targets'][0]]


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
        if args[1:3] == ['buildx', 'imagetools']:
            return SimpleNamespace(returncode=0, stdout='ok', stderr='')
        if args[1:3] == ['image', 'inspect']:
            return SimpleNamespace(stdout=json.dumps([{'Id': IMAGE}]))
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
    assert ':test' not in template
    assert template.index('bash scripts/check-distribution.sh') < template.index('docker login')
    assert 'upload-artifact' not in template

    workflow = (WORKFLOWS / 'ghcr-test.yml').read_text()
    assert workflow.split('\non:\n', 1)[1].split('\npermissions:', 1)[0] == '  push:\n    branches: [main]'
    assert "github.ref == 'refs/heads/main'" in workflow
    assert '--channel main' in workflow
    assert '--channel release' not in workflow
    assert ':runtime:test' not in workflow
    assert '--moving-latest' in workflow
    assert 'runs-on: ubuntu-24.04' in workflow
    assert workflow.index('bash scripts/check-distribution.sh') < workflow.index('docker login')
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