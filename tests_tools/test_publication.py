import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location('publication', Path(__file__).resolve().parents[1] / 'scripts/publish_container.py')
publication = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publication)
REVISION = 'a' * 40
IMAGE = 'sha256:' + 'b' * 64


def test_test_is_a_moving_channel():
    plan = publication.publication_plan(REVISION, IMAGE, 'test')
    assert plan['targets'] == ['ghcr.io/hyperme-sh/turn/runtime:test']


@pytest.mark.parametrize('version', ['0.1.0', 'v0.1.1', '0.1.2-rc.1'])
def test_release_versions_do_not_move_test(version):
    plan = publication.publication_plan(REVISION, IMAGE, 'release', version)
    assert plan['targets'] == [publication.REGISTRY_IMAGE + ':' + version.removeprefix('v')]


@pytest.mark.parametrize('channel,version', [('test', '0.1.0'), ('latest', None), ('release', None),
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
        if args[1] == 'push' and change == 'push': raise RuntimeError('push refused')
    plan = publication.publication_plan(REVISION, IMAGE, 'test')
    if change:
        with pytest.raises((ValueError, RuntimeError)): publication.publish(plan, run)
    else: publication.publish(plan, run)
    if change in ('id', 'revision'):
        assert len(calls) == 1
    else:
        assert calls[1] == ['docker', 'tag', IMAGE, plan['targets'][0]]
        assert calls[-1] == ['docker', 'image', 'rm', plan['targets'][0]]



def test_only_main_test_workflow_can_publish():
    root = Path(__file__).resolve().parents[1]
    for path in (root / '.github/workflows').glob('*.yml'):
        if path.name != 'ghcr-test.yml':
            assert 'packages: write' not in path.read_text()
            assert 'scripts/publish_container.py' not in path.read_text()
    template = (root / '.github/workflows/templates/ghcr.yml.template').read_text()
    assert 'github.event.repository.private && fromJSON(' in template
    assert "|| 'ubuntu-24.04'" in template
    assert "Spanopticon" not in template
    assert template.split('\non:\n', 1)[1].split('\npermissions:', 1)[0] == '  push:\n    branches: [main]'
    assert '--channel release' not in template
    assert template.index('bash scripts/check-distribution.sh') < template.index('docker login')
    assert 'upload-artifact' not in template

    workflow = (root / '.github/workflows/ghcr-test.yml').read_text()
    assert workflow.split('\non:\n', 1)[1].split('\npermissions:', 1)[0] == '  push:\n    branches: [main]'
    assert "github.ref == 'refs/heads/main'" in workflow
    assert '--channel test --publish' in workflow
    assert '--channel release' not in workflow
    assert 'github.event.repository.private && fromJSON(' in workflow
    assert "|| 'ubuntu-24.04'" in workflow
    assert workflow.index('bash scripts/check-distribution.sh') < workflow.index('docker login')
    assert 'upload-artifact' not in workflow
