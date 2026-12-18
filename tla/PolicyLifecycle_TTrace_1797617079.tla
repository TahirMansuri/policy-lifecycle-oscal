---- MODULE PolicyLifecycle_TTrace_1797617079 ----
EXTENDS Sequences, TLCExt, Toolbox, Naturals, TLC, PolicyLifecycle, PolicyLifecycle_TEConstants

_expression ==
    LET PolicyLifecycle_TEExpression == INSTANCE PolicyLifecycle_TEExpression
    IN PolicyLifecycle_TEExpression!expression
----

_trace ==
    LET PolicyLifecycle_TETrace == INSTANCE PolicyLifecycle_TETrace
    IN PolicyLifecycle_TETrace!trace
----

_inv ==
    ~(
        TLCGet("level") = Len(_TETrace)
        /\
        st = ("Published")
        /\
        ver = (2)
        /\
        revs = ({u1})
        /\
        log = (<<<<1, "Draft", "Review">>, <<1, "Review", "Approval">>, <<1, "Approval", "Published">>, <<2, "Published", "Approval">>, <<2, "Approval", "Published">>>>)
        /\
        appOK = ({u1})
        /\
        author = (u1)
        /\
        revOK = ({u1})
        /\
        revDone = (1)
        /\
        pub = (<<0, 0>>)
        /\
        content = (0)
        /\
        apps = ({u1})
    )
----

_init ==
    /\ pub = _TETrace[1].pub
    /\ appOK = _TETrace[1].appOK
    /\ st = _TETrace[1].st
    /\ content = _TETrace[1].content
    /\ ver = _TETrace[1].ver
    /\ apps = _TETrace[1].apps
    /\ revOK = _TETrace[1].revOK
    /\ author = _TETrace[1].author
    /\ revDone = _TETrace[1].revDone
    /\ revs = _TETrace[1].revs
    /\ log = _TETrace[1].log
----

_next ==
    /\ \E i,j \in DOMAIN _TETrace:
        /\ \/ /\ j = i + 1
              /\ i = TLCGet("level")
        /\ pub  = _TETrace[i].pub
        /\ pub' = _TETrace[j].pub
        /\ appOK  = _TETrace[i].appOK
        /\ appOK' = _TETrace[j].appOK
        /\ st  = _TETrace[i].st
        /\ st' = _TETrace[j].st
        /\ content  = _TETrace[i].content
        /\ content' = _TETrace[j].content
        /\ ver  = _TETrace[i].ver
        /\ ver' = _TETrace[j].ver
        /\ apps  = _TETrace[i].apps
        /\ apps' = _TETrace[j].apps
        /\ revOK  = _TETrace[i].revOK
        /\ revOK' = _TETrace[j].revOK
        /\ author  = _TETrace[i].author
        /\ author' = _TETrace[j].author
        /\ revDone  = _TETrace[i].revDone
        /\ revDone' = _TETrace[j].revDone
        /\ revs  = _TETrace[i].revs
        /\ revs' = _TETrace[j].revs
        /\ log  = _TETrace[i].log
        /\ log' = _TETrace[j].log

\* Uncomment the ASSUME below to write the states of the error trace
\* to the given file in Json format. Note that you can pass any tuple
\* to `JsonSerialize`. For example, a sub-sequence of _TETrace.
    \* ASSUME
    \*     LET J == INSTANCE Json
    \*         IN J!JsonSerialize("PolicyLifecycle_TTrace_1797617079.json", _TETrace)

=============================================================================

 Note that you can extract this module `PolicyLifecycle_TEExpression`
  to a dedicated file to reuse `expression` (the module in the 
  dedicated `PolicyLifecycle_TEExpression.tla` file takes precedence 
  over the module `PolicyLifecycle_TEExpression` below).

---- MODULE PolicyLifecycle_TEExpression ----
EXTENDS Sequences, TLCExt, Toolbox, Naturals, TLC, PolicyLifecycle, PolicyLifecycle_TEConstants

