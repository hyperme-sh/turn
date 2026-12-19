"""Publish a previously qualified image; authentication is supplied only by CI."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

REGISTRY_IMAGE = 'ghcr.io/hyperme-sh/turn/runtime'
NOT_FOUND_PHRASES = (
    'not found',
    'manifest unknown',
    'no such manifest',
)


class RegistryLookupError(RuntimeError):
    """Registry errors other than an absent tag."""


def _emit_diagnostic(payload):
    print(json.dumps(payload), file=sys.stderr)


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


def _run_docker(args, run=subprocess.run, *, capture=False):
    if capture:
        return run(args, check=True, capture_output=True, text=True)
    return run(args, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def registry_tag_absent(ref, run=subprocess.run):
    result = run(['docker', 'buildx', 'imagetools', 'inspect', ref],
                 capture_output=True, text=True)
    if result.returncode == 0:
        return False
    combined = _registry_output(result).lower()
    if any(phrase in combined for phrase in NOT_FOUND_PHRASES):
        return True
    raise RegistryLookupError(f'Unable to inspect registry tag {ref}: {_registry_output(result).strip()}')


def registry_manifest_bytes(ref, run=subprocess.run):
    result = run(['docker', 'buildx', 'imagetools', 'inspect', '--raw', ref],
                 capture_output=True, text=False)
    if result.returncode != 0:
        raise RegistryLookupError(f'Unable to read registry manifest for {ref}: {_registry_output(result).strip()}')
    raw = result.stdout
    if isinstance(raw, str):
        raw = raw.encode()
    return raw


def manifest_config_digest_from_raw(raw):
    try:
        manifest = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError('Registry manifest is not valid JSON') from exc
    config = manifest.get('config')
    if not isinstance(config, dict):
        raise ValueError('Registry manifest is missing config.digest')
    digest = config.get('digest')
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', digest or ''):
        raise ValueError('Registry manifest is missing config.digest')
    return digest


def registry_manifest_ref_data(ref, run=subprocess.run):
    raw = registry_manifest_bytes(ref, run)
    return (f'sha256:{hashlib.sha256(raw).hexdigest()}',
            manifest_config_digest_from_raw(raw))


def registry_manifest_digest(ref, run=subprocess.run):
    return registry_manifest_ref_data(ref, run)[0]


def registry_config_digest(ref, run=subprocess.run):
    return registry_manifest_ref_data(ref, run)[1]


def verify_recorded_qualification(revision, recorded_manifest_digest, run=subprocess.run):
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', recorded_manifest_digest):
        raise ValueError('Expected recorded registry manifest digest')
    immutable = f'{REGISTRY_IMAGE}:sha-{revision}'
    if registry_manifest_digest(immutable, run) != recorded_manifest_digest:
        raise ValueError('Recorded manifest digest does not match the immutable registry tag')


def preflight_immutable_tag(plan, run=subprocess.run):
    """Return whether sha-<revision> is already present in the registry."""
    immutable = next(target for target in plan['targets'] if ':sha-' in target)
    return immutable, not registry_tag_absent(immutable, run)


def verify_existing_immutable_tag(immutable_ref, image_id, expected_manifest_digest, run=subprocess.run):
    manifest_digest, config_digest = registry_manifest_ref_data(immutable_ref, run)
    if config_digest == image_id:
        return manifest_digest
    if expected_manifest_digest:
        if not re.fullmatch(r'sha256:[0-9a-f]{64}', expected_manifest_digest):
            raise ValueError('Expected trusted registry manifest digest')
        if manifest_digest != expected_manifest_digest:
            raise ValueError('Existing immutable tag does not match trusted qualification digest')
        return manifest_digest
    raise ValueError('Existing immutable registry tag is not verified by the qualified image or trusted digest')


def promote_moving_latest(immutable_ref, revision, run=subprocess.run):
    latest = REGISTRY_IMAGE + ':latest'
    immutable_manifest = registry_manifest_digest(immutable_ref, run)
    _run_docker(['docker', 'buildx', 'imagetools', 'create', '--prefer-index=false', '--tag',
                 latest, immutable_ref], run)
    if registry_manifest_digest(latest, run) != immutable_manifest:
        raise ValueError('Latest tag manifest differs from the immutable registry tag')
    _emit_diagnostic({'promoted_latest': latest, 'from': immutable_ref,
                      'manifest_digest': immutable_manifest, 'revision': revision})


def publish(plan, run=subprocess.run, targets=None):
    result = run(['docker', 'image', 'inspect', plan['image_id']],
                 check=True, capture_output=True, text=True)
    inspected, = json.loads(result.stdout)
    if (inspected['Id'] != plan['image_id'] or
            inspected['Config'].get('Labels', {}).get('org.opencontainers.image.revision') != plan['revision']):
        raise ValueError('Qualified image identity or revision changed')
    manifest_digest = None
    for target in targets or plan['targets']:
        try:
            _run_docker(['docker', 'tag', plan['image_id'], target], run)
            _run_docker(['docker', 'push', target], run)
            observed_manifest, config_digest = registry_manifest_ref_data(target, run)
            if config_digest != plan['image_id']:
                raise ValueError('Published tag differs from qualified image')
            _emit_diagnostic({'published': target, 'config_digest': config_digest,
                              'manifest_digest': observed_manifest, 'revision': plan['revision']})
            if ':sha-' in target:
                manifest_digest = observed_manifest
        finally:
            run(['docker', 'image', 'rm', target], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return manifest_digest


def publish_main(revision, image_id, include_latest, expected_manifest_digest=None, run=subprocess.run):
    plan = publication_plan(revision, image_id, 'main')
    immutable, present = preflight_immutable_tag(plan, run)
    published_tags = [f'sha-{revision}']
    if present:
        digest = verify_existing_immutable_tag(immutable, image_id, expected_manifest_digest, run)
        _emit_diagnostic({'reused_immutable': immutable, 'manifest_digest': digest, 'revision': revision,
                          'trusted_digest': expected_manifest_digest})
    else:
        digest = publish(plan, run, [immutable])
    if include_latest:
        promote_moving_latest(immutable, revision, run)
        published_tags.append('latest')
    return {'manifest_digest': digest, 'published_tags': published_tags, 'revision': revision}


def cli(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--revision', required=True)
    parser.add_argument('--image-id', required=True)
    parser.add_argument('--channel', choices=['main', 'release'], required=True)
    parser.add_argument('--version')
    parser.add_argument('--moving-latest', action='store_true',
                        help='Also publish the moving :latest tag (main channel only)')
    parser.add_argument('--expected-digest',
                        help='Trusted immutable-tag manifest digest from a verified qualification record')
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args(argv)
    include_latest = args.moving_latest and args.channel == 'main'
    expected_digest = args.expected_digest or os.environ.get('EXPECTED_MANIFEST_DIGEST')
    plan = publication_plan(args.revision, args.image_id, args.channel, args.version,
                            include_latest=include_latest)
    if args.publish:
        if args.channel == 'main':
            print(json.dumps(publish_main(args.revision, args.image_id, include_latest,
                                         expected_manifest_digest=expected_digest)))
        else:
            print(json.dumps(plan, indent=2), file=sys.stderr)
            publish(plan)
    else:
        print(json.dumps(plan, indent=2))


if __name__ == '__main__':
    cli()