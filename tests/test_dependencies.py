import copy
import subprocess
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from src.ledger import Ledger, Rejected, Conflict, digest


class DependencyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.l = Ledger(tmp.name)
        self.l.git('init', '-q')
        self.l.git('config', 'user.name', 'Development fixture')
        self.l.git('config', 'user.email', 'fixture@example.invalid')
        self.art = b'fixture'
        self.h = digest(self.art)
        self.p = digest(b'protocol')

    def reg(self, task, gen=1, deps=()):
        return self.l.register(task, gen, self.h, self.p, deps)

    def manifest(self, task, gen=1, deps=None):
        return dict(task_id=task, generation=gen, input_sha256=self.h,
                    protocol_sha256=self.p, artifact_sha256=self.h,
                    mode='development', attempt_id=f'{task}-{gen}',
                    dependencies={} if deps is None else deps)

    def verify(self, task, gen=1, deps=None):
        return self.l.submit(self.manifest(task, gen, deps), self.art)

    def chain(self):
        self.reg('a'); self.verify('a')
        self.reg('b', deps=['a']); self.verify('b', deps={'a': 1})
        self.reg('c', deps=['b'])

    def reject_unchanged(self, f):
        before = self.l.read()
        with self.assertRaises(Rejected):
            f()
        self.assertEqual(before, self.l.read())

    def test_unknown_and_unverified_dependencies(self):
        self.reject_unchanged(lambda: self.reg('b', deps=['a']))
        self.reg('a')
        self.reject_unchanged(lambda: self.reg('b', deps=['a']))

    def test_cycle_and_duplicate_edges(self):
        self.chain(); self.verify('c', deps={'b': 1})
        self.reject_unchanged(lambda: self.reg('a', 2, ['c']))
        self.reject_unchanged(lambda: self.reg('x', deps=['x']))
        self.reject_unchanged(lambda: self.reg('x', deps=['a', 'a']))

    def test_strict_dependency_manifest(self):
        self.chain()
        for binding in ({}, {'b': 2}, {'b': True}, {'b': 1, 'a': 1}, ['b']):
            self.reject_unchanged(lambda: self.verify('c', deps=binding))
        m = self.manifest('c', deps={'b': 1}); del m['dependencies']
        self.reject_unchanged(lambda: self.l.submit(m, self.art))
        self.verify('c', deps={'b': 1})

    def test_atomic_transitive_invalidation(self):
        self.chain()
        self.reg('d', deps=['a', 'b']); self.verify('d', deps={'a': 1, 'b': 1})
        self.reg('independent'); self.verify('independent')
        previous, old = self.l.read()
        commit = self.reg('a', 2)
        self.assertEqual(self.l.git('rev-parse', commit+'^').stdout.decode().strip(), previous)
        _, state = self.l.read()
        self.assertEqual(state['tasks']['a']['generation'], 2)
        for key in ('b', 'c', 'd'):
            self.assertEqual(state['tasks'][key]['status'], 'STALE')
            self.assertIsNone(state['tasks'][key]['evidence'])
        self.assertEqual(state['tasks']['independent'], old['tasks']['independent'])
        events = state['events'][len(old['events']):]
        self.assertEqual(events[0]['kind'], 'REGISTER')
        self.assertCountEqual([e['task_id'] for e in events[1:]], ['b', 'c', 'd'])
        self.assertEqual(state['events'][:len(old['events'])], old['events'])

    def test_old_evidence_and_recovery(self):
        self.chain(); self.reg('a', 2)
        self.reject_unchanged(lambda: self.verify('b', deps={'a': 1}))
        self.reject_unchanged(lambda: self.verify('c', deps={'b': 1}))
        self.reject_unchanged(lambda: self.reg('b', 2, ['a']))
        self.verify('a', 2); self.reg('b', 2, ['a'])
        self.reject_unchanged(lambda: self.verify('b', 2, {'a': 1}))
        self.verify('b', 2, {'a': 2})
        self.reg('c', 2, ['b']); self.verify('c', 2, {'b': 2})
        self.assertEqual(self.l.read()[1]['tasks']['c']['status'], 'VERIFIED')

    def test_concurrent_return_and_upstream_change(self):
        self.chain()
        barrier = threading.Barrier(2)
        other = Ledger(self.l.path)
        for ledger in (self.l, other):
            original = ledger.cas
            def competing(expected, state, original=original):
                barrier.wait(timeout=5)
                return original(expected, state)
            ledger.cas = competing
        def run(f):
            try:
                f(); return 'win'
            except Conflict:
                return 'conflict'
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(run, [lambda: self.reg('a', 2),
                                         lambda: other.submit(self.manifest('c', deps={'b': 1}), self.art)]))
        self.assertCountEqual(results, ['win', 'conflict'])
        self.l = Ledger(other.path)
        if results[0] == 'conflict':
            self.reg('a', 2)  # full re-read and revalidation, not stale CAS retry
        self.assertEqual(self.l.read()[1]['tasks']['c']['status'], 'STALE')
        self.reject_unchanged(lambda: self.verify('c', deps={'b': 1}))
