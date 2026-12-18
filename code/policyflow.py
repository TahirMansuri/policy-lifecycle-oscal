"""Reference implementation of the governed policy lifecycle.

The transition function mirrors PolicyLifecycle.tla (MUTANT = 0) action for
action, so that the reachable state space of this implementation can be
compared with the one TLC computes (see conformance.py).
"""
from __future__ import annotations
from dataclasses import dataclass, replace
from itertools import combinations
from typing import FrozenSet, Iterator, Tuple

DRAFT, REVIEW, APPROVAL, PUBLISHED, RETIRED = (
    "Draft", "Review", "Approval", "Published", "Retired")


@dataclass(frozen=True)
class PState:
    ver: int
    st: str
    author: str
    revs: FrozenSet[str]
    apps: FrozenSet[str]
    revOK: FrozenSet[str]
    appOK: FrozenSet[str]
    revDone: int
    content: int
    pub: Tuple[int, ...]
    log: Tuple[Tuple[int, str, str], ...]


@dataclass(frozen=True)
class Bounds:
    users: Tuple[str, ...]
    max_ver: int
    max_edits: int
    max_log: int


def nonempty_subsets(s):
    s = sorted(s)
    for k in range(1, len(s) + 1):
        for c in combinations(s, k):
            yield frozenset(c)


def initial_states(b: Bounds) -> Iterator[PState]:
    for a in b.users:
        yield PState(1, DRAFT, a, frozenset(), frozenset(), frozenset(),
                     frozenset(), 0, 0, tuple([-1] * b.max_ver), ())


def _log(s: PState, v: int, frm: str, to: str):
    return s.log + ((v, frm, to),)


def successors(s: PState, b: Bounds) -> Iterator[Tuple[str, PState]]:
    """All (action-label, next-state) pairs enabled in s."""
    U = b.users
    if s.st == DRAFT and s.content < b.max_edits:
        yield "Edit", replace(s, content=s.content + 1)
    if s.st == DRAFT:
        elig = [u for u in U if u != s.author]
        for R in nonempty_subsets(elig):
            for A in nonempty_subsets(elig):
                yield "Submit", replace(s, revs=R, apps=A, revOK=frozenset(),
                                        appOK=frozenset(), st=REVIEW,
                                        log=_log(s, s.ver, DRAFT, REVIEW))
    for u in U:
        if s.st == REVIEW and u in s.revs - s.revOK:
            ok = s.revOK | {u}
            if ok == s.revs:
                yield "ReviewApprove", replace(
                    s, revOK=ok, st=APPROVAL, revDone=s.ver,
                    log=_log(s, s.ver, REVIEW, APPROVAL))
            else:
                yield "ReviewApprove", replace(s, revOK=ok)
        if s.st == REVIEW and u in s.revs:
            yield "ReviewReject", replace(s, st=DRAFT,
                                          log=_log(s, s.ver, REVIEW, DRAFT))
        if s.st == APPROVAL and u in s.apps - s.appOK:
            ok = s.appOK | {u}
            if ok == s.apps:
                pub = list(s.pub)
                pub[s.ver - 1] = s.content
                yield "Approve", replace(
                    s, appOK=ok, st=PUBLISHED, pub=tuple(pub),
                    log=_log(s, s.ver, APPROVAL, PUBLISHED))
            else:
                yield "Approve", replace(s, appOK=ok)
        if s.st == APPROVAL and u in s.apps:
            yield "ApproveReject", replace(
                s, st=DRAFT, log=_log(s, s.ver, APPROVAL, DRAFT))
    if s.st == PUBLISHED and s.ver < b.max_ver:
        for a in U:
            yield "NewVersion", replace(
                s, ver=s.ver + 1, author=a, content=s.pub[s.ver - 1],
                st=DRAFT, revs=frozenset(), apps=frozenset(),
                revOK=frozenset(), appOK=frozenset(),
                log=_log(s, s.ver + 1, PUBLISHED, DRAFT))
    if s.st == PUBLISHED:
        yield "Retire", replace(s, st=RETIRED,
                                log=_log(s, s.ver, PUBLISHED, RETIRED))


def within_bounds(s: PState, b: Bounds) -> bool:
    return len(s.log) <= b.max_log


# --- run-time guards used by the workflow engine (same as P1-P4) ---------
def check_invariants(s: PState) -> list:
    bad = []
    if s.st in (PUBLISHED, RETIRED):
        if not (s.apps and s.appOK == s.apps and s.revs and
                s.revOK == s.revs and s.revDone == s.ver):
            bad.append("P1")
        if s.content != s.pub[s.ver - 1]:
            bad.append("P3")
    if s.author in (s.revs | s.apps):
        bad.append("P2")
    if not s.log:
        if not (s.st == DRAFT and s.ver == 1):
            bad.append("P4")
    else:
        if s.log[-1][2] != s.st or s.log[-1][0] != s.ver:
            bad.append("P4")
        if any(s.log[i][2] != s.log[i + 1][1] for i in range(len(s.log) - 1)):
            bad.append("P4")
    return bad
