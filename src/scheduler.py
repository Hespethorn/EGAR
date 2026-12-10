"""Deterministic, bounded development scheduler; no formal or external execution."""
import copy
import time
import uuid
from .execution import active, Conflict, Rejected

class Scheduler:
    def __init__(self, ledger, runner, *, runner_id='fixture-runner',
                 environment_id='local-fixture', lease_seconds=60, clock=time.time,
                 return_retries=3):
        if type(lease_seconds) is not int or lease_seconds < 1:
            raise ValueError('invalid lease')
        if type(return_retries) is not int or not 1 <= return_retries <= 100:
            raise ValueError('invalid return retries')
        self.return_retries = return_retries
        self.ledger, self.runner = ledger, runner
        self.runner_id, self.environment_id = runner_id, environment_id
        self.lease_seconds, self.clock = lease_seconds, clock

    def step(self):
        l = self.ledger
        rev, state = l.read()
        now = int(self.clock())
        # Prioritize durable returns, then expire abandoned claims, then dispatch.
        for a in sorted(state['attempts'].values(), key=lambda a: (a['task_id'], a['attempt_id'])):
            if not active(a):
                continue
            tid, aid = a['task_id'], a['attempt_id']
            if a['status'] == 'RETURNED':
                receipt = l.verify_returned(tid, aid)
                l.accept_receipt(tid, aid, receipt)
                return 'VERIFIED' if receipt['verdict'] == 'ACCEPT' else 'REJECTED_EVIDENCE'
            if now >= a['deadline']:
                l.fail_attempt(tid, aid, 'lease expired', expired=True, now=now)
                return 'EXPIRED'
        for tid, task in sorted(state['tasks'].items()):
            if task['status'] != 'READY':
                continue
            prior = l._attempts(state, tid, task['generation'])
            if (any(active(a) for a in prior) or len(prior) >= task['max_attempts']
                    or any('transport' in a for a in prior)):
                continue
            aid = uuid.uuid4().hex
            a = l._new_attempt(state, tid, aid, self.runner_id, self.environment_id,
                               uuid.uuid4().hex, now + self.lease_seconds)
            state['events'].append(dict(kind='START', task_id=tid, generation=a['generation'], attempt_id=aid))
            l.cas(rev, state)  # dispatch only after winning the claim
            try:
                artifact = self.runner(copy.deepcopy(a))
                if not isinstance(artifact, bytes):
                    raise ValueError('runner must return bytes')
                manifest = l.manifest_for(a, artifact)
            except Exception as exc:
                l.fail_attempt(tid, aid, 'runner failure: ' + type(exc).__name__)
                return 'FAILED'
            try:
                for i in range(self.return_retries):
                    try:
                        l.return_evidence(manifest, artifact)
                        break
                    except Conflict:
                        if i + 1 == self.return_retries:
                            raise
            except Rejected:
                # Do not overwrite a concurrently superseded/expired attempt.
                _, latest = l.read()
                current = l._lookup(latest, tid, aid)
                if current['status'] == 'RUNNING':
                    l.fail_attempt(tid, aid, 'invalid return')
                return 'REJECTED_RETURN'
            return 'RETURNED'
        return 'IDLE'

    def run(self, max_steps=100):
        if type(max_steps) is not int or max_steps < 1:
            raise ValueError('invalid step budget')
        outcomes = []
        for _ in range(max_steps):
            try:
                result = self.step()
            except (Conflict, Rejected):
                # Fresh snapshot next iteration; no stale candidate is published.
                result = 'REVALIDATE'
            outcomes.append(result)
            if result == 'IDLE':
                _, state = self.ledger.read()
                tasks = state['tasks'].values()
                if any(active(a) for a in state['attempts'].values()):
                    reason = 'WAITING'
                elif any(t['status'] == 'STALE' for t in tasks):
                    reason = 'STALE_SPEC_REQUIRED'
                elif any(t['status'] == 'REJECTED' for t in tasks):
                    reason = 'RETRY_EXHAUSTED'
                elif any(t['status'] == 'READY' and any('transport' in a for a in
                         self.ledger._attempts(state, tid, t['generation']))
                         for tid,t in state['tasks'].items()):
                    reason = 'TRANSPORT_REISSUE_REQUIRED'
                elif any(t['status'] == 'READY' for t in tasks):
                    reason = 'READY_RECHECK'
                else:
                    reason = 'IDLE'
                return dict(reason=reason, outcomes=outcomes)
        return dict(reason='STEP_BUDGET', outcomes=outcomes)
