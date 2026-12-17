"""Design simulation for the Couple Voice gate (reference model, not part of the app).

Two talkers in one room, each with a microphone. Compares a plain threshold gate with the
partner-aware gate specified in docs/plan/03-dsp-spec.md, using per-10-ms levels only.
It is the source of the numbers in docs/plan/appendix-b-simulation.md and the model that
crates/cv-sim ports to Rust. Needs Python 3 and numpy only.

    python3 gate_sim.py base     # coupling sweep, default parameters
    python3 gate_sim.py far      # the same for weak coupling (-35 and -30 dB)
    python3 gate_sim.py sweep    # margins, coupling percentile, hold and envelope window
    python3 gate_sim.py net      # report delay, jitter and loss against the wait time W
    python3 gate_sim.py fine     # coupling in small steps, to place the verdict limits
    python3 gate_sim.py scen     # the acceptance scenarios of 07-testing-and-validation.md
    python3 gate_sim.py stats    # own-level spread and thresholds behind the tables
    python3 gate_sim.py export > gate_vector.json   # per-frame test vector for the Rust gate

History: until 2026-12-17 the "loud" calibration scene was not louder than the normal one,
because speech() scaled the whole signal back to level_db. That made the plain threshold look
worse than it is. loud_db is now applied after the scaling. The talk-frame rule of the listener
analysis was aligned with the specification at the same time.
"""
import sys
from collections import deque

import numpy as np

FS = 16000  # levels do not depend on the sample rate, so the model runs at 16 kHz for speed
FR = 160    # 10 ms frame


def hpf(x, fc=100.0):
    X=np.fft.rfft(x); f=np.fft.rfftfreq(len(x),1/FS)
    H=(f/fc)**2/np.sqrt(1+(f/fc)**4)
    return np.fft.irfft(X*H, n=len(x)).astype(np.float32)


def speech(dur, seed, level_db=-26.0, loud_db=0.0, talk_frac=0.55):
    """speech-like: utterances of syllables; returns signal and per-frame activity (clean)"""
    r=np.random.default_rng(seed); n=int(dur*FS); env=np.zeros(n,np.float32); voiced=np.ones(n,bool)
    t=0.3+r.uniform(0,1.0)
    while t<dur-0.5:
        ulen=r.uniform(0.8,4.0); ugain=r.normal(0,2.5)
        te=min(t+ulen,dur-0.2); s=t
        while s<te:
            sl=r.uniform(0.12,0.28); g=ugain+r.normal(0,3.5)
            uv=r.random()<0.2
            if uv: g-=9
            a=int(s*FS); b=min(int((s+sl)*FS),n)
            k=np.arange(b-a)/max(1,(b-a))
            shape=np.sin(np.pi*k)**0.7
            env[a:b]=np.maximum(env[a:b],10**(g/20)*shape); voiced[a:b]=not uv
            s+=sl+ (r.uniform(0.0,0.06) if r.random()<0.8 else r.uniform(0.1,0.3))
        pause=r.exponential((1-talk_frac)/talk_frac*2.4)+0.35
        t=te+pause
    tt=np.arange(n)/FS
    f0=115+20*np.sin(2*np.pi*0.6*tt+r.uniform(0,6))+r.normal(0,1,n).cumsum()*0.002
    ph=2*np.pi*np.cumsum(f0)/FS
    car=np.zeros(n,np.float32)
    for h in range(1,26):
        f=115*h; w=1/(1+((f-600)/400)**2)+0.5/(1+((f-1700)/500)**2)+0.15/(1+((f-2800)/600)**2)
        car+= (w*np.sin(ph*h)).astype(np.float32)
    car/=np.sqrt(np.mean(car**2))
    nz=r.normal(0,1,n).astype(np.float32)
    x=env*np.where(voiced,car,nz)
    act_env=env.reshape(-1,FR).max(axis=1)
    x*= 10**((level_db+loud_db)/20)/np.sqrt(np.mean(x[env>0.05]**2)+1e-12)   # loud_db after the scaling, so it survives
    return x.astype(np.float32), act_env


