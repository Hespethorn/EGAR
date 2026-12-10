import subprocess, tempfile, unittest, copy, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from src.ledger import Ledger, Rejected, Conflict, digest

class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        p=self.tmp.name
        subprocess.run(['git','init','-q',p],check=True)
        for k,v in [('user.name','Development fixture'),('user.email','fixture@example.invalid')]:
            subprocess.run(['git','-C',p,'config',k,v],check=True)
        self.l=Ledger(p); self.art=b'expected'; self.h=digest(self.art); self.protocol=digest(b'development protocol fixture')
        self.l.register('t',1,self.h,self.protocol)
        self.m=dict(task_id='t',generation=1,input_sha256=self.h,protocol_sha256=self.protocol,artifact_sha256=self.h,mode='development',attempt_id='a')
    def test_valid(self):
        self.l.submit(self.m,self.art); self.assertEqual(self.l.read()[1]['tasks']['t']['status'],'VERIFIED')
    def test_duplicate(self):
        a=self.l.submit(self.m,self.art); self.assertEqual(a,self.l.submit(self.m,self.art)); self.assertEqual(len(self.l.read()[1]['events']),2)
    def test_missing(self):
        with self.assertRaises(Rejected): self.l.submit(self.m,None)
    def test_tampered(self):
        with self.assertRaises(Rejected): self.l.submit(self.m,b'wrong')
    def test_rehashed_wrong(self):
        with self.assertRaises(Rejected): self.l.submit(dict(self.m,artifact_sha256=digest(b'wrong')),b'wrong')
    def test_stale(self):
        self.l.register('t',2,self.h,self.protocol)
        with self.assertRaises(Rejected): self.l.submit(self.m,self.art)
    def test_protocol_mismatch(self):
        with self.assertRaises(Rejected): self.l.submit(dict(self.m,protocol_sha256=digest(b'new')),self.art)
    def test_input_mismatch(self):
        with self.assertRaises(Rejected): self.l.submit(dict(self.m,input_sha256=digest(b'new')),self.art)
    def test_formal_denied(self):
        with self.assertRaises(Rejected): self.l.submit(dict(self.m,mode='formal'),self.art)
    def test_cas_stale_writer(self):
        rev,state=self.l.read(); self.l.submit(self.m,self.art)
        with self.assertRaises(Conflict): self.l.cas(rev,state)
        self.assertEqual(self.l.read()[1]['tasks']['t']['status'],'VERIFIED')
    def test_concurrent_cas(self):
        rev, state = self.l.read(); barrier = threading.Barrier(2)
        def compete(i):
            candidate=copy.deepcopy(state); candidate['events'].append({'kind':'fixture','i':i})
            barrier.wait(timeout=5)
            try: self.l.cas(rev,candidate); return 'win'
            except Conflict: return 'conflict'
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(list(pool.map(compete,[1,2])),['win','conflict'])
        self.assertEqual(len(self.l.read()[1]['events']),2)
    def test_recovery_read(self):
        rev=self.l.submit(self.m,self.art); other=Ledger(self.tmp.name)
        self.assertEqual(other.read()[0],rev)
        self.assertEqual(other.read()[1]['tasks']['t']['status'],'VERIFIED')
    def test_reused_attempt(self):
        self.l.submit(self.m,self.art); self.l.register('t',2,self.h,self.protocol)
        with self.assertRaises(Rejected): self.l.submit(dict(self.m,generation=2),self.art)
    def test_no_reject_mutation(self):
        rev,state=self.l.read()
        with self.assertRaises(Rejected): self.l.submit(self.m,b'bad')
        self.assertEqual((rev,state),self.l.read())
    def test_duplicate_different_attempt(self):
        self.l.submit(self.m,self.art)
        with self.assertRaises(Rejected): self.l.submit(dict(self.m,attempt_id='b'),self.art)
if __name__=='__main__': unittest.main()
