"""Development-only local ledger. All callers and Git writers are trusted here."""
from __future__ import annotations
import json
from .execution import Execution, Conflict, Rejected
from .verification import canonical, digest
import re
import subprocess
from pathlib import Path

REF = 'refs/heads/ledger'

class Ledger(Execution):
    def __init__(self, path): self.path = Path(path)
    def git(self, *args, data=None, check=True):
        p = subprocess.run(['git', '-C', str(self.path), *args], input=data, capture_output=True)
        if check and p.returncode: raise RuntimeError(p.stderr.decode())
        return p
    def read(self):
        p = self.git('rev-parse', '--verify', REF, check=False)
        if p.returncode: return None, {'schema':2, 'tasks':{}, 'events':[], 'attempts':{}, 'evidence':{}, 'receipts':{}}
        revision = p.stdout.decode().strip()
        state = json.loads(self.git('show', f'{revision}:state.json').stdout)
        if state.get('schema') != 2:
            raise Rejected('legacy ledger: explicit migration required')
        return revision, state
    def cas(self, expected, state):
        blob = self.git('hash-object','-w','--stdin', data=canonical(state)).stdout.decode().strip()
        tree = self.git('mktree', data=f'100644 blob {blob}\tstate.json\n'.encode()).stdout.decode().strip()
        args = ['commit-tree',tree,'-m','development ledger transition']
        if expected: args += ['-p',expected]
        commit = self.git(*args).stdout.decode().strip()
        p = self.git('update-ref', REF, commit, expected or ('0'*len(commit)), check=False)
        if p.returncode: raise Conflict(p.stderr.decode())
        return commit
    @staticmethod
    def _invalidate_descendants(state, changed):
        """Invalidate the transitive reverse dependency closure in the candidate state."""
        reverse = {}
        for child, task in state['tasks'].items():
            for parent in task.get('dependencies', {}):
                reverse.setdefault(parent, []).append(child)
        seen = {changed}
        pending = [changed]
        while pending:
            parent = pending.pop()
            for child in sorted(reverse.get(parent, [])):
                if child in seen:
                    continue
                seen.add(child)
                pending.append(child)
                task = state['tasks'][child]
                if task['status'] != 'STALE':
                    task.update(status='STALE', evidence=None, receipt=None)
                    Execution._retire(state, child)
                    state['events'].append(dict(kind='INVALIDATE', task_id=child,
                        generation=task['generation'], cause=changed))

    def register(self, task_id, generation, input_sha256, protocol_sha256, dependencies=(), *, max_attempts=3):
        rev, state = self.read()
        if not isinstance(task_id, str) or not task_id:
            raise Rejected('invalid task id')
        if type(max_attempts) is not int or not 1 <= max_attempts <= 100:
            raise Rejected('invalid retry budget')
        old = state['tasks'].get(task_id)
        if type(generation) is not int or generation < 1 or (old and generation <= old['generation']):
            raise Rejected('non-increasing generation')
        if not all(isinstance(x,str) and re.fullmatch('[0-9a-f]{64}',x) for x in (input_sha256,protocol_sha256)):
            raise Rejected('invalid digest')
        if (not isinstance(dependencies, (tuple, list)) or
                any(not isinstance(d, str) or not d for d in dependencies) or
                len(set(dependencies)) != len(dependencies)):
            raise Rejected('invalid dependencies')
        # Existing graph is a DAG; a new edge is cyclic iff it reaches task_id.
        pending = list(dependencies)
        seen = set()
        while pending:
            dep = pending.pop()
            if dep == task_id:
                raise Rejected('dependency cycle')
            if dep in seen:
                continue
            seen.add(dep)
            if dep not in state['tasks']:
                raise Rejected('unknown dependency')
            pending.extend(state['tasks'][dep].get('dependencies', {}))
        bindings = {}
        for dep in sorted(dependencies):
            upstream = state['tasks'][dep]
            if upstream['status'] != 'VERIFIED':
                raise Rejected('dependency not verified')
            bindings[dep] = upstream['generation']
        state['tasks'][task_id] = dict(generation=generation,input_sha256=input_sha256,
            protocol_sha256=protocol_sha256,status='READY',evidence=None,receipt=None,dependencies=bindings,max_attempts=max_attempts)
        state['events'].append(dict(kind='REGISTER',task_id=task_id,generation=generation,
            dependencies=bindings))
        if old:
            self._retire(state, task_id)
            self._invalidate_descendants(state, task_id)
        return self.cas(rev,state)
