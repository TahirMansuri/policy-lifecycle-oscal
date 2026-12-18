"""E3: scalability of trace queries.

Store A (proposed): lifecycle-aware relational index over OSCAL content
(SQLite, indexed). Store B (reference): native OSCAL assessment-results
documents, one JSON document per asset, scanned per query.
OSCAL shapes are validated with compliance-trestle on a random sample.
"""
import json, os, random, sqlite3, statistics, sys, time, uuid, datetime, shutil
from trestle.oscal.assessment_results import AssessmentResults
from trestle.oscal.component import ComponentDefinition
from exp_gaps import load_baseline

NOW = datetime.datetime(2026, 12, 1, tzinfo=datetime.timezone.utc).isoformat()
K_PER_ASSET = 60
PASS = 0.85


def make_org(baseline, n_pol, rng):
    pmap = {f"pol-{i:02d}": set() for i in range(n_pol)}
    keys = sorted(pmap)
    for c in baseline:
        pmap[keys[rng.randrange(n_pol)]].add(c)
    return pmap


def component_definition(pmap):
    comps = []
    for pid, ctrls in sorted(pmap.items()):
        comps.append({"uuid": str(uuid.uuid4()), "type": "policy", "title": pid,
                      "description": f"Organisational policy {pid}",
                      "props": [{"name": "lifecycle-state", "value": "Published",
                                 "ns": "https://example.org/ns/policyflow"},
                                {"name": "version", "value": "1",
                                 "ns": "https://example.org/ns/policyflow"}],
                      "control-implementations": [{
                          "uuid": str(uuid.uuid4()),
                          "source": "NIST_SP-800-53_rev5_MODERATE-baseline_profile.json",
                          "description": "Controls addressed by this policy",
                          "implemented-requirements": [
                              {"uuid": str(uuid.uuid4()), "control-id": c,
                               "description": f"{pid} addresses {c}"} for c in sorted(ctrls)]}]})
    return {"component-definition": {"uuid": str(uuid.uuid4()),
            "metadata": {"title": "Policy components", "last-modified": NOW,
                         "version": "1", "oscal-version": "1.1.2"},
            "components": comps}}


def ar_doc(asset, results):
    return {"assessment-results": {
        "uuid": str(uuid.uuid4()),
        "metadata": {"title": f"AR {asset}", "last-modified": NOW, "version": "1",
                     "oscal-version": "1.1.2"},
        "import-ap": {"href": "#assessment-plan"},
        "results": [{"uuid": str(uuid.uuid4()), "title": f"Assessment of {asset}",
                     "description": "Automated control assessment", "start": NOW,
                     "reviewed-controls": {"control-selections": [{"include-all": {}}]},
                     "findings": [{"uuid": str(uuid.uuid4()), "title": c, "description": c,
                                   "target": {"type": "objective-id", "target-id": f"{c}_obj",
                                              "status": {"state": "satisfied" if ok else "not-satisfied"}}}
                                  for c, ok in results]}]}}


def build(baseline, n_assets, workdir, seed=7):
    rng = random.Random(seed)
    pmap = make_org(baseline, 40, rng)
    cd = component_definition(pmap)
    ComponentDefinition.parse_obj(cd["component-definition"])
    os.makedirs(workdir, exist_ok=True)
    json.dump(cd, open(f"{workdir}/component-definition.json", "w"))
    dbp = f"{workdir}/index.sqlite"
    if os.path.exists(dbp):
        os.remove(dbp)
    db = sqlite3.connect(dbp)
    db.executescript("""
      CREATE TABLE policy_control(policy TEXT, version INT, state TEXT, control TEXT);
      CREATE TABLE result(asset INT, control TEXT, pass INT);
    """)
    db.executemany("INSERT INTO policy_control VALUES (?,?,?,?)",
                   [(p, 1, "Published", c) for p, cs in pmap.items() for c in cs])
    t0 = time.time()
    docs = open(f"{workdir}/assessment-results.jsonl", "w")
    sample = set(rng.sample(range(n_assets), min(200, n_assets)))
    rows = []
    for a in range(n_assets):
        res = [(c, rng.random() < PASS) for c in rng.sample(baseline, K_PER_ASSET)]
        d = ar_doc(f"asset-{a}", res)
        if a in sample:
            AssessmentResults.parse_obj(d["assessment-results"])
        docs.write(json.dumps(d) + "\n")
        rows.extend((a, c, int(ok)) for c, ok in res)
        if len(rows) > 500_000:
            db.executemany("INSERT INTO result VALUES (?,?,?)", rows); rows = []
    db.executemany("INSERT INTO result VALUES (?,?,?)", rows)
    docs.close()
    db.executescript("""
      CREATE INDEX ix_pc_control ON policy_control(control, state);
      CREATE INDEX ix_pc_policy ON policy_control(policy, state);
      CREATE INDEX ix_res_control ON result(control, pass);
      CREATE TABLE control_stats AS
        SELECT control, COUNT(*) AS n, SUM(pass) AS p FROM result GROUP BY control;
      CREATE UNIQUE INDEX ix_cs ON control_stats(control);
    """)
    db.commit()
    build_s = time.time() - t0
    return db, pmap, build_s, len(sample)


