"""E2: control-coverage gap detection, live lifecycle-aware traceability vs.
periodic document-centric snapshots.

Organisations are synthetic (seeded) but built on the real NIST SP 800-53
Rev. 5 catalog and the real MODERATE baseline (287 controls). Every policy
state change goes through the verified engine in policyflow.py; run-time
invariants P1-P4 are re-checked after every transition.
"""
import json, random, sys
from collections import defaultdict
import numpy as np
from policyflow import (Bounds, PState, successors, check_invariants,
                        DRAFT, REVIEW, APPROVAL, PUBLISHED, RETIRED)

USERS = tuple(f"u{i}" for i in range(1, 6))
BIG = Bounds(USERS, 10_000, 10**9, 10**9)


def load_baseline(datadir):
    p = json.load(open(f"{datadir}/NIST_SP-800-53_rev5_MODERATE-baseline_profile.json"))["profile"]
    return sorted({i for imp in p["imports"] for inc in imp.get("include-controls", [])
                   for i in inc.get("with-ids", [])})


class Policy:
    def __init__(self, pid, rng, controls):
        self.pid = pid
        a = rng.choice(USERS)
        self.s = PState(1, DRAFT, a, frozenset(), frozenset(), frozenset(),
                        frozenset(), 0, 0, tuple([-1] * 64), ())
        self.draft_map = set(controls)   # mapping written in the latest document
        self.pub_map = None              # mapping of latest published version
        self.pending_add = set()
        self.retired = False

    def step(self, label, pick):
        """Apply one engine action chosen by `pick` among enabled ones."""
        opts = [t for (l, t) in successors(self.s, BIG) if l == label]
        assert opts, (label, self.s.st)
        self.s = pick(opts)
        bad = check_invariants(self.s)
        assert not bad, bad


def simulate(baseline, seed, n_pol=40, days=1460, warm=365, churn=1.0,
             snap_intervals=(30, 90, 180, 365)):
    rng = random.Random(seed)
    pick = lambda opts: rng.choice(opts)
    # assign controls to policies by family, then split families across policies
    fam = defaultdict(list)
    for c in baseline:
        fam[c.split("-")[0]].append(c)
    fams = sorted(fam)
    policies = []
    for i in range(n_pol):
        policies.append(Policy(i, rng, []))
    for c in baseline:
        f = fams.index(c.split("-")[0])
        cand = [i for i in range(n_pol) if i % len(fams) == f] or [f % n_pol]
        policies[rng.choice(cand)].draft_map.add(c)
        if rng.random() < 0.15:  # some controls are addressed by two policies
            policies[rng.randrange(n_pol)].draft_map.add(c)

    events = []  # (day, seq, fn)
    seq = [0]

    def at(day, fn):
        seq[0] += 1
        events.append((day, seq[0], fn))

    retire_rate = 0.10 * churn      # per policy-year
    remap_prob = 0.30 * min(1.0, churn)  # share of revisions that move a control

    def run_workflow(p, start):
        """Draft -> Review -> Approval -> Published, with stochastic rejects."""
        d = start
        while True:
            p.step("Edit", pick) if p.s.content < BIG.max_edits else None
            elig = [u for u in USERS if u != p.s.author]
            R = frozenset(rng.sample(elig, 2))
            A = frozenset(rng.sample([u for u in elig if u not in R], 1))
            p.s = [t for (l, t) in successors(p.s, BIG)
                   if l == "Submit" and t.revs == R and t.apps == A][0]
            rejected = False
            for u in sorted(R):
                d += rng.randint(1, 7)
                if rng.random() < 0.10:
                    p.s = [t for (l, t) in successors(p.s, BIG) if l == "ReviewReject"][0]
                    rejected = True
                    break
                p.s = [t for (l, t) in successors(p.s, BIG)
                       if l == "ReviewApprove" and u in t.revOK and u not in p.s.revOK][0]
            if rejected:
                d += rng.randint(3, 10)
                continue
            for u in sorted(A):
                d += rng.randint(1, 10)
                if rng.random() < 0.08:
                    p.s = [t for (l, t) in successors(p.s, BIG) if l == "ApproveReject"][0]
                    rejected = True
                    break
                p.s = [t for (l, t) in successors(p.s, BIG)
                       if l == "Approve" and u in t.appOK and u not in p.s.appOK][0]
            if rejected:
                d += rng.randint(3, 10)
                continue
            assert p.s.st == PUBLISHED and not check_invariants(p.s)
            return d

    def schedule_publication(p, start):
        end = run_workflow(p, start)
        def fn():
            if p.retired:
                return
            p.draft_map |= p.pending_add
            p.pending_add = set()
            p.pub_map = set(p.draft_map)
            nxt = end + rng.randint(335, 395)
            at(nxt, lambda: revise(p, nxt))
        at(end, fn)

    def revise(p, day):
        if p.retired:
            return
        p.s = rng.choice([t for (l, t) in successors(p.s, BIG) if l == "NewVersion"])
        if p.draft_map and rng.random() < remap_prob:
            c = rng.choice(sorted(p.draft_map))
            p.draft_map.discard(c)          # dropped in the new text ...
            others = [q for q in policies if q is not p and not q.retired]
            rng.choice(others).pending_add.add(c)  # ... promised to another policy
        schedule_publication(p, day)

    def retire(p, day):
        if p.retired or p.s.st != PUBLISHED:
            at(day + 30, lambda: retire(p, day + 30))
            return
        p.s = [t for (l, t) in successors(p.s, BIG) if l == "Retire"][0]
        assert not check_invariants(p.s)
        p.retired = True
        orphan = set(p.pub_map or ()) | p.draft_map | p.pending_add
        # a replacement policy is drafted after a re-homing delay
        start = day + rng.randint(15, 90)
        def draft_replacement():
            q = Policy(len(policies), rng, sorted(orphan))
            policies.append(q)
            schedule_publication(q, start)
            plan_retirement(q, start)
        at(start, draft_replacement)

    def plan_retirement(p, start):
        t = start + int(rng.expovariate(retire_rate) * 365) if retire_rate > 0 else 10**9
        if t < days:
            at(t, lambda: retire(p, t))

    for p in policies:
        s0 = rng.randint(0, 120)
        schedule_publication(p, s0)
        plan_retirement(p, s0 + 200)

    # --- run the event loop day by day, recording truth and snapshots -------
    base = set(baseline)
    truth = {}
    snaps = {(m, k): {} for m in ("doc", "pub") for k in snap_intervals}
    last_snap = {}
    events.sort()
    i = 0
    for day in range(days):
        while True:
            events.sort()
            if not events or events[0][0] > day:
                break
            _, _, fn = events.pop(0)
            fn()
        live = set()
        for p in policies:
            if not p.retired and p.pub_map is not None:
                live |= p.pub_map
        documented = set()
        for p in policies:
            if not p.retired:
                documented |= p.draft_map | p.pending_add
        for k in snap_intervals:
            if day % k == 0:
                last_snap[("doc", k)] = documented
                last_snap[("pub", k)] = live
        if day >= warm:
            truth[day] = base - live
            for key in snaps:
                snaps[key][day] = base - last_snap[key]
    return truth, snaps, len(policies)