def room_ir(c_db, rt60=0.4, drr_db=-3.0, delay_ms=5.0, seed=1):
    r=np.random.default_rng(seed); L=int(0.8*FS); h=np.zeros(L,np.float32)
    d=int(delay_ms*FS/1000); h[d]=1.0
    t=np.arange(L-d-32)/FS
    tail=r.normal(0,1,len(t))*np.exp(-6.908*t/rt60)
    tail*=np.sqrt(10**(-drr_db/10)/np.sum(tail**2))
    h[d+32:]+=tail.astype(np.float32)
    h*=np.sqrt(10**(c_db/10)/np.sum(h**2))
    return h


def conv(x,h):
    n=len(x)+len(h)-1; N=1<<(n-1).bit_length()
    return np.fft.irfft(np.fft.rfft(x,N)*np.fft.rfft(h,N),N)[:len(x)].astype(np.float32)


def flevel(x):
    p=(x.reshape(-1,FR).astype(np.float64)**2).mean(axis=1)
    return 10*np.log10(p+1e-12)


def envelope(rep_db, arrive_fr, nfr, W_fr, H_fr=15, rel_db_per_fr=0.6):
    """E[k]: at decision time of frame k (k+W), sliding max over reports that arrived within last H frames, then release"""
    E=np.full(nfr,-120.0); cur=-120.0
    # arrival (in frames, float) for report j; decision time for frame k is k+1+W (frame end + W)
    order=np.argsort(arrive_fr); arr=arrive_fr[order]; val=rep_db[order]
    lo=0; hi=0
    dq=deque()
    for k in range(nfr):
        now=k+1+W_fr
        while hi<len(arr) and arr[hi]<=now:
            while dq and dq[-1][1]<=val[hi]: dq.pop()
            dq.append((arr[hi],val[hi])); hi+=1
        while dq and dq[0][0]<=now-H_fr: dq.popleft()
        m=dq[0][1] if dq else -120.0
        cur=max(m,cur-rel_db_per_fr); E[k]=cur
    return E


def pct(x,q): return float(np.percentile(x,q)) if len(x) else float('nan')


def make_world(c_db, seed, rt60=0.4, own_level=-26.0, dur=180):
    r=np.random.default_rng(1000+seed); noise_db=-68.0
    h=room_ir(c_db, rt60=rt60, seed=5)
    def scene(d, a_kw, b_kw, s):
        n=int(d*FS)
        a=speech(d, s*7+1, **a_kw)[0] if a_kw is not None else np.zeros(n,np.float32)
        b=speech(d, s*7+2, **b_kw)[0] if b_kw is not None else np.zeros(n,np.float32)
        nA=r.normal(0,10**(noise_db/20),n).astype(np.float32); nB=r.normal(0,10**(noise_db/20),n).astype(np.float32)
        return flevel(hpf(a+conv(b,h)+nA)), flevel(hpf(b+conv(a,h)+nB))
    w={}
    w['sil']=scene(5,None,None,1)
    w['own']=scene(10,None,dict(level_db=own_level,talk_frac=0.9),2)
    w['a_norm']=scene(10,dict(level_db=-26.0,talk_frac=0.9),None,3)
    w['a_loud']=scene(6,dict(level_db=-26.0,loud_db=8.0,talk_frac=0.9),None,4)
    a,_=speech(dur, 9000+seed, level_db=-26.0, talk_frac=0.35)
    b,_=speech(dur, 9500+seed, level_db=own_level, talk_frac=0.35)
    blk=2*FS
    for i in range(0,len(a)-blk,blk):
        if r.random()<0.15: a[i:i+blk]*=10**(8/20)
    n=len(a)
    nB=r.normal(0,10**(noise_db/20),n).astype(np.float32); nA=r.normal(0,10**(noise_db/20),n).astype(np.float32)
    bleed=conv(a,h)
    w['LB']=flevel(hpf(b+bleed+nB)); w['LA']=flevel(hpf(a+conv(b,h)+nA)); w['Lbleed']=flevel(hpf(bleed)); w['Lown']=flevel(hpf(b))
    w['seed']=seed; w['c']=c_db
    return w


