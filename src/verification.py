"""Trusted deterministic development fixture verifier, independent of runner claims."""
import base64
import hashlib
import json

VERSION = 'fixture-sha256/v1'
MAX_ARTIFACT = 1024 * 1024

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def verify(evidence, attempt):
    """Derive a receipt from stored bytes and immutable attempt bindings."""
    manifest = evidence['manifest']
    verdict, reason = 'REJECT', 'binding mismatch'
    expected = {k: attempt[k] for k in (
        'task_id', 'generation', 'input_sha256', 'protocol_sha256',
        'dependencies', 'attempt_id', 'runner_id', 'environment_id', 'nonce')}
    expected['mode'] = 'development'
    if 'transport' in attempt:
        expected.update({k: attempt['transport'][k] for k in
                         ('package_sha256', 'code_commit', 'environment_sha256')})
    try:
        artifact = base64.b64decode(evidence['artifact_b64'], validate=True)
        if set(manifest) == set(expected) | {'artifact_sha256'} and all(
                canonical(manifest[k]) == canonical(v) for k, v in expected.items()):
            if len(artifact) > MAX_ARTIFACT or digest(artifact) != manifest['artifact_sha256']:
                reason = 'artifact integrity'
            elif 'transport' in attempt and not _transport_valid(evidence, attempt):
                reason = 'transport observation mismatch'
            elif digest(artifact) != attempt['input_sha256']:
                reason = 'fixture oracle fail'
            else:
                verdict, reason = 'ACCEPT', 'fixture oracle pass'
    except (KeyError, TypeError, ValueError):
        verdict, reason = 'REJECT', 'malformed artifact'
    return dict(evidence_sha256=digest(canonical(evidence)), verifier_version=VERSION,
                verdict=verdict, reason=reason)

def _transport_valid(evidence, attempt):
    meta = attempt['transport']
    observation = meta.get('return_observation')
    if not isinstance(observation, dict) or set(observation) != {'observed_environment','return_sha256'}:
        return False
    env = observation['observed_environment']
    envelope_body = dict(manifest=evidence['manifest'], artifact_b64=evidence['artifact_b64'],
                         observed_environment=env)
    return (digest(canonical(env)) == meta['environment_sha256'] and
            digest(canonical(envelope_body)) == observation['return_sha256'] and
            digest(canonical(meta['package']['body'])) == meta['package_sha256'])
