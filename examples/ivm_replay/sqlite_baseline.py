import json
import sqlite3
import sys
from pathlib import Path

STEPS = {
    "non_witness_flip": [(1, 2, "Y"), (1, 2, "N")],
    "unknown_insert_restore": [(1, 2, "?"), (1, 2, "N")],
    "witness_loss_replace": [(0, 1, "N"), (0, 1, "Y")],
    "last_witness_loss_restore": [(0, 1, "N"), (0, 2, "N"), (0, 1, "Y"), (0, 2, "Y")],
    "no_op": [(1, 2, "N")],
}
SCHEMA = """
CREATE TABLE pair(a INTEGER, b INTEGER, j TEXT NOT NULL CHECK(j IN ('Y','N','?')), PRIMARY KEY(a,b));
CREATE INDEX pair_j ON pair(j);
CREATE TABLE counts(y INTEGER NOT NULL, u INTEGER NOT NULL);
INSERT INTO counts VALUES(0,0);
CREATE TRIGGER ins AFTER INSERT ON pair BEGIN
  UPDATE counts SET y=y+(NEW.j='Y'), u=u+(NEW.j='?');
END;
CREATE TRIGGER upd AFTER UPDATE OF j ON pair WHEN OLD.j<>NEW.j BEGIN
  UPDATE counts SET y=y+(NEW.j='Y')-(OLD.j='Y'), u=u+(NEW.j='?')-(OLD.j='?');
END;
"""
EXISTS = "SELECT EXISTS(SELECT 1 FROM pair WHERE j='Y') AND NOT EXISTS(SELECT 1 FROM pair WHERE j='?')"
COUNT = "SELECT y>0 AND u=0 FROM counts"
SCAN = "SELECT COALESCE(SUM(j='Y'),0)>0 AND COALESCE(SUM(j='?'),0)=0 FROM pair NOT INDEXED"

def run(matrix):
    rows = []
    plans = None
    for n in matrix["sizes"]:
        for name in matrix["trajectories"]:
            db = sqlite3.connect(":memory:")
            db.executescript(SCHEMA)
            db.executemany("INSERT INTO pair VALUES(?,?,?)", ((a,b,"Y" if (a,b) in ((0,1),(0,2)) else "N") for a in range(n) for b in range(a+1,n)))
            if plans is None:
                plans = {k: [r[3] for r in db.execute("EXPLAIN QUERY PLAN "+q)] for k,q in (("exists",EXISTS),("count",COUNT),("scan",SCAN))}
            expected = {(0,1):"Y",(0,2):"Y"}
            events = []
            initial = [db.execute(q).fetchone()[0] for q in (EXISTS,COUNT,SCAN)]
            for a,b,j in STEPS[name]:
                before = dict(expected)
                if j == "N":
                    expected.pop((a,b),None)
                else:
                    expected[(a,b)] = j
                db.execute("UPDATE pair SET j=? WHERE a=? AND b=?", (j,a,b))
                target = int("Y" in expected.values() and "?" not in expected.values())
                actual = [db.execute(q).fetchone()[0] for q in (EXISTS,COUNT,SCAN)]
                w = {(x,y):v for x,y,v in db.execute("SELECT a,b,j FROM pair WHERE j IN ('Y','?')")}
                counts = list(db.execute("SELECT y,u FROM counts").fetchone())
                count_expected = [list(expected.values()).count("Y"),list(expected.values()).count("?")]
                events.append({"edge":[a,b],"new":j,"expected_satisfied":target,"actual":actual,"counts":counts,"expected_counts":count_expected,"W":[[x,y,v] for (x,y),v in sorted(w.items())],"W_delta":sum(before.get(k)!=expected.get(k) for k in before.keys()|expected.keys()),"pass":actual==[target]*3 and w==expected and counts==count_expected})
            rows.append({"n":n,"trajectory":name,"initial":initial,"events":events,"pass":initial==[1,1,1] and all(e["pass"] for e in events)})
            db.close()
    return {"classification":"DEVELOPMENT_ONLY","python":sys.version.split()[0],"sqlite":sqlite3.sqlite_version,"trajectories":len(rows),"events":sum(len(r["events"]) for r in rows),"passed":sum(r["pass"] for r in rows),"failed":sum(not r["pass"] for r in rows),"plans":plans,"rows":rows}

if __name__ == "__main__":
    matrix = json.loads(Path(sys.argv[1]).read_text())
    result = run(matrix)
    Path(sys.argv[2]).write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="rows"}, sort_keys=True))
    sys.exit(1 if result["failed"] else 0)