def reports(LA, r, net_ms, jit_ms, loss):
    n=len(LA); arr=np.arange(n)+1+(net_ms+r.exponential(jit_ms,n))/10.0
    keep=r.random(n)>=loss
    return LA[keep], arr[keep]


def run_max(x, win):
    out=np.copy(x)
    for o in range(1,win):
        out[o:]=np.maximum(out[o:], x[:-o])
    return out


def gate(L, P, t_noise, t_static, mode, M_open, M_keep, hyst, hold_fr, hold_partner_fr):
    n=len(L); g=np.zeros(n,bool); op=False; hold=0
    for k in range(n):
        if mode=='static':
            To=t_static; Tk=t_static-hyst; pa=False
        else:
            To=max(t_noise,P[k]+M_open); Tk=max(t_noise-hyst,P[k]+M_keep); pa=(P[k]+M_keep)>(t_noise-hyst)
        if not op:
            if L[k]>=To: op=True; hold=hold_partner_fr if pa else hold_fr
        else:
            if L[k]>=Tk: hold=hold_partner_fr if pa else hold_fr
            else:
                if pa: hold=min(hold,hold_partner_fr)
                hold-=1
                if hold<0: op=False
        g[k]=op
    return g


def evaluate(w, W_ms=20, net_ms=8.0, jit_ms=3.0, loss=0.0, M_open=4.0, M_keep=2.0, hyst=4.0, hold_fr=20, hold_partner_fr=4, chi_q=98, H_fr=15, keep=False):
    r=np.random.default_rng(77+w['seed']); W_fr=W_ms/10.0
    N90=pct(w['sil'][1],90); N99=pct(w['sil'][1],99)
    LBo=w['own'][1]; ref=pct(LBo,95)
    act=LBo>=max(N90+10, ref-25)
    own_p50=pct(LBo[act],50); own_p10=pct(LBo[act],10)
    own_peak_p10=pct(run_max(LBo,hold_fr)[act],10)
    deltas=[]; bl={}
    for name in ('a_norm','a_loud'):
        LA,LB=w[name]; rep,arr=reports(LA,r,net_ms,jit_ms,loss); E=envelope(rep,arr,len(LB),W_fr,H_fr=H_fr)
        talk=E>=max(pct(E,95)-25, -70.0)
        valid=talk&(LB>=N90+6)
        deltas.append((LB-E)[valid]); bl[name]=LB[talk]
    d=np.concatenate(deltas)
    C_hi=pct(d,chi_q) if len(d)>=50 else N99-pct(E[talk],95)
    C_p50=pct(d,50) if len(d)>=50 else float('nan')
    b95=pct(bl['a_loud'],95); b90=pct(bl['a_norm'],90)
    sep_worst=own_peak_p10-b95; sep_typ=own_p50-b90
    t_noise=N99+6
    lo=b95+3; hi=own_peak_p10-3
    t_static=max(N99+3, hi if lo>hi else min(max((b95+own_peak_p10)/2,lo),hi))
    LB=w['LB']; rep,arr=reports(w['LA'],r,net_ms,jit_ms,loss); E=envelope(rep,arr,len(LB),W_fr,H_fr=H_fr); P=E+C_hi
    Lown=w['Lown']; Lbleed=w['Lbleed']
    own_on=Lown>=own_p50-22; bleed_on=Lbleed>=N99+3
    idx=np.where(own_on)[0]; tail=np.zeros(len(LB),bool)
    for o in range(1,26):
        j=idx+o; j=j[j<len(LB)]; tail[j]=True
    e_b=10**(Lbleed/10); e_o=10**(Lown/10)
    out={}
    for mode in ('static','partner'):
        g=gate(LB,P,t_noise,t_static,mode,M_open,M_keep,hyst,hold_fr,hold_partner_fr)
        ob=bleed_on&~own_on; ob_nt=ob&~tail
        leak_fr=(g&ob_nt).sum()/max(1,ob_nt.sum())
        supp_all=10*np.log10((e_b[g&ob].sum()+1e-15)/(e_b[ob].sum()+1e-15))   # bleed passed while I am not talking (incl. hold tails)
        solo=own_on&~bleed_on; dt=own_on&bleed_on
        out[mode]=(100*leak_fr, supp_all, 100*(g&solo).sum()/max(1,solo.sum()), 100*(g&dt).sum()/max(1,dt.sum()),
                   100*e_o[g&dt].sum()/max(1e-15,e_o[dt].sum()), 100*e_o[g&own_on].sum()/max(1e-15,e_o[own_on].sum()))
    o=dict(C_hi=C_hi,C_p50=C_p50,sep_worst=sep_worst,sep_typ=sep_typ,t_static=t_static,t_noise=t_noise,N90=N90,N99=N99,
           own_peak_p10=own_peak_p10,own_p10=own_p10,own_p50=own_p50,b95=b95,res=out)
    if keep: o['L']=LB; o['E']=E
    return o


