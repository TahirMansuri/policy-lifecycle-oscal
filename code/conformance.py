"""Conformance check: breadth-first exploration of the Python engine under the
same bounds as the TLC runs; compares distinct-state counts and depth, and
re-checks invariants P1-P4 on every reachable state."""
import json, sys, time
from collections import deque
from policyflow import Bounds, initial_states, successors, within_bounds, check_invariants


def explore(b: Bounds):
    seen = set()
    q = deque()
    depth = {}
    for s in initial_states(b):
        seen.add(s); q.append(s); depth[s] = 1
    edges = 0
    viol = 0
    while q:
        s = q.popleft()
        if check_invariants(s):
            viol += 1
        if not within_bounds(s, b):
            continue
        for _, t in successors(s, b):
            edges += 1
            # P4b: the audit log is append-only on every transition
            if t.log[:len(s.log)] != s.log:
                viol += 1
            # TLC does not store successors that violate the state constraint
            if t not in seen and within_bounds(t, b):
                seen.add(t); depth[t] = depth[s] + 1; q.append(t)
    return len(seen), max(depth.values()), edges, viol


if __name__ == "__main__":
    tlc = json.load(open(sys.argv[1]))["runs"]
    out = []
    for r in tlc:
        if r["mutant"] != 0 or r["users"] > 3 and r["maxver"] > 2:
            continue
        b = Bounds(tuple(f"u{i}" for i in range(1, r["users"] + 1)),
                   r["maxver"], r["maxedits"], r["maxlog"])
        t = time.time()
        n, d, e, v = explore(b)
        row = dict(config=r["tag"], tlc_distinct=r["distinct"], tlc_generated=r["generated"],
                   tlc_depth=r["depth"], py_distinct=n, py_generated=e + r["users"],
                   py_depth=d, py_invariant_violations=v,
                   match=(n == r["distinct"] and d == r["depth"]),
                   py_seconds=round(time.time() - t, 2))
        print(row, flush=True)
        out.append(row)
    json.dump(out, open(sys.argv[2], "w"), indent=1)
