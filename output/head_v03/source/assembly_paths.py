"""Rigid-body insertion trials for the specified bench assembly sequence."""
import itertools
import math
from build_head import (ARM, INDICES, SIDES, V, XPOS, copy_move, cyl, oriented)
from verify_head import VOL_TOL, bounds, overlap, union_bounds


def trial(name,moving,fixed,start,step=1.0):
    axis=next(i for i,x in enumerate(start) if x)
    length=start[axis]
    intervals=math.ceil(abs(length)/step)
    collisions=[]
    for m,shape in moving.items():
        bb=bounds(shape)
        ends=tuple(v+(length if j%3==axis else 0) for j,v in enumerate(bb))
        sweep=union_bounds(bb,ends)
        for n,target in fixed.items():
            other=bounds(target)
            if any(min(sweep[k+3],other[k+3])-max(sweep[k],other[k])<1.e-7 for k in range(3)):continue
            for t in range(intervals+1):
                u=1.-t/intervals
                d=length*u
                if min(bb[axis+3]+d,other[axis+3])-max(bb[axis]+d,other[axis])<1.e-7:continue
                shifted=copy_move(shape,*(v*u for v in start))
                vol=overlap(shifted,target)
                if vol>VOL_TOL:
                    collisions.append([m,n,round(d,3),round(vol,6)]);break
    return {"operation":name,"initial_offset_xyz_mm":list(start),"max_sample_spacing_mm":step,
            "collisions":collisions}


def assembly_paths(shapes,meta,basic,p):
    results=[]
    def parts(ch,keys):
        return {ch+"_"+k:shapes[ch+"_"+k] for k in keys}
    banks={}
    for side in SIDES:
        modules={}
        for i in INDICES:
            ch=side+str(i)
            s=parts(ch,["slider"]);g=parts(ch,["guide"]);y=parts(ch,["yoke"])
            results.append(trial(ch+" post into loose guide",s,g,(0,0,-36)))
            results.append(trial(ch+" independent post into loose guide",
                                {k:basic[k] for k in s},{k:basic[k] for k in g},(0,0,-36)))
            results.append(trial(ch+" lower yoke onto post",y,{**s,**g},(0,0,12)))
            bolt=parts(ch,["lower_bolt","lower_nut"])
            pack=parts(ch,["body","shaft","return_spring"])
            support={**s,**g,**y,**bolt}
            results.append(trial(ch+" stock actuator into open cage",pack,support,
                           (0,36 if side=="front" else -36,0)))
            upper=parts(ch,["follower"])
            spring=parts(ch,["drive_spring"])
            results.append(trial(ch+" drive spring on upper seat",spring,{**support,**pack},(0,0,36)))
            results.append(trial(ch+" follower through spring and into fork",upper,
                                 {**support,**pack,**spring},(0,0,36)))
            modules[i]={**support,**pack,**upper,**spring,**parts(ch,["fork_bolt","fork_nut"])}
        # Try the ordinary outer-to-centre order first. Store the verified order,
        # including lateral approach 13 mm high, then seating on the datums.
        sign=1 if side=="front" else -1
        bracket={side+"_bracket":shapes[side+"_bracket"]}
        chosen=None
        for order in itertools.permutations((1,2,3)):
            installed=bracket.copy();ops=[]
            for i in order:
                group=modules[i]
                offwall={k:copy_move(sh,y=.8*sign) for k,sh in group.items()}
                lifted={k:copy_move(sh,z=13) for k,sh in offwall.items()}
                approach=trial(f"{side}{i} approach bank 13 mm high",lifted,installed,(0,sign*30,0))
                if approach["collisions"]:break
                seat=trial(f"{side}{i} lower to shelf 0.8 mm off wall",offwall,installed,(0,0,13),.5)
                if seat["collisions"]:break
                press=trial(f"{side}{i} press onto dry back datum",group,installed,(0,.8*sign,0),.1)
                if press["collisions"]:break
                ops.extend([approach,seat,press]);installed.update(group)
            else:
                chosen=ops;break
        if chosen is None:
            # Set the three bench-assembled modules on a common rest-height jig.
            # The upright is approached and raised onto all three guides together.
            group={k:s for d in modules.values() for k,s in d.items()}
            offwall={k:copy_move(sh,y=.8*sign) for k,sh in group.items()}
            lifted={k:copy_move(sh,z=13) for k,sh in offwall.items()}
            chosen=[trial(side+" three pre-spaced modules approach bank",lifted,bracket,(0,sign*30,0)),
                    trial(side+" seat bank under pre-spaced modules",offwall,bracket,(0,0,13),.5),
                    trial(side+" press pre-spaced modules to dry back datum",group,bracket,(0,.8*sign,0),.1)]
        results.extend(chosen)
        banks[side]={**bracket,**{k:s for d in modules.values() for k,s in d.items()}}
    results.append(trial("bring back bank to front bank on open bench",banks["back"],banks["front"],(0,75,0)))
    fixed={**banks["front"],**banks["back"]}
    for ch in ("back3","back2","front2","front3","front1","back1"):
        pin=parts(ch,["pin"])
        results.append(trial(ch+" insert pin from underneath",pin,fixed,(0,0,-36),.5))
        fixed.update(pin)
        fixed.update(parts(ch,["glue_LIMIT"]))
    pg={"pin_guide":shapes["pin_guide"]}
    results.append(trial("raise pin guide over six seated pins before mounting the base",pg,fixed,(0,0,-75),.5))
    fixed.update(pg)
    die={k:shapes[k] for k in ("die_pedestal","die_REFERENCE")}
    results.append(trial("insert die and pedestal in X before adding paper",die,fixed,(50,0,0),.5))
    return results
