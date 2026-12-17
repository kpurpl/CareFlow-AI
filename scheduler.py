"""Deterministic staffing optimizer for fictional data. Never clinical advice."""
from collections import Counter
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix
import numpy as np

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
SHIFTS = ["Morning", "Evening", "Night"]
HOURS = 8
ROLES = ["RN", "CNA"]

def demo_staff():
    people = [
        ("Ava Chen","RN","Morning"),("Jordan Lee","RN","Night"),
        ("Maya Patel","RN","Evening"),("Lucas Reed","RN","Morning"),
        ("Sofia Park","RN","Night"),("Noah Brooks","RN","Evening"),
        ("Isabel Cruz","CNA","Morning"),("Ethan Shaw","CNA","Night"),
        ("Mia Rivera","CNA","Evening"),("Oliver King","CNA","Morning"),
        ("Amara Davis","CNA","Night"),("Leo Martin","CNA","Evening")
    ]
    return [dict(id=f"S{i+1:02}",name=n,role=r,preferred=p,max_shifts=5,
                 unavailable=[(i+2)%7]) for i,(n,r,p) in enumerate(people)]

def demo_slots():
    return [dict(id=f"{d}-{s}-{r}", day=d, shift=s,role=r)
            for d in range(7) for s in SHIFTS for r in ROLES]

def eligible(person, slot):
    return person["role"] == slot["role"] and slot["day"] not in person["unavailable"]

def start(slot):
    # 07–15, 15–23, 23–07 next day (relative to Monday).
    return slot["day"]*24 + 7 + SHIFTS.index(slot["shift"])*8

def conflict(a,b):
    return a["day"] == b["day"] or abs(start(a)-start(b)) < 18 # 8h shift + 10h rest

def validate(staff,slots,schedule):
    people={p["id"]:p for p in staff}
    slotmap={s["id"]:s for s in slots}
    by_person={}
    problems=[]
    for sid,pid in schedule.items():
        if sid not in slotmap or pid not in people:
            problems.append(f"Unknown assignment: {sid} / {pid}")
            continue
        p,s=people[pid],slotmap[sid]
        if not eligible(p,s): problems.append(f"Ineligible: {sid} / {pid}")
        by_person.setdefault(pid,[]).append(s)
    for pid, assigned in by_person.items():
        if len(assigned)>people[pid]["max_shifts"]: problems.append(f"Weekly limit: {pid}")
        for i,a in enumerate(assigned):
            for b in assigned[i+1:]:
                if conflict(a,b): problems.append(f"Rest or same-day conflict: {pid}")
    return problems

def optimize(staff, slots):
    """Maximize coverage, then prefer requested shifts and spread workload."""
    pairs=[(i,j) for i,p in enumerate(staff) for j,s in enumerate(slots) if eligible(p,s)]
    n=len(pairs)
    if not n: return {}
    # Incremental load variables make successive assignments more expensive.
    load=[(i,k) for i,p in enumerate(staff) for k in range(p["max_shifts"])]
    rows=[]; lower=[]; upper=[]
    def add(coeff, lo, hi):
        rows.append(coeff); lower.append(lo); upper.append(hi)
    for j in range(len(slots)):
        add({a:1 for a,(_,q) in enumerate(pairs) if q==j},0,1)
    for i,p in enumerate(staff):
        indices=[a for a,(q,_) in enumerate(pairs) if q==i]
        coeff={a:1 for a in indices}
        coeff.update({n+b:-1 for b,(q,_) in enumerate(load) if q==i})
        add(coeff,0,0)
        for t,a in enumerate(indices):
            for b in indices[t+1:]:
                if conflict(slots[pairs[a][1]],slots[pairs[b][1]]):
                    add({a:1,b:1},0,1)
    matrix=lil_matrix((len(rows),n+len(load)),dtype=float)
    for i,row in enumerate(rows):
        for j,v in row.items(): matrix[i,j]=v
    # Large coverage reward dominates every softer preference combined.
    reward=1+len(load)*10
    costs=[-reward+(0 if staff[i]["preferred"]==slots[j]["shift"] else 3) for i,j in pairs]
    costs.extend(k*2 for _,k in load)
    result=milp(np.array(costs,dtype=float),integrality=np.ones(len(costs)),
                bounds=Bounds(0,1),constraints=LinearConstraint(matrix.tocsr(),lower,upper),
                options={"time_limit":10})
    if result.x is None: raise RuntimeError("No feasible solver result. Please retry.")
    schedule={slots[j]["id"]:staff[i]["id"] for k,(i,j) in enumerate(pairs) if result.x[k]>.5}
    if validate(staff,slots,schedule): raise RuntimeError("Schedule failed validation.")
    return schedule

def replacements(staff,slots,schedule,slot_id,exclude=None):
    if slot_id in schedule: return []
    slot=next(s for s in slots if s["id"]==slot_id)
    counts=Counter(schedule.values())
    options=[]
    for p in staff:
        pid=p["id"]
        if pid==exclude or not eligible(p,slot): continue
        candidate={**schedule,slot_id:pid}
        if validate(staff,slots,candidate): continue
        options.append(dict(id=pid,name=p["name"],hours=(counts[pid]+1)*HOURS,
                            preferred=p["preferred"]==slot["shift"],
                            reason="Qualified, available, within demo hours and rest limits"))
    return sorted(options,key=lambda x:(not x["preferred"],x["hours"],x["name"]))