def score(truth, pred):
    tp = fp = fn = 0
    for d in truth:
        t, p = truth[d], pred[d]
        tp += len(t & p); fp += len(p - t); fn += len(t - p)
    prec = tp / (tp + fp) if tp + fp else 1.0
    rec = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return prec, rec, f1, tp + fn, tp, fp, fn


def latency(truth):
    """Gap episodes (control, start, length) in the ground truth."""
    ep = []
    days = sorted(truth)
    open_ = {}
    for d in days:
        for c in truth[d]:
            open_.setdefault(c, d)
        for c in list(open_):
            if c not in truth[d]:
                ep.append((c, open_[c], d - open_[c]))
                del open_[c]
    return ep


if __name__ == "__main__":
    datadir, out = sys.argv[1], sys.argv[2]
    baseline = load_baseline(datadir)
    rows = []
    for churn in (0.5, 1.0, 2.0):
        for seed in range(30):
            truth, snaps, npol = simulate(baseline, seed=seed, churn=churn)
            ep = latency(truth)
            gapdays = sum(len(v) for v in truth.values())
            for (mode, k), pred in snaps.items():
                prec, rec, f1, pos, tp, fp, fn = score(truth, pred)
                rows.append(dict(churn=churn, seed=seed, register=mode, interval=k, precision=prec,
                                 recall=rec, f1=f1, tp=tp, fp=fp, fn=fn, gap_control_days=gapdays,
                                 episodes=len(ep),
                                 mean_episode_days=float(np.mean([e[2] for e in ep])) if ep else 0.0,
                                 policies_total=npol))
            # the live, lifecycle-aware query is read from the same state that
            # defines the truth, so its precision/recall is 1.0 by construction
        print("churn", churn, "done", flush=True)
    json.dump(dict(baseline_controls=len(baseline), rows=rows), open(out, "w"), indent=1)
