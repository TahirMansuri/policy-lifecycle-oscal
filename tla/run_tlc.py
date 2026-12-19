import subprocess, re, json, time, sys, os
JAR = os.path.abspath('../tools/tla2tools.jar')
def cfg(users, maxver, maxedits, maxlog, mutant, props=None):
    props = props or 'INVARIANTS TypeOK P1_ApprovedBeforePublish P2_SeparationOfDuty P3_Immutable P4_AuditComplete\nPROPERTIES P3_SnapshotStable P4_AppendOnly'
    u = ', '.join(f'u{i}' for i in range(1, users+1))
    return f"""SPECIFICATION Spec
CONSTANTS
  Users = {{{u}}}
  MaxVer = {maxver}
  MaxEdits = {maxedits}
  MaxLog = {maxlog}
  MUTANT = {mutant}
CONSTRAINT LogBound
CHECK_DEADLOCK FALSE
{props}
"""
def run(users, maxver, maxedits, maxlog, mutant, tag, props=None):
    name = f'MC_{tag}'
    open(f'{name}.cfg','w').write(cfg(users,maxver,maxedits,maxlog,mutant,props))
    t=time.time()
    p = subprocess.run(['java','-XX:+UseParallelGC','-cp',JAR,'tlc2.TLC','-workers','2','-config',f'{name}.cfg','-metadir',f'states_{tag}','PolicyLifecycle.tla'],capture_output=True,text=True)
    el=time.time()-t
    out=p.stdout
    open(f'out_{tag}.txt','w').write(out)
    m=re.search(r'(\d+) states generated, (\d+) distinct states found',out)
    viol=re.search(r'Error: (?:Invariant|Temporal properties|Action property) (\S+)? ?is violated|Error: (.*violated.*)',out)
    vname=None
    m2=re.search(r'Error: Invariant (\S+) is violated',out)
    if m2: vname=m2.group(1)
    else:
        m3=re.search(r'Error: Action property (\S+) of',out)
        if m3: vname=m3.group(1)
        elif 'Temporal properties were violated' in out or 'Action property' in out: vname='action-property'
    depth=re.search(r'The depth of the complete state graph search is (\d+)',out)
    trace=len(re.findall(r'^State \d+:',out,re.M))
    ok='Model checking completed. No error has been found.' in out
    return dict(tag=tag,users=users,maxver=maxver,maxedits=maxedits,maxlog=maxlog,mutant=mutant,
                generated=int(m.group(1)) if m else None, distinct=int(m.group(2)) if m else None,
                depth=int(depth.group(1)) if depth else None, ok=ok, violated=vname,
                trace_len=trace, seconds=round(el,2))
if __name__=='__main__':
    res=[]
    for (u,v,e,l) in [(3,2,1,8),(3,2,1,12),(3,3,1,12),(4,2,1,12),(4,3,1,14)]:
        r=run(u,v,e,l,0,f'base_u{u}_v{v}_l{l}'); print(r,flush=True); res.append(r)
    for m in [1,2,3,4,5,6]:
        r=run(3,2,1,12,m,f'mut{m}'); print(r,flush=True); res.append(r)
    PR={'P1':'INVARIANTS TypeOK P1_ApprovedBeforePublish','P2':'INVARIANTS TypeOK P2_SeparationOfDuty','P3':'INVARIANTS TypeOK P3_Immutable\nPROPERTIES P3_SnapshotStable','P4':'INVARIANTS TypeOK P4_AuditComplete\nPROPERTIES P4_AppendOnly','P4a':'INVARIANTS TypeOK P4_AuditComplete','P4b':'INVARIANTS TypeOK\nPROPERTIES P4_AppendOnly'}
    matrix=[]
    for m in [1,2,3,4,5,6]:
        for k,v in PR.items():
            r=run(3,2,1,12,m,f'mx{m}_{k}',v); r['prop']=k; matrix.append(r); print(m,k,r['ok'],r['violated'],r['trace_len'],flush=True)
    json.dump({'runs':res,'matrix':matrix},open('../results_tlc.json','w'),indent=1)