def show(c, variants, seeds=(0,1)):
    worlds=[make_world(c,s) for s in seeds]
    for tag,kw in variants:
        acc={'static':[],'partner':[]}; o=None
        for w in worlds:
            o=evaluate(w,**kw)
            for m in acc: acc[m].append(o['res'][m])
        for m in ('static','partner'):
            if m=='static' and tag!='base': continue
            v=np.mean(np.array(acc[m]),axis=0)
            print(f"{c:5.0f} | {o['C_p50']:5.1f} {o['C_hi']:5.1f} | {o['sep_worst']:4.1f} {o['sep_typ']:4.1f} | {m:7s} | {v[0]:6.2f}  {v[1]:7.1f} | {v[2]:5.1f} {v[3]:5.1f} {v[4]:5.1f} {v[5]:5.1f} | {tag}", flush=True)


HDR="coupl | C_p50  C_hi | sepW sepT | mode    | leak%fr bleed_dB | solo% dt%   dtE%  allE%  | variant"


def export_vector(c_db=-12.0, seed=0, seconds=60):
    """Per-frame input and expected gate state for the Rust gate test (task M6-T1).

    Levels are rounded to hundredths of a dB. Frames whose level sits within 0.01 dB of a threshold
    are moved by 0.03 dB, so that f32 and f64 arithmetic can never disagree about a decision.
    """
    M_open, M_keep, hyst, hold_fr, hold_partner_fr = 4.0, 2.0, 4.0, 20, 4
    o=evaluate(make_world(c_db, seed, dur=seconds), keep=True)
    cdb=lambda x: int(round(float(x)*100))
    L=np.clip(np.round(o['L']*100),-12000,0).astype(np.int64); E=np.clip(np.round(o['E']*100),-12000,0).astype(np.int64)
    C=cdb(o['C_hi']); tn=cdb(o['t_noise']); ts=cdb(o['t_static']); Mo=cdb(M_open); Mk=cdb(M_keep); hy=cdb(hyst)
    near=lambda a,b: np.abs(a-b)<=1
    for _ in range(50):
        P=E+C
        bad_E=near(P+Mk, tn-hy)
        bad_L=near(L,np.maximum(tn,P+Mo))|near(L,np.maximum(tn-hy,P+Mk))|near(L,P+Mo)|near(L,P+Mk)|near(L,tn)|near(L,tn-hy)|near(L,ts)|near(L,ts-hy)
        if not bad_E.any() and not bad_L.any(): break
        E[bad_E]+=3; L[bad_L]+=3
    else:
        raise SystemExit('could not move all frames away from the thresholds')
    Lf=L/100.0; Pf=(E+C)/100.0
    gp=gate(Lf,Pf,tn/100.0,ts/100.0,'partner',M_open,M_keep,hyst,hold_fr,hold_partner_fr)
    gs=gate(Lf,Pf,tn/100.0,ts/100.0,'static',M_open,M_keep,hyst,hold_fr,hold_partner_fr)
    bits=lambda g: ''.join('1' if v else '0' for v in g)
    arr=lambda a: '['+','.join(str(int(v)) for v in a)+']'
    print('{')
    print(' "about": "Reference vector for the gate logic of docs/plan/03-dsp-spec.md section 4.2. Made by docs/plan/reference/gate_sim.py export. Levels are hundredths of a dB. One entry per 10 ms frame.",')
    print(' "scenario": {"coupling_db": %g, "seed": %d, "seconds": %d, "link_ms": 8, "jitter_ms": 3, "w_ms": 20},' % (c_db, seed, seconds))
    print(' "params": {"t_noise_db": %.2f, "t_static_db": %.2f, "c_hi_db": %.2f, "m_open_db": %g, "m_keep_db": %g, "hyst_db": %g, "hold_ms": %d, "hold_partner_ms": %d},'
          % (tn/100.0, ts/100.0, C/100.0, M_open, M_keep, hyst, hold_fr*10, hold_partner_fr*10))
    print(' "frames": %d,' % len(L))
    print(' "opens": {"partner": %d, "static": %d},' % (int(np.sum(gp[1:]&~gp[:-1])+gp[0]), int(np.sum(gs[1:]&~gs[:-1])+gs[0])))
    print(' "l_cdb": %s,' % arr(L))
    print(' "e_cdb": %s,' % arr(E))
    print(' "open_partner": "%s",' % bits(gp))
    print(' "open_static": "%s"' % bits(gs))
    print('}')


