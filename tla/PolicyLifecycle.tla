--------------------------- MODULE PolicyLifecycle ---------------------------
(***************************************************************************)
(* Lifecycle of one governed policy across versions: Draft -> Review ->    *)
(* Approval -> Published -> (NewVersion -> Draft | Retired).               *)
(* MUTANT selects a seeded design fault (0 = correct design).              *)
(***************************************************************************)
EXTENDS Integers, Sequences, FiniteSets

CONSTANTS Users, MaxVer, MaxEdits, MaxLog, MUTANT

States == {"Draft", "Review", "Approval", "Published", "Retired"}

VARIABLES ver, st, author, revs, apps, revOK, appOK, revDone,
          content, pub, log

vars == <<ver, st, author, revs, apps, revOK, appOK, revDone,
          content, pub, log>>

NonEmptySubsets(S) == (SUBSET S) \ {{}}
Eligible == IF MUTANT = 2 THEN Users ELSE Users \ {author}

Logged(v, from, to) ==
    log' = Append(log, <<v, from, to>>)

TypeOK ==
    /\ ver \in 1..MaxVer
    /\ st \in States
    /\ author \in Users
    /\ revs \subseteq Users /\ apps \subseteq Users
    /\ revOK \subseteq revs /\ appOK \subseteq apps
    /\ revDone \in 0..MaxVer
    /\ content \in 0..MaxEdits
    /\ pub \in [1..MaxVer -> -1..MaxEdits]

Init ==
    /\ ver = 1 /\ st = "Draft"
    /\ author \in Users
    /\ revs = {} /\ apps = {} /\ revOK = {} /\ appOK = {}
    /\ revDone = 0 /\ content = 0
    /\ pub = [v \in 1..MaxVer |-> -1]
    /\ log = <<>>

Edit ==
    /\ (st = "Draft" \/ (MUTANT = 3 /\ st = "Published"))
    /\ content < MaxEdits
    /\ content' = content + 1
    /\ UNCHANGED <<ver, st, author, revs, apps, revOK, appOK, revDone, pub, log>>

Submit(R, A) ==
    /\ st = "Draft"
    /\ revs' = R /\ apps' = A /\ revOK' = {} /\ appOK' = {}
    /\ st' = "Review"
    /\ UNCHANGED <<ver, author, revDone, content, pub>>
    /\ Logged(ver, "Draft", "Review")

ReviewApprove(u) ==
    /\ st = "Review" /\ u \in revs \ revOK
    /\ revOK' = revOK \cup {u}
    /\ IF revOK' = revs
         THEN /\ st' = "Approval" /\ revDone' = ver
              /\ Logged(ver, "Review", "Approval")
         ELSE UNCHANGED <<st, revDone, log>>
    /\ UNCHANGED <<ver, author, revs, apps, appOK, content, pub>>

ReviewReject(u) ==
    /\ st = "Review" /\ u \in revs
    /\ st' = "Draft"
    /\ UNCHANGED <<ver, author, revs, apps, revOK, appOK, revDone, content, pub>>
    /\ Logged(ver, "Review", "Draft")

Approve(u) ==
    /\ st = "Approval" /\ u \in apps \ appOK
    /\ appOK' = appOK \cup {u}
    /\ IF appOK' = apps
         THEN /\ st' = "Published" /\ pub' = [pub EXCEPT ![ver] = content]
              /\ Logged(ver, "Approval", "Published")
         ELSE UNCHANGED <<st, pub, log>>
    /\ UNCHANGED <<ver, author, revs, apps, revOK, revDone, content>>

ApproveReject(u) ==
    /\ st = "Approval" /\ u \in apps
    /\ st' = "Draft"
    /\ UNCHANGED <<ver, author, revs, apps, revOK, appOK, revDone, content, pub>>
    /\ Logged(ver, "Approval", "Draft")