expression == 
    [
        \* To hide variables of the `PolicyLifecycle` spec from the error trace,
        \* remove the variables below.  The trace will be written in the order
        \* of the fields of this record.
        pub |-> pub
        ,appOK |-> appOK
        ,st |-> st
        ,content |-> content
        ,ver |-> ver
        ,apps |-> apps
        ,revOK |-> revOK
        ,author |-> author
        ,revDone |-> revDone
        ,revs |-> revs
        ,log |-> log
        
        \* Put additional constant-, state-, and action-level expressions here:
        \* ,_stateNumber |-> _TEPosition
        \* ,_pubUnchanged |-> pub = pub'
        
        \* Format the `pub` variable as Json value.
        \* ,_pubJson |->
        \*     LET J == INSTANCE Json
        \*     IN J!ToJson(pub)
        
        \* Lastly, you may build expressions over arbitrary sets of states by
        \* leveraging the _TETrace operator.  For example, this is how to
        \* count the number of times a spec variable changed up to the current
        \* state in the trace.
        \* ,_pubModCount |->
        \*     LET F[s \in DOMAIN _TETrace] ==
        \*         IF s = 1 THEN 0
        \*         ELSE IF _TETrace[s].pub # _TETrace[s-1].pub
        \*             THEN 1 + F[s-1] ELSE F[s-1]
        \*     IN F[_TEPosition - 1]
    ]

=============================================================================



Parsing and semantic processing can take forever if the trace below is long.
 In this case, it is advised to uncomment the module below to deserialize the
 trace from a generated binary file.

\*
\*---- MODULE PolicyLifecycle_TETrace ----
\*EXTENDS IOUtils, TLC, PolicyLifecycle, PolicyLifecycle_TEConstants
\*
\*trace == IODeserialize("PolicyLifecycle_TTrace_1797617079.bin", TRUE)
\*
\*=============================================================================
\*

---- MODULE PolicyLifecycle_TETrace ----
EXTENDS TLC, PolicyLifecycle, PolicyLifecycle_TEConstants

trace == 
    <<
    ([st |-> "Draft",ver |-> 1,revs |-> {},log |-> <<>>,appOK |-> {},author |-> u2,revOK |-> {},revDone |-> 0,pub |-> <<-1, -1>>,content |-> 0,apps |-> {}]),
    ([st |-> "Review",ver |-> 1,revs |-> {u1},log |-> <<<<1, "Draft", "Review">>>>,appOK |-> {},author |-> u2,revOK |-> {},revDone |-> 0,pub |-> <<-1, -1>>,content |-> 0,apps |-> {u1}]),
    ([st |-> "Approval",ver |-> 1,revs |-> {u1},log |-> <<<<1, "Draft", "Review">>, <<1, "Review", "Approval">>>>,appOK |-> {},author |-> u2,revOK |-> {u1},revDone |-> 1,pub |-> <<-1, -1>>,content |-> 0,apps |-> {u1}]),
    ([st |-> "Published",ver |-> 1,revs |-> {u1},log |-> <<<<1, "Draft", "Review">>, <<1, "Review", "Approval">>, <<1, "Approval", "Published">>>>,appOK |-> {u1},author |-> u2,revOK |-> {u1},revDone |-> 1,pub |-> <<0, -1>>,content |-> 0,apps |-> {u1}]),
    ([st |-> "Approval",ver |-> 2,revs |-> {u1},log |-> <<<<1, "Draft", "Review">>, <<1, "Review", "Approval">>, <<1, "Approval", "Published">>, <<2, "Published", "Approval">>>>,appOK |-> {},author |-> u1,revOK |-> {u1},revDone |-> 1,pub |-> <<0, -1>>,content |-> 0,apps |-> {u1}]),
    ([st |-> "Published",ver |-> 2,revs |-> {u1},log |-> <<<<1, "Draft", "Review">>, <<1, "Review", "Approval">>, <<1, "Approval", "Published">>, <<2, "Published", "Approval">>, <<2, "Approval", "Published">>>>,appOK |-> {u1},author |-> u1,revOK |-> {u1},revDone |-> 1,pub |-> <<0, 0>>,content |-> 0,apps |-> {u1}])
    >>
----


=============================================================================

---- MODULE PolicyLifecycle_TEConstants ----
EXTENDS PolicyLifecycle

CONSTANTS u1, u2, u3

=============================================================================

---- CONFIG PolicyLifecycle_TTrace_1797617079 ----
CONSTANTS
    Users = { u1 , u2 , u3 }
    MaxVer = 2
    MaxEdits = 1
    MaxLog = 12
    MUTANT = 5
    u1 = u1
    u2 = u2
    u3 = u3

INVARIANT
    _inv

CHECK_DEADLOCK
    \* CHECK_DEADLOCK off because of PROPERTY or INVARIANT above.
    FALSE

INIT
    _init

NEXT
    _next

CONSTANT
    _TETrace <- _trace

ALIAS
    _expression
=============================================================================
\* Generated on Fri Dec 18 23:34:40 IST 2026