def show_stats(couplings=(-25,-18,-12,-8), seeds=(0,1)):
    print("coupl seed |  N90    N99  | own_p50 own_p10 own_peak_p10 | p50-p10 p50-peak_p10 | bleed_p95 t_noise t_static | C_p50  C_hi  C_hi-C_p50")
    for c in couplings:
        for s in seeds:
            o=evaluate(make_world(c,s))
            print(f"{c:5.0f} {s:4d} | {o['N90']:6.1f} {o['N99']:6.1f} | {o['own_p50']:7.1f} {o['own_p10']:7.1f} {o['own_peak_p10']:12.1f} |"
                  f" {o['own_p50']-o['own_p10']:7.1f} {o['own_p50']-o['own_peak_p10']:12.1f} | {o['b95']:9.1f} {o['t_noise']:7.1f} {o['t_static']:8.1f} |"
                  f" {o['C_p50']:5.1f} {o['C_hi']:5.1f} {o['C_hi']-o['C_p50']:6.1f}", flush=True)

def show_fine(couplings=(-35,-32,-30,-29,-28,-27,-26,-25,-24,-22,-20,-18,-16,-15,-14,-13,-12,-10,-9,-8,-7,-6,-5), seeds=(0,1)):
    print("coupl | sepW  sepT | t_stat window | static: leak%  solo%  allE% | partner: leak%  solo%   dt%  dtE%  allE%")
    for c in couplings:
        rows=[]
        for s in seeds:
            o=evaluate(make_world(c,s))
            rows.append((o['sep_worst'],o['sep_typ'],o['t_static'],(o['own_peak_p10']-3)-(o['b95']+3))+o['res']['static']+o['res']['partner'])
        v=np.mean(np.array(rows),axis=0)
        print(f"{c:5.0f} | {v[0]:5.1f} {v[1]:5.1f} | {v[2]:6.1f} {v[3]:6.1f} | {v[4]:13.2f} {v[6]:6.1f} {v[9]:6.1f} |"
              f" {v[10]:14.2f} {v[12]:6.1f} {v[13]:5.1f} {v[14]:5.1f} {v[15]:6.1f}", flush=True)