# ---- queries ----------------------------------------------------------------
def q1_sql(db, c):
    pols = db.execute("SELECT policy FROM policy_control WHERE control=? AND state='Published'", (c,)).fetchall()
    n, p = db.execute("SELECT COUNT(*), SUM(pass) FROM result WHERE control=?", (c,)).fetchone()
    return len(pols), (p or 0) / n if n else None


def q2_sql(db, pol):
    return db.execute("""SELECT SUM(s.p)*1.0/SUM(s.n) FROM policy_control pc
                         JOIN control_stats s ON s.control = pc.control
                         WHERE pc.policy=? AND pc.state='Published'""", (pol,)).fetchone()[0]


def q3_sql(db, baseline):
    cov = {r[0] for r in db.execute("SELECT DISTINCT control FROM policy_control WHERE state='Published'")}
    st = {r[0]: r[2] / r[1] for r in db.execute("SELECT control, n, p FROM control_stats")}
    return [(c, c in cov, st.get(c)) for c in baseline]


def scan(workdir):
    with open(f"{workdir}/assessment-results.jsonl") as f:
        for line in f:
            yield json.loads(line)["assessment-results"]


def q1_doc(workdir, pmap, c):
    pols = [p for p, cs in pmap.items() if c in cs]
    n = p = 0
    tid = f"{c}_obj"
    for ar in scan(workdir):
        for fd in ar["results"][0]["findings"]:
            if fd["target"]["target-id"] == tid:
                n += 1; p += fd["target"]["status"]["state"] == "satisfied"
    return len(pols), p / n if n else None


def q2_doc(workdir, pmap, pol):
    want = {f"{c}_obj" for c in pmap[pol]}
    n = p = 0
    for ar in scan(workdir):
        for fd in ar["results"][0]["findings"]:
            if fd["target"]["target-id"] in want:
                n += 1; p += fd["target"]["status"]["state"] == "satisfied"
    return p / n if n else None


def q3_doc(workdir, pmap, baseline):
    cov = set().union(*pmap.values())
    n, p = {}, {}
    for ar in scan(workdir):
        for fd in ar["results"][0]["findings"]:
            c = fd["target"]["target-id"][:-4]
            n[c] = n.get(c, 0) + 1
            p[c] = p.get(c, 0) + (fd["target"]["status"]["state"] == "satisfied")
    return [(c, c in cov, p[c] / n[c] if c in n else None) for c in baseline]


def timeit(fn, reps):
    ts = []
    out = None
    for _ in range(reps):
        t = time.perf_counter(); out = fn(); ts.append((time.perf_counter() - t) * 1000)
    return ts, out


if __name__ == "__main__":
    datadir, outp, work = sys.argv[1], sys.argv[2], sys.argv[3]
    baseline = load_baseline(datadir)
    rng = random.Random(1)
    res = []
    for n in (1_000, 10_000, 100_000):
        wd = f"{work}/n{n}"
        db, pmap, build_s, validated = build(baseline, n, wd)
        ctrls = rng.sample(baseline, 5)
        pol = sorted(pmap)[3]
        row = dict(assets=n, result_rows=n * K_PER_ASSET, build_seconds=round(build_s, 1),
                   oscal_docs_validated=validated,
                   sqlite_mb=round(os.path.getsize(f"{wd}/index.sqlite") / 2**20, 1),
                   jsonl_mb=round(os.path.getsize(f"{wd}/assessment-results.jsonl") / 2**20, 1))
        doc_reps = 5 if n <= 10_000 else 3
        for name, fs, fd in [
            ("Q1", lambda: [q1_sql(db, c) for c in ctrls], lambda: [q1_doc(wd, pmap, ctrls[0])]),
            ("Q2", lambda: q2_sql(db, pol), lambda: q2_doc(wd, pmap, pol)),
            ("Q3", lambda: q3_sql(db, baseline), lambda: q3_doc(wd, pmap, baseline))]:
            ts, a = timeit(fs, 30)
            td, b = timeit(fd, doc_reps)
            if name == "Q1":
                ts = [t / len(ctrls) for t in ts]
                assert abs(a[0][1] - b[0][1]) < 1e-9
            elif name == "Q2":
                assert abs(a - b) < 1e-9
            else:
                assert all(x[0] == y[0] and x[1] == y[1] and
                           (x[2] is None and y[2] is None or abs(x[2] - y[2]) < 1e-9)
                           for x, y in zip(a, b))
            row[f"{name}_sql_median_ms"] = round(statistics.median(ts), 3)
            row[f"{name}_sql_p95_ms"] = round(sorted(ts)[int(0.95 * (len(ts) - 1))], 3)
            row[f"{name}_doc_median_ms"] = round(statistics.median(td), 1)
        print(row, flush=True)
        res.append(row)
        db.close()
        shutil.rmtree(wd)
    json.dump(res, open(outp, "w"), indent=1)
