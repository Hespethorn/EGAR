"""Offline fixture entry point: python -m src.offline_runner PACKAGE RETURN."""
import argparse
import subprocess
from pathlib import Path
from .transport import decode_wire, run_package, environment_profile, MAX_WIRE
from .verification import canonical

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('package',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    with args.package.open('rb') as stream:
        package=decode_wire(stream.read(MAX_WIRE+1))
    # Observe the checkout, not a caller-provided claimed commit. A clean
    # tracked tree is required; this is not cryptographic attestation.
    root=Path(__file__).resolve().parents[1]
    def git(*a):
        return subprocess.check_output(['git','-C',str(root),*a],text=True).strip()
    commit=git('rev-parse','HEAD')
    if git('status','--porcelain','--untracked-files=no'):
        raise SystemExit('dirty tracked checkout')
    envelope=run_package(package,observed_environment=environment_profile(),
                         observed_code_commit=commit)
    # Exclusive create; never silently replace an earlier return file.
    with args.output.open('xb') as stream:
        stream.write(canonical(envelope))
if __name__=='__main__':
    main()
