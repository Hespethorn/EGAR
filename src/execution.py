"""Development-only Task/Attempt transitions. Ledger CAS is the publication boundary."""
import base64
import copy
from .verification import canonical, digest, verify, MAX_ARTIFACT

class Conflict(Exception): pass
class Rejected(Exception): pass

def attempt_key(task_id, attempt_id):
    return digest(canonical([task_id, attempt_id]))

def active(a):
    return a['status'] == 'RUNNING' or (a['status'] == 'RETURNED' and
        a['receipt'] is None and a.get('closed_reason') is None)

class Execution:
    @staticmethod
    def _attempts(state, task_id, generation):
        return [a for a in state['attempts'].values()
                if a['task_id'] == task_id and a['generation'] == generation]

    @staticmethod
    def _retire(state, task_id):
        for a in state['attempts'].values():
            if a['task_id'] == task_id and active(a):
                if a['status'] == 'RUNNING':
                    a['status'] = 'EXPIRED'
                a['closed_reason'] = 'STALE'

    @staticmethod
    def _current(state, a):
        task = state['tasks'].get(a['task_id'])
        if not task or any(canonical(task[k]) != canonical(a[k]) for k in
                ('generation', 'input_sha256', 'protocol_sha256', 'dependencies')):
            raise Rejected('stale or misbound attempt')
        if task['status'] not in ('READY', 'VERIFIED', 'REJECTED'):
            raise Rejected('task not eligible')
        for dep, gen in a['dependencies'].items():
            upstream = state['tasks'].get(dep)
            if not upstream or upstream['generation'] != gen or upstream['status'] != 'VERIFIED':
                raise Rejected('dependency no longer valid')
        return task

    def _new_attempt(self, state, task_id, attempt_id, runner_id, environment_id, nonce, deadline):
        if not all(isinstance(x, str) and x for x in
                   (task_id, attempt_id, runner_id, environment_id, nonce)):
            raise Rejected('invalid attempt identity')
        if type(deadline) is not int or deadline < 0:
            raise Rejected('invalid deadline')
        task = state['tasks'].get(task_id)
        if not task or task['status'] != 'READY':
            raise Rejected('task not ready')
        key = attempt_key(task_id, attempt_id)
        if key in state['attempts']:
            raise Rejected('attempt identity reuse')
        prior = self._attempts(state, task_id, task['generation'])
        if any(active(a) for a in prior) or len(prior) >= task['max_attempts']:
            raise Rejected('active attempt or retry budget exhausted')
        a = {k: copy.deepcopy(task[k]) for k in
             ('generation', 'input_sha256', 'protocol_sha256', 'dependencies')}
        a.update(task_id=task_id, attempt_id=attempt_id, runner_id=runner_id,
                 environment_id=environment_id, nonce=nonce, deadline=deadline,
                 status='RUNNING', evidence=None, receipt=None, closed_reason=None)
        self._current(state, a)
        state['attempts'][key] = a
        return a

    def start_attempt(self, task_id, attempt_id, runner_id, environment_id, nonce, deadline):
        rev, state = self.read()
        a = self._new_attempt(state, task_id, attempt_id, runner_id, environment_id, nonce, deadline)
        state['events'].append(dict(kind='START', task_id=task_id, generation=a['generation'],
                                    attempt_id=attempt_id))
        return self.cas(rev, state)

    @staticmethod
    def manifest_for(a, artifact):
        m = {k: copy.deepcopy(a[k]) for k in (
            'task_id', 'generation', 'input_sha256', 'protocol_sha256',
            'dependencies', 'attempt_id', 'runner_id', 'environment_id', 'nonce')}
        if 'transport' in a:
            m.update(package_sha256=a['transport']['package_sha256'],
                     code_commit=a['transport']['code_commit'],
                     environment_sha256=a['transport']['environment_sha256'])
        return dict(m, mode='development', artifact_sha256=digest(artifact))

    @staticmethod
    def _record(state, a, manifest, artifact):
        if not isinstance(artifact, bytes) or len(artifact) > MAX_ARTIFACT:
            raise Rejected('missing or oversized artifact')
        if not isinstance(manifest, dict) or canonical(manifest) != canonical(Execution.manifest_for(a, artifact)):
            raise Rejected('manifest mismatch')
        evidence = dict(manifest=copy.deepcopy(manifest),
                        artifact_b64=base64.b64encode(artifact).decode('ascii'))
        eid = digest(canonical(evidence))
        state['evidence'][eid] = evidence
        a.update(status='RETURNED', evidence=eid)
        return eid

    @staticmethod
    def _lookup(state, task_id, attempt_id):
        if not isinstance(task_id, str) or not isinstance(attempt_id, str):
            raise Rejected('invalid attempt identity')
        a = state['attempts'].get(attempt_key(task_id, attempt_id))
        if not a:
            raise Rejected('unknown attempt')
        return a

    def return_evidence(self, manifest, artifact):
        if not isinstance(manifest, dict):
            raise Rejected('schema')
        rev, state = self.read()
        a = self._lookup(state, manifest.get('task_id'), manifest.get('attempt_id'))
        if 'transport' in a:
            raise Rejected('transport intake required')
        return self._return_candidate(rev, state, a, manifest, artifact)

    def _return_candidate(self, rev, state, a, manifest, artifact):
        self._current(state, a)
        if a['closed_reason'] is not None:
            raise Rejected('closed attempt')
        if a['status'] == 'RETURNED':
            if not isinstance(artifact, bytes):
                raise Rejected('missing artifact')
            evidence = state['evidence'][a['evidence']]
            if (canonical(evidence['manifest']) == canonical(manifest) and
                    evidence['artifact_b64'] == base64.b64encode(artifact).decode('ascii')):
                return rev
            raise Rejected('attempt return identity reuse')
        if a['status'] != 'RUNNING':
            raise Rejected('attempt not running')
        eid = self._record(state, a, manifest, artifact)
        state['events'].append(dict(kind='RETURN', task_id=a['task_id'], generation=a['generation'],
                                    attempt_id=a['attempt_id'], evidence=eid))
        return self.cas(rev, state)

    @staticmethod
    def _receipt(state, a):
        if a['status'] != 'RETURNED' or a['closed_reason'] is not None:
            raise Rejected('attempt not returned or closed')
        evidence = state['evidence'].get(a['evidence'])
        if evidence is None or digest(canonical(evidence)) != a['evidence']:
            raise Rejected('missing or corrupt stored evidence')
        return verify(evidence, a)

    def verify_returned(self, task_id, attempt_id):
        _, state = self.read()
        a = self._lookup(state, task_id, attempt_id)
        self._current(state, a)
        return self._receipt(state, a)

    def _exhaust(self, state, task, a):
        prior = self._attempts(state, a['task_id'], a['generation'])
        if task['status'] == 'READY' and len(prior) >= task['max_attempts'] and not any(active(x) for x in prior):
            task['status'] = 'REJECTED'
            state['events'].append(dict(kind='RETRY_EXHAUSTED', task_id=a['task_id'],
                                        generation=a['generation']))

    def _accept(self, state, task, a, receipt):
        actual = self._receipt(state, a)
        if not isinstance(receipt, dict) or canonical(receipt) != canonical(actual):
            raise Rejected('untrusted or stale receipt')
        rid = digest(canonical(actual))
        state['receipts'][rid] = actual
        a['receipt'] = rid
        accepted = actual['verdict'] == 'ACCEPT'
        if accepted:
            if task['status'] != 'READY':
                raise Rejected('task already verified')
            task.update(status='VERIFIED', evidence=a['evidence'], receipt=rid)
        state['events'].append(dict(kind='VERIFY' if accepted else 'REJECT_EVIDENCE',
            task_id=a['task_id'], generation=a['generation'], attempt_id=a['attempt_id'],
            evidence=a['evidence'], receipt=rid))
        self._exhaust(state, task, a)

    def accept_receipt(self, task_id, attempt_id, receipt):
        rev, state = self.read()
        a = self._lookup(state, task_id, attempt_id)
        task = self._current(state, a)
        if a['receipt'] is not None:
            if (isinstance(receipt, dict) and digest(canonical(receipt)) == a['receipt']
                    and canonical(state['receipts'].get(a['receipt'])) == canonical(receipt)
                    and canonical(self._receipt(state, a)) == canonical(receipt)):
                return rev
            raise Rejected('receipt identity reuse')
        self._accept(state, task, a, receipt)
        return self.cas(rev, state)

    def fail_attempt(self, task_id, attempt_id, reason, *, expired=False, now=None):
        if not isinstance(reason, str) or not reason:
            raise Rejected('invalid failure reason')
        rev, state = self.read()
        a = self._lookup(state, task_id, attempt_id)
        task = self._current(state, a)
        if a['status'] != 'RUNNING':
            raise Rejected('attempt not running')
        if expired and (type(now) is not int or now < a['deadline']):
            raise Rejected('lease not expired')
        a.update(status='EXPIRED' if expired else 'FAILED', closed_reason=reason)
        state['events'].append(dict(kind=a['status'], task_id=task_id, generation=a['generation'],
                                    attempt_id=attempt_id, reason=reason))
        self._exhaust(state, task, a)
        return self.cas(rev, state)

    def submit(self, manifest, artifact):
        """Compatibility fixture path: atomic start/return/verify; never trusts runner verdict."""
        fields = {'task_id','generation','input_sha256','protocol_sha256','artifact_sha256','mode','attempt_id'}
        if (not isinstance(manifest, dict) or set(manifest) not in (fields, fields | {'dependencies'})
                or type(manifest['generation']) is not int or manifest['mode'] != 'development'
                or not isinstance(artifact, bytes) or len(artifact) > MAX_ARTIFACT):
            raise Rejected('development fixture schema')
        rev, state = self.read()
        tid, aid = manifest['task_id'], manifest['attempt_id']
        if not all(isinstance(x, str) and x for x in (tid, aid)):
            raise Rejected('invalid identity')
        task = state['tasks'].get(tid)
        if not task or task['status'] not in ('READY', 'VERIFIED'):
            raise Rejected('task not eligible')
        expected = dict(task_id=tid, attempt_id=aid, mode='development', artifact_sha256=digest(artifact),
                        **{k: task[k] for k in ('generation','input_sha256','protocol_sha256','dependencies')})
        supplied = dict(manifest)
        supplied.setdefault('dependencies', {})
        if canonical(expected) != canonical(supplied) or digest(artifact) != task['input_sha256']:
            raise Rejected('fixture binding or oracle fail')
        key = attempt_key(tid, aid)
        if key in state['attempts']:
            a = state['attempts'][key]
            self._current(state, a)
            if (a['runner_id'] == 'legacy-fixture' and a['receipt'] and
                task['evidence'] == a['evidence'] and
                canonical(self.manifest_for(a, artifact)) == canonical(state['evidence'][a['evidence']]['manifest'])):
                return rev
            raise Rejected('attempt identity reuse')
        a = self._new_attempt(state, tid, aid, 'legacy-fixture', 'local-fixture', aid, 0)
        self._record(state, a, self.manifest_for(a, artifact), artifact)
        self._accept(state, task, a, self._receipt(state, a))
        return self.cas(rev, state)
