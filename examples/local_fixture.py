"""Development-only demonstration using synthetic bytes and a temporary Git ledger."""
import subprocess
import tempfile
from src.ledger import Ledger, digest

def main():
    with tempfile.TemporaryDirectory() as path:
        subprocess.run(["git", "init", "-q", path], check=True)
        ledger = Ledger(path)
        ledger.git("config", "user.name", "Development fixture")
        ledger.git("config", "user.email", "fixture@example.invalid")
        artifact = b"synthetic development fixture"
        input_hash = digest(artifact)
        protocol_hash = digest(b"fixture protocol")
        ledger.register("demo", 1, input_hash, protocol_hash)
        manifest = dict(task_id="demo", generation=1, input_sha256=input_hash,
                        protocol_sha256=protocol_hash, artifact_sha256=input_hash,
                        mode="development", attempt_id="demo-attempt")
        ledger.submit(manifest, artifact)
        task = ledger.read()[1]["tasks"]["demo"]
        print(task["status"])
        assert task["status"] == "VERIFIED"

if __name__ == "__main__":
    main()
