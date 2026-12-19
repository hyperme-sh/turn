"""Publish a previously qualified image; authentication is supplied only by CI."""
import argparse
import json
import re
import subprocess

REGISTRY_IMAGE = 'ghcr.io/hyperme-sh/turn/runtime'
NOT_FOUND_PHRASES = (
    'not found',
    'manifest unknown',
    'no such manifest',
)


class RegistryLookupError(RuntimeError):
    """Registry errors other than an absent tag."""


def publication_plan(revision, image_id, channel, version=None, include_latest=False):
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Expected full qualified source revision')
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', image_id):
        raise ValueError('Expected qualified local image ID')
    if channel == 'main' and version is None:
        tags = [f'sha-{revision}']
        if include_latest:
            tags.append('latest')
    elif channel == 'release' and version and re.fullmatch(r'v?0\.1\.[0-9]+(?:-(?:alpha|beta|rc)\.[0-9]+)?', version):
        tags = [version.removeprefix('v')]
    else:
        raise ValueError('Use main channel or an explicitly authorized 0.1 release version')
    return {'image_id': image_id, 'revision': revision,
            'targets': [REGISTRY_IMAGE + ':' + tag for tag in tags]}


def _registry_output(result):
    return f'{result.stderr or ""}{result.stdout or ""}'


def registry_tag_absent(ref, run=subprocess.run):
    result = run(['docker', 'buildx', 'imagetools', 'inspect', ref],
                 capture_output=True, text=True)
    if result.returncode == 0:
        return False
    combined = _registry_output(result).lower()
    if any(phrase in combined for phrase in NOT_FOUND_PHRASES):
        return True
    raise RegistryLookupError(f'Unable to inspect registry tag {ref}: {_registry_output(result).strip()}')


def remote_image_id(ref, run=subprocess.run):
    run(['docker', 'pull', ref], check=True)
    remote = run(['docker', 'image', 'inspect', ref],
                 check=True, capture_output=True, text=True)
    inspected, = json.loads(remote.stdout)
    return inspected['Id']


def preflight_immutable_tag(plan, run=subprocess.run):
    """Verify sha-<revision> before any :latest mutation; returns the immutable target."""
    immutable = next(target for target in plan['targets'] if ':sha-' in target)
    if registry_tag_absent(immutable, run):
        return immutable, False
    remote_id = remote_image_id(immutable, run)
    if remote_id != plan['image_id']:
        raise ValueError('Existing immutable registry tag differs from qualified image')
    return immutable, True


def publish(plan, run=subprocess.run, targets=None):
    result = run(['docker', 'image', 'inspect', plan['image_id']],
                 check=True, capture_output=True, text=True)
    inspected, = json.loads(result.stdout)
    if (inspected['Id'] != plan['image_id'] or
            inspected['Config'].get('Labels', {}).get('org.opencontainers.image.revision') != plan['revision']):
        raise ValueError('Qualified image identity or revision changed')
    digest = None
    for target in targets or plan['targets']:
        try:
            run(['docker', 'tag', plan['image_id'], target], check=True)
            run(['docker', 'push', target], check=True)
            remote_id = remote_image_id(target, run)
            if remote_id != plan['image_id']:
                raise ValueError('Published tag differs from qualified image')
            print(json.dumps({'published': target, 'image_id': remote_id,
                              'revision': plan['revision']}))
            if ':sha-' in target:
                digest = remote_id
        finally:
            run(['docker', 'image', 'rm', target], check=False)
    return digest


def publish_main(revision, image_id, include_latest, run=subprocess.run):
    plan = publication_plan(revision, image_id, 'main')
    _, present = preflight_immutable_tag(plan, run)
    digest = plan['image_id']
    if not present:
        digest = publish(plan, run, [plan['targets'][0]])
    if include_latest:
        latest = REGISTRY_IMAGE + ':latest'
        publish(plan, run, [latest])
    return digest


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--revision', required=True)
    parser.add_argument('--image-id', required=True)
    parser.add_argument('--channel', choices=['main', 'release'], required=True)
    parser.add_argument('--version')
    parser.add_argument('--moving-latest', action='store_true',
                        help='Also publish the moving :latest tag (main channel only)')
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    include_latest = args.moving_latest and args.channel == 'main'
    plan = publication_plan(args.revision, args.image_id, args.channel, args.version,
                            include_latest=include_latest)
    if args.publish:
        if args.channel == 'main':
            digest = publish_main(args.revision, args.image_id, include_latest)
            print(json.dumps({'qualified_digest': digest, 'revision': args.revision}))
        else:
            print(json.dumps(plan, indent=2))
            publish(plan)
    else:
        print(json.dumps(plan, indent=2))