\* Mutant 1: the first reviewer sign-off publishes, skipping the
\* remaining reviews and the whole approval stage.
SkipApproval ==
    /\ MUTANT = 1 /\ st = "Review" /\ revOK # {}
    /\ st' = "Published" /\ pub' = [pub EXCEPT ![ver] = content]
    /\ UNCHANGED <<ver, author, revs, apps, revOK, appOK, revDone, content>>
    /\ Logged(ver, "Review", "Published")

NewVersion(a) ==
    /\ st = "Published" /\ ver < MaxVer
    /\ ver' = ver + 1 /\ author' = a
    /\ content' = pub[ver]
    \* Mutant 5: re-version jumps straight to Approval, reusing old reviewers.
    /\ IF MUTANT = 5
         THEN /\ st' = "Approval" /\ appOK' = {}
              /\ UNCHANGED <<revs, apps, revOK>>
              /\ Logged(ver + 1, "Published", "Approval")
         ELSE /\ st' = "Draft" /\ revs' = {} /\ apps' = {}
              /\ revOK' = {} /\ appOK' = {}
              /\ Logged(ver + 1, "Published", "Draft")
    /\ UNCHANGED <<revDone, pub>>

Retire ==
    /\ st = "Published"
    /\ st' = "Retired"
    /\ UNCHANGED <<ver, author, revs, apps, revOK, appOK, revDone, content, pub>>
    \* Mutant 4: retirement is not written to the audit log.
    /\ IF MUTANT = 4 THEN UNCHANGED log ELSE Logged(ver, "Published", "Retired")

\* Mutant 6 (proposed by the author): audit-history tampering. A past
\* rejected review (Draft->Review followed by Review->Draft) is silently
\* removed from the log; every other variable is untouched.
TamperLog ==
    /\ MUTANT = 6
    /\ \E i \in 1..(Len(log) - 1) :
          /\ log[i][2] = "Draft" /\ log[i][3] = "Review"
          /\ log[i+1][2] = "Review" /\ log[i+1][3] = "Draft"
          /\ log' = SubSeq(log, 1, i - 1) \o SubSeq(log, i + 2, Len(log))
    /\ UNCHANGED <<ver, st, author, revs, apps, revOK, appOK, revDone, content, pub>>

Next ==
    \/ TamperLog
    \/ Edit
    \/ \E R \in NonEmptySubsets(Eligible), A \in NonEmptySubsets(Eligible) : Submit(R, A)
    \/ \E u \in Users : ReviewApprove(u) \/ ReviewReject(u)
                        \/ Approve(u) \/ ApproveReject(u)
    \/ SkipApproval
    \/ \E a \in Users : NewVersion(a)
    \/ Retire

Spec == Init /\ [][Next]_vars

LogBound == Len(log) <= MaxLog

(* P1: a version is published only after every assigned reviewer and every *)
(* assigned approver of that same version has signed off.                 *)
P1_ApprovedBeforePublish ==
    st \in {"Published", "Retired"} =>
        /\ apps # {} /\ appOK = apps
        /\ revs # {} /\ revOK = revs
        /\ revDone = ver

(* P2: separation of duty - the author never reviews or approves.         *)
P2_SeparationOfDuty ==
    author \notin (revs \cup apps)

(* P3a: the live published text equals the approved snapshot.             *)
P3_Immutable ==
    st \in {"Published", "Retired"} => content = pub[ver]

(* P3b (action property): an approved snapshot is never overwritten.      *)
P3_SnapshotStable ==
    [][\A v \in 1..MaxVer : pub[v] # -1 => pub'[v] = pub[v]]_vars

(* P4: the audit log records every state change, in order.                *)
P4_AuditComplete ==
    IF log = <<>> THEN st = "Draft" /\ ver = 1
    ELSE /\ log[Len(log)][3] = st
         /\ log[Len(log)][1] = ver
         /\ \A i \in 1..Len(log)-1 : log[i][3] = log[i+1][2]

(* P4b (action property): the audit log is append-only - every step     *)
(* either leaves it unchanged or extends it; earlier records never change. *)
P4_AppendOnly ==
    [][Len(log') >= Len(log) /\ SubSeq(log', 1, Len(log)) = log]_vars

=============================================================================