def show_scenarios(seeds=(0,1,2)):
    """Reference values for the scenario table in 07-testing-and-validation.md section 3."""
    S=[('S1',-25,'partner',{}),('S2',-18,'partner',{}),('S3',-12,'partner',{}),('S4',-8,'partner',{}),
       ('S5 relaxed',-12,'partner',dict(chi_q=90,M_open=2,M_keep=0)),
       ('balanced',-12,'partner',dict(chi_q=95,M_open=3,M_keep=1)),
       ('S6 loss 5%',-12,'partner',dict(loss=0.05)),
       ('S7 15+-10 W30',-12,'partner',dict(net_ms=15,jit_ms=10,loss=0.02,W_ms=30)),
       ('S8 static',-18,'static',{}),
       ('S11 60+-20 W60',-12,'partner',dict(net_ms=60,jit_ms=20,W_ms=60))]
    worlds={}
    print(f"scenario        coupl | C_hi  | leak%fr         | own energy: all%          overlap%        (mean of seeds {list(seeds)}; worst seed in brackets)")
    for tag,c,mode,kw in S:
        if c not in worlds: worlds[c]=[make_world(c,s) for s in seeds]
        rows=[]; chi=[]
        for w in worlds[c]:
            o=evaluate(w,**kw); rows.append(o['res'][mode]); chi.append(o['C_hi'])
        a=np.array(rows); v=a.mean(axis=0)
        print(f"{tag:15s} {c:5.0f} | {np.mean(chi):5.1f} | {v[0]:5.2f} [{a[:,0].max():5.2f}] | {v[5]:6.1f} [{a[:,5].min():5.1f}]  {v[4]:6.1f} [{a[:,4].min():5.1f}]", flush=True)


if __name__=='__main__':
    which=sys.argv[1] if len(sys.argv)>1 else 'base'
    if which=='export':
        export_vector(); sys.exit(0)
    if which=='stats':
        show_stats(); sys.exit(0)
    if which=='fine':
        show_fine(); sys.exit(0)
    if which=='scen':
        show_scenarios(); sys.exit(0)
    print(HDR)
    if which=='base':
        for c in (-25,-18,-12,-8,-5): show(c,[('base',{})])
    elif which=='sweep':
        V=[('base',{}),
           ('M 2/0',dict(M_open=2,M_keep=0)),('M 6/3',dict(M_open=6,M_keep=3)),
           ('q90',dict(chi_q=90)),('q95',dict(chi_q=95)),('q99.5',dict(chi_q=99.5)),
           ('q90 M2/0',dict(chi_q=90,M_open=2,M_keep=0)),('q50 M4/2',dict(chi_q=50)),
           ('holdP 0',dict(hold_partner_fr=0)),('holdP 80ms',dict(hold_partner_fr=8)),('holdP 200ms',dict(hold_partner_fr=20)),
           ('H 80ms',dict(H_fr=8)),('H 250ms',dict(H_fr=25))]
        for c in (-18,-12): show(c,V)
    elif which=='far':
        for c in (-35,-30): show(c,[('base',{})])
    elif which=='net':
        V=[('base',{}),('lan W10',dict(net_ms=2,jit_ms=1,W_ms=10)),('loss5%',dict(loss=0.05)),
           ('wifi 15+-10 W20',dict(net_ms=15,jit_ms=10,loss=0.02,W_ms=20)),('wifi 15+-10 W30',dict(net_ms=15,jit_ms=10,loss=0.02,W_ms=30)),
           ('bad 30+-15 W20',dict(net_ms=30,jit_ms=15,loss=0.05,W_ms=20)),('bad 30+-15 W40',dict(net_ms=30,jit_ms=15,loss=0.05,W_ms=40)),
           ('late 60+-20 W20',dict(net_ms=60,jit_ms=20,W_ms=20)),('late 60+-20 W60',dict(net_ms=60,jit_ms=20,W_ms=60))]
        for c in (-12,): show(c,V)
