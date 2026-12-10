"""Bounded, offline, development-only task package and return contract.

Environment/code observations are runner-reported, not attestation. Trusted Controller
owns the ledger and clock. Runner never needs GitHub credentials or ledger access.
"""
import base64
import copy
import json
import platform
import re
import sys
import time
import uuid
from .execution import Conflict, Rejected
from .verification import canonical, digest, MAX_ARTIFACT

PACKAGE_VERSION = 'development-fixture/v1'
MAX_WIRE = 2 * MAX_ARTIFACT
BINDINGS = ('task_id','generation','input_sha256','protocol_sha256','dependencies',
            'attempt_id','runner_id','environment_id','nonce')
PROFILE_FIELDS = {'system','machine','python','implementation'}

def _check(condition, reason):
    if not condition:
        raise Rejected(reason)

def _hash(value, length=64):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{%d}' % length, value) is not None

def _profile(value):
    _check(isinstance(value, dict) and set(value) == PROFILE_FIELDS and
           all(isinstance(v,str) and 0 < len(v) <= 128 for v in value.values()),
           'invalid environment profile')
    return digest(canonical(value))

def environment_profile():
    return dict(system=platform.system(), machine=platform.machine(),
                python=platform.python_version(), implementation=platform.python_implementation())

def _bytes(value):
    _check(isinstance(value,str) and len(value) <= 4*((MAX_ARTIFACT+2)//3),
           'invalid or oversized encoded payload')
    try:
        b = base64.b64decode(value, validate=True)
    except (ValueError, TypeError) as exc:
        raise Rejected('invalid base64') from exc
    _check(len(b) <= MAX_ARTIFACT and base64.b64encode(b).decode('ascii') == value,
           'noncanonical or oversized payload')
    return b

def _encode(blob):
    _check(isinstance(blob,bytes) and len(blob) <= MAX_ARTIFACT, 'invalid payload')
    return base64.b64encode(blob).decode('ascii')

def _unique(pairs):
    result = {}
    for k,v in pairs:
        _check(k not in result, 'duplicate JSON key')
        result[k] = v
    return result

def decode_wire(blob):
    _check(isinstance(blob,bytes) and len(blob) <= MAX_WIRE, 'oversized wire')
    try:
        value = json.loads(blob, object_pairs_hook=_unique)
        _check(canonical(value) == blob, 'noncanonical wire')
        return value
    except (ValueError, TypeError, RecursionError) as exc:
        raise Rejected('invalid wire JSON') from exc

def _package(package):
    _check(isinstance(package,dict) and set(package) == {'body','package_sha256'}, 'package schema')
    body = package['body']
    _check(isinstance(body,dict) and set(body) == set(BINDINGS) | {
        'version','mode','deadline','input_b64','code_commit','environment_sha256'},
        'package body schema')
    _check(body['mode']=='development' and body['version']==PACKAGE_VERSION,
           'development fixture only')
    _check(all(isinstance(body[k],str) and 0 < len(body[k]) <= 256
               for k in ('task_id','attempt_id','runner_id','environment_id','nonce')),
           'invalid package identities')
    _check(type(body['generation']) is int and body['generation'] >= 1 and
           type(body['deadline']) is int and body['deadline'] >= 0, 'invalid generation/deadline')
    deps=body['dependencies']
    _check(isinstance(deps,dict) and all(isinstance(k,str) and k and
           type(v) is int and v >= 1 for k,v in deps.items()), 'dependency schema')
    _check(all(_hash(body[k]) for k in ('input_sha256','protocol_sha256','environment_sha256'))
           and _hash(body['code_commit'],40), 'invalid digest')
    _check(package['package_sha256']==digest(canonical(body)), 'package integrity')
    payload=_bytes(body['input_b64'])
    _check(digest(payload)==body['input_sha256'], 'input integrity')
    return body,payload

def run_package(package, *, observed_environment, observed_code_commit):
    """Pure fixture runner: identity function on input. No shell or dynamic code."""
    body,payload=_package(package)
    _check(_profile(observed_environment)==body['environment_sha256'], 'environment mismatch')
    _check(observed_code_commit==body['code_commit'], 'code mismatch')
    manifest={k:copy.deepcopy(body[k]) for k in BINDINGS}
    manifest.update(mode='development',artifact_sha256=digest(payload),
                    package_sha256=package['package_sha256'],code_commit=observed_code_commit,
                    environment_sha256=_profile(observed_environment))
    result=dict(manifest=manifest,artifact_b64=_encode(payload),
                observed_environment=copy.deepcopy(observed_environment))
    return dict(body=result,return_sha256=digest(canonical(result)))

class Transport:
    def __init__(self,ledger,*,clock=time.time):
        self.ledger,self.clock=ledger,clock

    def issue(self,task_id,input_bytes,*,runner_id,environment_id,environment,
              code_commit,lease_seconds=3600,attempt_id=None):
        _check(type(lease_seconds) is int and 1 <= lease_seconds <= 86400, 'invalid lease')
        _check(_hash(code_commit,40), 'invalid code commit')
        encoded=_encode(input_bytes)
        env_hash=_profile(environment)
        l=self.ledger
        rev,state=l.read()
        task=state['tasks'].get(task_id)
        _check(task is not None and digest(input_bytes)==task['input_sha256'], 'input mismatch')
        aid=uuid.uuid4().hex if attempt_id is None else attempt_id
        a=l._new_attempt(state,task_id,aid,runner_id,environment_id,uuid.uuid4().hex,
                         int(self.clock())+lease_seconds)
        body={k:copy.deepcopy(a[k]) for k in BINDINGS}
        body.update(version=PACKAGE_VERSION,mode='development',deadline=a['deadline'],
                    input_b64=encoded,code_commit=code_commit,environment_sha256=env_hash)
        package=dict(body=body,package_sha256=digest(canonical(body)))
        _package(package)
        _check(len(canonical(package))<=MAX_WIRE,'oversized package')
        a['transport']=dict(package_sha256=package['package_sha256'],code_commit=code_commit,
                            environment_sha256=env_hash,package=package)
        state['events'].append(dict(kind='START',task_id=task_id,generation=a['generation'],
                                    attempt_id=aid,package_sha256=package['package_sha256']))
        l.cas(rev,state)
        return copy.deepcopy(package)

    def recover_package(self,task_id,attempt_id):
        _,state=self.ledger.read()
        a=self.ledger._lookup(state,task_id,attempt_id)
        self.ledger._current(state,a)
        _check(a['status']=='RUNNING' and 'transport' in a and
               int(self.clock())<a['deadline'],'no live transport package')
        p=a['transport']['package']
        _package(p)
        _check(p['package_sha256']==a['transport']['package_sha256'],'package binding mismatch')
        return copy.deepcopy(p)

    def intake(self,envelope):
        _check(isinstance(envelope,dict) and set(envelope)=={'body','return_sha256'},'return schema')
        body=envelope['body']
        _check(isinstance(body,dict) and set(body)=={'manifest','artifact_b64','observed_environment'},
               'return body schema')
        _check(envelope['return_sha256']==digest(canonical(body)), 'return integrity')
        m=body['manifest']
        _check(isinstance(m,dict),'manifest schema')
        artifact=_bytes(body['artifact_b64'])
        env_hash=_profile(body['observed_environment'])
        l=self.ledger
        rev,state=l.read()
        a=l._lookup(state,m.get('task_id'),m.get('attempt_id'))
        l._current(state,a)
        _check('transport' in a, 'not a transport attempt')
        meta=a['transport']
        _package(meta['package'])
        _check(meta['package']['package_sha256']==meta['package_sha256'], 'stored package mismatch')
        _check(env_hash==meta['environment_sha256'], 'environment mismatch')
        _check(canonical(m)==canonical(l.manifest_for(a,artifact)), 'return binding mismatch')
        # An already persisted identical return is idempotent even after lease end.
        # A first return is admitted only before the Controller's deadline.
        if a['status']=='RUNNING':
            _check(int(self.clock())<a['deadline'], 'late return')
        observed=dict(observed_environment=copy.deepcopy(body['observed_environment']),
                      return_sha256=envelope['return_sha256'])
        if a['status']=='RUNNING':
            meta['return_observation']=observed
        else:
            _check(meta.get('return_observation')==observed,'return observation mismatch')
        return l._return_candidate(rev,state,a,m,artifact)
