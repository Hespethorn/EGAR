import copy
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from src.ledger import Ledger, Rejected, Conflict, digest
from src.transport import Transport, run_package, decode_wire, environment_profile
from src.verification import canonical
from src.scheduler import Scheduler

class TransportTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.l=Ledger(tmp.name)
        self.l.git('init','-q')
        self.l.git('config','user.name','fixture')
        self.l.git('config','user.email','fixture@example.invalid')
        self.art=b'fixture bytes'
        self.h=digest(self.art)
        self.p=digest(b'protocol')
        self.l.register('t',1,self.h,self.p,max_attempts=2)
        self.now=0
        self.t=Transport(self.l,clock=lambda:self.now)
        self.env=environment_profile()
        self.code='a'*40

    def issue(self,aid='a'):
        return self.t.issue('t',self.art,runner_id='offline',environment_id='remote',
                            environment=self.env,code_commit=self.code,lease_seconds=10,attempt_id=aid)

    def run_pkg(self,p):
        return run_package(decode_wire(canonical(p)),observed_environment=self.env,
                           observed_code_commit=self.code)

    def reject_unchanged(self,fn):
        before=self.l.read()
        with self.assertRaises(Rejected):
            fn()
        self.assertEqual(before,self.l.read())

    def test_offline_roundtrip_restart_and_scheduler(self):
        p=self.issue()
        self.t=Transport(Ledger(self.l.path),clock=lambda:self.now)
        self.assertEqual(p,self.t.recover_package('t','a'))
        r=self.run_pkg(p)
        rev=self.t.intake(decode_wire(canonical(r)))
        self.assertEqual(rev,self.t.intake(r))
        self.assertEqual(self.l.read()[1]['tasks']['t']['status'],'READY')
        s=Scheduler(self.l,lambda a:self.fail('unexpected redispatch'),clock=lambda:self.now)
        self.assertEqual(s.run()['outcomes'],['VERIFIED','IDLE'])
        self.now=20
        self.assertEqual(self.l.read()[0],self.t.intake(r))
        state=self.l.read()[1]
        a=self.l._lookup(state,'t','a')
        self.assertEqual(state['evidence'][a['evidence']]['manifest']['package_sha256'],p['package_sha256'])

    def test_wrong_environment_or_code(self):
        p=self.issue()
        with self.assertRaises(Rejected):
            run_package(p,observed_environment=dict(self.env,machine='other'),observed_code_commit=self.code)
        with self.assertRaises(Rejected):
            run_package(p,observed_environment=self.env,observed_code_commit='b'*40)
        r=self.run_pkg(p)
        r['body']['observed_environment']['machine']='other'
        r['return_sha256']=digest(canonical(r['body']))
        self.reject_unchanged(lambda:self.t.intake(r))

    def test_wrong_package_and_input(self):
        p=self.issue()
        p['body']['input_b64']='YQ=='
        p['package_sha256']=digest(canonical(p['body']))
        with self.assertRaises(Rejected):
            self.run_pkg(p)
        with self.assertRaises(Rejected):
            decode_wire(b'{"x":1,"x":2}')
        with self.assertRaises(Rejected):
            decode_wire(b'{"x": 1}')

    def test_wrong_nonce_and_package_digest(self):
        r=self.run_pkg(self.issue())
        for k,v in [('nonce','bad'),('package_sha256','b'*64),('code_commit','b'*40),
                    ('generation',True),('environment_id','other')]:
            bad=copy.deepcopy(r)
            bad['body']['manifest'][k]=v
            bad['return_sha256']=digest(canonical(bad['body']))
            self.reject_unchanged(lambda:self.t.intake(bad))

    def test_direct_return_cannot_bypass_transport(self):
        r=self.run_pkg(self.issue())
        self.reject_unchanged(lambda:self.l.return_evidence(r['body']['manifest'],self.art))

    def test_late_and_out_of_order(self):
        r1=self.run_pkg(self.issue())
        self.now=10
        self.reject_unchanged(lambda:self.t.intake(r1))
        self.l.fail_attempt('t','a','timeout',expired=True,now=self.now)
        r2=self.run_pkg(self.issue('b'))
        self.t.intake(r2)
        self.reject_unchanged(lambda:self.t.intake(r1))
        self.l.accept_receipt('t','b',self.l.verify_returned('t','b'))
        self.assertEqual(self.l.read()[1]['tasks']['t']['status'],'VERIFIED')

    def test_stale_generation(self):
        r=self.run_pkg(self.issue())
        self.l.register('t',2,self.h,self.p)
        self.reject_unchanged(lambda:self.t.intake(r))
        with self.assertRaises(Rejected):
            self.t.recover_package('t','a')

    def test_integrity_and_wrong_semantic_output(self):
        r=self.run_pkg(self.issue())
        bad=copy.deepcopy(r)
        bad['body']['artifact_b64']='YQ=='
        self.reject_unchanged(lambda:self.t.intake(bad))
        bad['return_sha256']=digest(canonical(bad['body']))
        self.reject_unchanged(lambda:self.t.intake(bad))
        bad['body']['manifest']['artifact_sha256']=digest(b'a')
        bad['return_sha256']=digest(canonical(bad['body']))
        self.t.intake(bad)
        receipt=self.l.verify_returned('t','a')
        self.assertEqual(receipt['verdict'],'REJECT')
        self.l.accept_receipt('t','a',receipt)
        self.assertEqual(self.l.read()[1]['tasks']['t']['status'],'READY')

    def test_concurrent_scheduler_dispatch(self):
        barrier=threading.Barrier(2)
        calls=[]
        lock=threading.Lock()
        def runner(a):
            with lock:
                calls.append(a['attempt_id'])
            return self.art
        def compete(_):
            l=Ledger(self.l.path)
            original=l.cas
            first=True
            def cas(rev,state):
                nonlocal first
                if first:
                    first=False
                    barrier.wait(timeout=5)
                return original(rev,state)
            l.cas=cas
            try:
                return Scheduler(l,runner,clock=lambda:0).step()
            except Conflict:
                return 'CONFLICT'
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(list(pool.map(compete,[1,2])),['RETURNED','CONFLICT'])
        self.assertEqual(len(calls),1)
        self.assertEqual(Scheduler(self.l,runner,clock=lambda:0).run()['outcomes'],['VERIFIED','IDLE'])

    def test_scheduler_return_conflict_reuses_artifact(self):
        calls=[]
        original=self.l.return_evidence
        def ret(m,a):
            if len(calls)==1:
                calls.append('conflict')
                raise Conflict('fixture')
            return original(m,a)
        def runner(a):
            calls.append('runner')
            return self.art
        self.l.return_evidence=ret
        self.assertEqual(Scheduler(self.l,runner,clock=lambda:0).run()['outcomes'],
                         ['RETURNED','VERIFIED','IDLE'])
        self.assertEqual(calls,['runner','conflict'])

    def test_interrupted_claim_recovers_or_expires(self):
        p=self.issue()
        self.assertEqual(self.t.recover_package('t','a'),p)
        s=Scheduler(self.l,lambda a:self.art,clock=lambda:self.now)
        self.assertEqual(s.run()['reason'],'WAITING')
        self.now=10
        result=s.run()
        self.assertEqual(result['outcomes'],['EXPIRED','IDLE'])
        self.assertEqual(result['reason'],'TRANSPORT_REISSUE_REQUIRED')
        self.reject_unchanged(lambda:self.t.intake(self.run_pkg(p)))
        self.t.intake(self.run_pkg(self.issue('b')))
        self.assertEqual(s.run()['outcomes'],['VERIFIED','IDLE'])

    def test_verifier_checks_persisted_observation(self):
        self.t.intake(self.run_pkg(self.issue()))
        rev,state=self.l.read()
        a=self.l._lookup(state,'t','a')
        a['transport']['return_observation']['observed_environment']['machine']='corrupt'
        self.l.cas(rev,state)
        self.assertEqual(self.l.verify_returned('t','a')['verdict'],'REJECT')
