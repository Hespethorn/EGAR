import copy
import tempfile
import unittest
from src.ledger import Ledger, Rejected, Conflict, digest
from src.scheduler import Scheduler

class ExecutionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.l = Ledger(tmp.name)
        self.l.git('init', '-q')
        self.l.git('config', 'user.name', 'fixture')
        self.l.git('config', 'user.email', 'fixture@example.invalid')
        self.art = b'expected'
        self.h = digest(self.art)
        self.p = digest(b'protocol')
        self.l.register('t', 1, self.h, self.p, max_attempts=2)

    def start(self, aid='a'):
        self.l.start_attempt('t', aid, 'runner', 'env', aid, 10)
        return self.l._lookup(self.l.read()[1], 't', aid)

    def ret(self, a, artifact=None):
        artifact = self.art if artifact is None else artifact
        return self.l.return_evidence(self.l.manifest_for(a, artifact), artifact)

    def test_durable_return_and_receipt(self):
        a = self.start()
        rev = self.ret(a)
        self.assertEqual(rev, self.ret(a))
        other = Ledger(self.l.path)
        self.assertEqual(other.read()[1]['tasks']['t']['status'], 'READY')
        receipt = other.verify_returned('t', 'a')
        self.assertEqual(receipt['verdict'], 'ACCEPT')
        rev = other.accept_receipt('t', 'a', receipt)
        self.assertEqual(rev, other.accept_receipt('t', 'a', receipt))
        state = other.read()[1]
        t = state['tasks']['t']
        self.assertEqual(t['status'], 'VERIFIED')
        self.assertIn(t['evidence'], state['evidence'])
        self.assertEqual(state['receipts'][t['receipt']], receipt)
        self.assertEqual(state['evidence'][t['evidence']]['artifact_b64'], 'ZXhwZWN0ZWQ=')

    def test_forged_receipt_and_misbound_return(self):
        a = self.start()
        m = self.l.manifest_for(a, self.art)
        before = self.l.read()
        with self.assertRaises(Rejected):
            self.l.return_evidence(dict(m, nonce='wrong'), self.art)
        self.assertEqual(before, self.l.read())
        self.ret(a, b'wrong')
        receipt = self.l.verify_returned('t', 'a')
        self.assertEqual(receipt['verdict'], 'REJECT')
        before = self.l.read()
        with self.assertRaises(Rejected):
            self.l.accept_receipt('t', 'a', dict(receipt, verdict='ACCEPT'))
        self.assertEqual(before, self.l.read())
        self.l.accept_receipt('t', 'a', receipt)
        self.assertEqual(self.l.read()[1]['tasks']['t']['status'], 'READY')
        self.ret(self.start('b'))
        self.l.accept_receipt('t', 'b', self.l.verify_returned('t', 'b'))
        self.assertEqual(self.l.read()[1]['tasks']['t']['status'], 'VERIFIED')

    def test_stale_receipt_and_history(self):
        a = self.start()
        self.ret(a)
        receipt = self.l.verify_returned('t', 'a')
        self.l.register('t', 2, self.h, self.p)
        with self.assertRaises(Rejected):
            self.l.accept_receipt('t', 'a', receipt)
        state = self.l.read()[1]
        self.assertEqual(state['tasks']['t']['status'], 'READY')
        self.assertEqual(len(state['evidence']), 1)
        self.assertEqual(self.l._lookup(state,'t','a')['closed_reason'], 'STALE')
        with self.assertRaises(Rejected):
            self.start('a')

    def test_attempt_exclusivity_and_budget(self):
        self.start()
        with self.assertRaises(Rejected):
            self.start('b')
        with self.assertRaises(Rejected):
            self.l.fail_attempt('t','a','early',expired=True,now=9)
        self.l.fail_attempt('t','a','timeout',expired=True,now=10)
        self.start('b')
        self.l.fail_attempt('t','b','failure')
        self.assertEqual(self.l.read()[1]['tasks']['t']['status'], 'REJECTED')
        with self.assertRaises(Rejected):
            self.start('c')

    def test_scheduler_retry_and_resume(self):
        calls = []
        def runner(a):
            calls.append(a['attempt_id'])
            return b'wrong' if len(calls) == 1 else self.art
        s = Scheduler(self.l, runner, clock=lambda: 0)
        self.assertEqual(s.step(), 'RETURNED')
        # Fresh scheduler recovers returned evidence without rerunning.
        s = Scheduler(Ledger(self.l.path), runner, clock=lambda: 0)
        result = s.run(10)
        self.assertEqual(result['outcomes'], ['REJECTED_EVIDENCE','RETURNED','VERIFIED','IDLE'])
        self.assertEqual(len(calls), 2)
        self.assertEqual(self.l.read()[1]['tasks']['t']['status'], 'VERIFIED')

    def test_scheduler_lease_and_bounded_failure(self):
        self.start()
        def runner(a):
            raise RuntimeError('fixture')
        s = Scheduler(self.l, runner, clock=lambda: 10)
        self.assertEqual(s.run(1)['reason'], 'STEP_BUDGET')
        self.assertEqual(s.run(5)['outcomes'], ['FAILED','IDLE'])
        self.assertEqual(self.l.read()[1]['tasks']['t']['status'], 'REJECTED')

    def test_dependency_invalidates_pending_return(self):
        a = self.start()
        self.ret(a)
        self.l.accept_receipt('t','a',self.l.verify_returned('t','a'))
        self.l.register('child',1,self.h,self.p,['t'])
        self.l.start_attempt('child','c','runner','env','c',10)
        c = self.l._lookup(self.l.read()[1],'child','c')
        self.ret(c)
        receipt = self.l.verify_returned('child','c')
        self.l.register('t',2,self.h,self.p)
        with self.assertRaises(Rejected):
            self.l.accept_receipt('child','c',receipt)
        self.assertEqual(self.l.read()[1]['tasks']['child']['status'],'STALE')

    def test_conflicting_claim_cannot_dispatch_twice(self):
        rev, state = self.l.read()
        for i in range(2):
            candidate = copy.deepcopy(state)
            self.l._new_attempt(candidate,'t',str(i),'runner','env',str(i),10)
            if i == 0:
                self.l.cas(rev,candidate)
            else:
                with self.assertRaises(Conflict):
                    self.l.cas(rev,candidate)
        self.assertEqual(len(self.l.read()[1]['attempts']),1)

    def test_rejected_receipt_replay_after_exhaustion(self):
        for aid in ('a','b'):
            a = self.start(aid)
            self.ret(a, b'wrong')
            receipt = self.l.verify_returned('t',aid)
            rev = self.l.accept_receipt('t',aid,receipt)
        self.assertEqual(self.l.read()[1]['tasks']['t']['status'],'REJECTED')
        self.assertEqual(rev, self.l.accept_receipt('t','b',receipt))
        self.assertEqual(rev, self.ret(a, b'wrong'))

    def test_corrupt_persisted_evidence_fails_closed(self):
        self.ret(self.start())
        receipt = self.l.verify_returned('t','a')
        rev,state = self.l.read()
        a = self.l._lookup(state,'t','a')
        state['evidence'][a['evidence']]['artifact_b64'] = 'Y29ycnVwdA=='
        self.l.cas(rev,state)  # trusted low-level fault injection only
        before = self.l.read()
        with self.assertRaises(Rejected):
            self.l.accept_receipt('t','a',receipt)
        self.assertEqual(before,self.l.read())

    def test_scheduler_waiting_not_completion(self):
        self.start()
        s = Scheduler(self.l, lambda a: self.fail('unexpected dispatch'), clock=lambda: 0)
        self.assertEqual(s.run(5)['reason'],'WAITING')
