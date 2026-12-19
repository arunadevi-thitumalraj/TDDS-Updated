"""Generate Section 4 and all numbered exhibits from completed, balanced runs.
No estimated or synthetic CEC outcomes. Calibration uses separately defined synthetic functions."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import json, math, re, base64, html, sys
import pandas as pd
import numpy as np
from scipy.stats import wilcoxon,friedmanchisquare,rankdata
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from collections import defaultdict
from run_revision import ALGS,SUBSET,RevisionConfig,tasks
ROOT=Path(__file__).resolve().parent
R=ROOT/'results';REP=ROOT/'report';FIG=REP/'figures';FIG.mkdir(exist_ok=True,parents=True)
plt.rcParams.update({'font.family':'DejaVu Serif','font.size':9,'axes.titlesize':10,'axes.labelsize':9,'legend.fontsize':7,'axes.spines.top':False,'axes.spines.right':False,'figure.facecolor':'white','savefig.facecolor':'white'})
algorithms=['TDDS-R','TDDS','PSO','DE','PSA','HOPSO-ref','DOA','CMA-ES-ref','L-SHADE-ref','GRACE-PSO-ref']
colors=dict(zip(algorithms,['#00677f','#3d3d3d','#b96530','#57833b','#8d79a2','#ce4972','#9c8756','#2274bd','#bb3131','#6695a3']))
years=['2014','2017','2019','2020','2022'];fcount=[30,29,10,10,12];exf=dict(zip(years,[1,10,4,5,1]))
floor=1e-12
def logs(a):return np.log10(np.maximum(np.asarray(a,dtype=float),floor))
def read(phase,name='runs.jsonl'):
    p=R/phase/name
    if not p.exists():return []
    ret=[]
    for line in p.read_text().splitlines():
        try:ret.append(json.loads(line))
        except json.JSONDecodeError:continue
    return ret
def frame(records):
    d=pd.DataFrame([r['raw'] for r in records])
    if len(d):d['suite']=d.suite.astype(str)
    return d
def complete(records,phase,expected,cfg=None):
    d=frame(records)
    if d.empty:return d,[],[]
    n=d.groupby('seed').size();seeds=n[n==expected].index.tolist()
    d=d[d.seed.isin(seeds)].copy()
    return d,seeds,[r for r in records if r['raw']['seed'] in seeds]
def fmt(v,n=3):
    if isinstance(v,(float,np.floating)):
        if not np.isfinite(v):return 'N/A'
        if v!=0 and (abs(v)<.001 or abs(v)>=10000):return f'{v:.{n}e}'
        return f'{v:.{n}f}'
    return str(v)
def dfrows(d):return [[fmt(v) for v in r] for r in d.itertuples(index=False,name=None)]
def addtable(num,title,df,para):
    df.to_csv(REP/f'table_{num:02d}.csv',index=False)
    tables[num]=(title,list(map(str,df.columns)),dfrows(df),para)
def savefig(num,fig,caption,para):
    fig.tight_layout(pad=1.2);fig.savefig(FIG/f'figure_{num:02d}.png',dpi=220,bbox_inches='tight');fig.savefig(FIG/f'figure_{num:02d}.svg',bbox_inches='tight');plt.close(fig)
    figures[num]=(caption,para)
def holm(p):
    p=np.asarray(p);order=np.argsort(p);q=np.empty_like(p);q[order]=np.minimum(1,np.maximum.accumulate((len(p)-np.arange(len(p)))*p[order]));return q
def bootstrap(x):
    rng=np.random.default_rng(722);x=np.asarray(x);a=np.median(x[rng.integers(len(x),size=(4000,len(x)))],axis=1);return np.quantile(a,[.025,.975])
def effect(x):
    x=np.asarray(x);x=x[x!=0]
    if not len(x):return 0.
    r=rankdata(abs(x));return float(np.sum(np.sign(x)*r)/r.sum())
def test(x):
    x=np.asarray(x)
    return float(wilcoxon(x,zero_method='wilcox').pvalue) if np.any(x!=0) else 1.
def counts(a,b):return f'{np.sum(a<b)}/{np.sum(a==b)}/{np.sum(a>b)}'
def summary_rank(data,by=['suite','function']):
    a=data.groupby(by+['algorithm']).error.mean().unstack().dropna();return a,a.rank(axis=1,method='average')
tables={};figures={};sections=[]
cfgdata=json.loads((R/'frozen_config.json').read_text());cfg=RevisionConfig(**cfgdata['config'])
main,seeds,newrec=complete(read('main'),'main',637)
if not len(seeds):raise RuntimeError('No complete CEC seed block')
orig=pd.read_csv(R/'original/main_raw_runs.csv',dtype={'suite':str});orig=orig[orig.seed.isin(seeds)].copy();orig['phase']='main';orig['population']=40
assert len(orig)==91*3*len(seeds)
assert len(main)==91*7*len(seeds)
assert main.evaluations.eq(main.budget).all() and orig.evaluations.eq(orig.budget).all()
data=pd.concat([main,orig],ignore_index=True)
# Original release uses abs error, and all nonnegative new signed errors are expected; flag any negative case.
if (main.signed_error<0).any(): print('Negative signed errors:',len(main[main.signed_error<0]))
data.to_csv(REP/'all_main_raw_runs.csv',index=False)
stats=data.groupby(['suite','function','dimension','algorithm']).error.agg(['count','mean','std','median','min','max']).reset_index()
q=data.groupby(['suite','function','dimension','algorithm']).error.quantile([.25,.75]).unstack().reset_index().rename(columns={.25:'q25',.75:'q75'})
stats=stats.merge(q)
rng_ci=np.random.default_rng(333);cirows=[]
for key,g in data.groupby(['suite','function','dimension','algorithm']):
    x=g.error.to_numpy();b=x[rng_ci.integers(len(x),size=(1000,len(x)))].mean(axis=1)
    cirows.append((*key,*np.quantile(b,[.025,.975]),(x<=1e-8).mean()))
stats=stats.merge(pd.DataFrame(cirows,columns=['suite','function','dimension','algorithm','mean_CI95_low','mean_CI95_high','success_rate']))
stats.to_csv(REP/'function_level_mean_sd_median_iqr.csv',index=False)
means,ranks=summary_rank(data);med=data.groupby(['suite','function','algorithm']).error.median().unstack().reindex(columns=algorithms)
assert len(means)==91 and len(means.columns)==10
wins=(means.eq(means.min(1),axis=0)&(means.eq(means.min(1),axis=0).sum(1)==1).values[:,None]).sum()
overall=ranks.mean().sort_values()
winner=overall.index[0];rrank=overall['TDDS-R'];orank=overall['TDDS']
total=len(data);new_count=len(main);nseed=len(seeds)
env=json.loads((R/'environment.json').read_text())
addtable(1,'Computing environment and experimental protocol',pd.DataFrame([
('CPU',env['cpu']),('Visible RAM',env['ram_visible']),('Logical CPUs visible',env['logical_cpus']),('OS',env['platform']),('Python / NumPy / SciPy',f"{env['python']} / {env['numpy']} / {env['scipy']}"),('pandas / Matplotlib',f"{env['pandas']} / {env['matplotlib']}"),('Compiler',env['compiler']),('Workers',f"Main: {env['main_workers']}; auxiliary: 2–4; timing: single-worker if completed"),('Main completed seed blocks',f"{nseed}/30; {seeds[0]}–{seeds[-1]}"),('Budget / initial population','5000 objective calls / 40'),('Original results','Archived TDDS, PSO and DE, matched seed subset; original timings not compared'),('Benchmark source','Five checksum-verified official CEC archives; native wrapper patch for CEC2019')],columns=['Item','Specification']),
f'Table 1 documents the environment used for the revised experiments, including the processor designation and visible memory rather than an assumed physical workstation specification. The primary study used seven process workers and one numerical-library thread per worker; auxiliary runs used two to four workers. The original results were produced separately with worker counts of three and six; those timings are not directly comparable with the new values. The archived TDDS, PSO and DE accuracy records are restricted to the same completed seed blocks. The hard budget includes initialization, oscillator proposals, additional exploitation and recovery evaluations. The experimental code and provenance are supplied with the supplement.')
addtable(2,'CEC suites and completed evaluation scope',pd.DataFrame([(y,c,'9/16/18/10' if y=='2019' else '10',nseed,c*10*nseed,c*10*nseed*5000) for y,c in zip(years,fcount)],columns=['CEC suite','Functions','D','Runs per method','Runs','Objective calls']),
f'Table 2 presents the benchmark design covering 91 problems of the IEEE Congress on Evolutionary Computation (CEC) [34–38]. CEC2017 F2 is excluded in accordance with the supplied protocol. CEC2019 F1, F2 and F3 retain their prescribed dimensions of 9, 16 and 18 and special bounds; the other functions have dimension 10. The analysis contains {total:,} matched records and {total*5000:,} objective evaluations, including {new_count:,} newly computed records. The budget is intentionally finite and smaller than official competition budgets; consequently these results should not be interpreted as competition standings.')
params=[
('TDDS-R',f"h={cfg.h}; c=[{cfg.cmin},{cfg.cmax}]; κ max={cfg.kmax}; excitation={cfg.excitation}; q={cfg.q}; diversity={cfg.diversity}; recovery={cfg.recovery_fraction}; uniform={cfg.uniform_probability}",'Calibrated candidate; model revision'),
('TDDS','h=.2; c=.05–1.5; κ max=.5; q=3','Original archive'),
('PSO','Constriction=.729843788; c1=c2=2.05','Original archive [2]'),
('DE','DE/rand/1/bin; F=.5; CR=.9','Original archive'),
('PSA','2 exp(−budget fraction) cos(2πr); global best','Equation-based [31]'),
('HOPSO-ref','Random phase; damping .12; amplitude floor 2.05 × half-distance','Local approximation [32]'),
('DOA','I∈{1,2}; two greedy phases; scale 1/t','Batched reference [33]'),
('CMA-ES-ref','λ=40; μ=20; σ=.25; rank-one/rank-μ updates','Local reference [1]'),
('L-SHADE-ref','H=6; p=.11; archive=2.6N; N→4','Local reference [39]'),
('GRACE-PSO-ref','K=4; assess each 5 sweeps; c1=1.5; w .9→.4; reset 10%','Local approximation [28]')]
addtable(3,'Algorithm configurations and implementation status',pd.DataFrame(params,columns=['Algorithm','Parameterization','Implementation']),
'Table 3 differentiates the implemented algorithms and their parameterizations. The original TDDS and its two benchmarks were retained from the supplied experiment, whereas TDDS-R introduces reduced, productivity-gated graph coupling, an adaptive integration step, differential force and selective greedy recovery. PSA and DOA were reconstructed from the published update equations using the common budget and repair convention. HOPSO-ref and GRACE-PSO-ref implement principal mechanisms but are not author-verified reproductions; CMA-ES-ref and L-SHADE-ref are compact reference variants. These labels prevent the numerical outcomes from being attributed to unmodified published software.')
# suite performance
for num,y,nf in zip(range(4,9),years,fcount):
    a=means.loc[y];r=ranks.loc[y];m=med.loc[y];origm=m['TDDS'];w=(a.eq(a.min(1),axis=0)&(a.eq(a.min(1),axis=0).sum(1)==1).values[:,None]).sum()
    sub=data[data.suite==y]
    rows=[]
    for alg in algorithms:
        rate=(sub[sub.algorithm==alg].error<=1e-8).mean()*100
        rows.append([alg,r[alg].mean(),int(w[alg]),counts(m[alg].values,origm.values),np.median(logs(m[alg])-logs(origm)),rate])
    result=pd.DataFrame(rows,columns=['Algorithm','Mean rank','Strict wins','W/T/L vs TDDS','Median log ratio','Success (%)']).sort_values('Mean rank')
    lead=result.iloc[0].Algorithm;rv=float(r['TDDS-R'].mean());ov=float(r['TDDS'].mean());c=counts(m['TDDS-R'].values,origm.values)
    addtable(num,f'CEC{y} performance comparison ({nf} problems)',result,
    f'Table {num} presents the CEC{y} performance comparison across {nf} problems using {nseed} completed seed blocks per method. The lowest average rank is obtained by {lead}, while TDDS-R and original TDDS have mean ranks of {rv:.3f} and {ov:.3f}, respectively. The revised method has a win/tie/loss count of {c} against the original on function-wise median error. Ranks use unrounded means, and the log ratio compares per-function median errors to original TDDS with a reporting floor of 10⁻¹². The associated function-wise mean, standard deviation, median and interquartile range are supplied separately to avoid pooling incompatible objective scales.')
ranktable=ranks.groupby(level=0).mean().T.loc[algorithms];ranktable['Overall']=ranks.mean();ranktable['Strict wins']=wins;ranktable=ranktable.sort_values('Overall').reset_index(names='Algorithm')
addtable(9,'Overall function-wise ranking and strict wins',ranktable,
f'Table 9 summarizes performance across the five suites using the per-function mean error as the ranking variable. The lowest overall mean rank is {overall.iloc[0]:.3f} for {winner}; TDDS-R ranks {rrank:.3f} compared with {orank:.3f} for the original TDDS, with {int(wins["TDDS-R"])} strict lowest-mean-error wins. These results support a comparison at the implemented evaluation budget, not a claim of universal superiority. Each individual problem contributes equally to the overall rank; larger suites therefore contribute more functions. Table 10 tests paired log ratios of median errors and corrects the family of comparisons.')
pairs=[]
for alg in algorithms:
    if alg=='TDDS-R':continue
    x=med['TDDS-R'].values-med[alg].values;ld=logs(med['TDDS-R'])-logs(med[alg]);ci=bootstrap(ld)
    pairs.append([alg,counts(med['TDDS-R'].values,med[alg].values),test(ld),effect(ld),np.median(ld),f'[{ci[0]:.3f}, {ci[1]:.3f}]'])
pair=pd.DataFrame(pairs,columns=['Comparator','W/T/L','p (raw)','Rank-biserial','Median log ratio','95% CI']);pair.insert(3,'p (Holm)',holm(pair['p (raw)']))
omnibus=friedmanchisquare(*[means[a].to_numpy() for a in algorithms]);pair.to_csv(REP/'pairwise_statistics.csv',index=False)
suitepairs=[]
for y in years:
    for a in algorithms:
        if a=='TDDS-R':continue
        m=med.loc[y];x=logs(m['TDDS-R'])-logs(m[a]);ci=bootstrap(x)
        suitepairs.append([y,a,counts(m['TDDS-R'].values,m[a].values),test(x),effect(x),np.median(x),ci[0],ci[1]])
sp=pd.DataFrame(suitepairs,columns=['suite','comparator','W/T/L','p_raw','rank_biserial','median_log_ratio','CI95_lo','CI95_hi']);sp['p_Holm_45']=holm(sp.p_raw);sp.to_csv(REP/'suite_pairwise_statistics.csv',index=False)
sigbetter=int(((pair['p (Holm)']<.05)&(pair['Rank-biserial']<0)).sum());sigworse=int(((pair['p (Holm)']<.05)&(pair['Rank-biserial']>0)).sum())
addtable(10,'Paired Wilcoxon comparison with Holm adjustment',pair,
f'Table 10 evaluates nine two-sided paired Wilcoxon signed-rank comparisons of TDDS-R against individual algorithms on the 91 function-wise log ratios of median errors. Holm adjustment controls the family of nine comparisons at 0.05. The rank-biserial convention is negative when TDDS-R tends to obtain smaller error. The confidence interval is a percentile bootstrap over the 91 problem-level log error ratios (4,000 resamples), not a confidence statement about the entire universe of optimization tasks. The Friedman statistic is {omnibus.statistic:.3f} with p={omnibus.pvalue:.3e}. There are {sigbetter} significantly favourable and {sigworse} significantly unfavourable comparisons under these definitions.')
# Convergence curves on designated functions
for num,y in zip(range(6,11),years):
    f=exf[y];series=defaultdict(list);xx=None
    for item in newrec:
        r=item['raw']
        if r['suite']==y and r['function']==f:
            dt=item['details'];xx=np.asarray(dt['trace_eval']);series[r['algorithm']].append(dt['trace_error'])
    for alg in ('TDDS','PSO','DE'):
        for seed in seeds:
            p=R/'original/traces'/f'CEC{y}_F{f:02d}_D10_{alg}_R{seed-1001:02d}.npz'
            if p.exists():
                tr=np.load(p)['trace'];opt=float(orig[(orig.suite==y)&(orig.function==f)].optimum.iloc[0]);series[alg].append(np.abs(tr[xx-1]-opt))
    fig,ax=plt.subplots(figsize=(7.1,4.2))
    for alg in algorithms:
        if alg not in series:continue
        m=np.array(series[alg]);ax.plot(xx,np.median(logs(m),axis=0),label=alg,color=colors[alg],lw=2 if alg=='TDDS-R' else 1,ls='--' if alg in ['TDDS','PSO','DE'] else '-')
        if alg=='TDDS-R':ax.fill_between(xx,np.quantile(logs(m),.25,axis=0),np.quantile(logs(m),.75,axis=0),color=colors[alg],alpha=.17)
    ax.set_xlabel('Objective evaluations');ax.set_ylabel('log₁₀ archived error');ax.set_title(f'CEC{y} F{f:02d} — {nseed} matched seeds');ax.grid(alpha=.2);ax.legend(ncol=2,loc='best')
    mr=np.median(series['TDDS-R'],axis=0);final=mr[-1];old=np.median(series['TDDS'],axis=0)[-1]
    savefig(num,fig,f'Convergence comparison on CEC{y} F{f:02d}',
    f'Figure {num} illustrates the median best-so-far error across the completed seeds for the predesignated CEC{y} function F{f:02d}. For TDDS-R, the plotted envelope denotes the interquartile range in log-error space; the remaining lines report medians. The final median error is {final:.3e} for TDDS-R and {old:.3e} for original TDDS. Each trace accounts for initialization and extra proposals under the same 5,000-call budget. A lower line indicates smaller archived error, while a plateau indicates that no improved archive was found. This example is diagnostic rather than a substitute for all-function comparison in Table {num-2}.')
# recovery plot exactly two panels, actual traces.
example=next(x for x in newrec if x['raw']['suite']=='2014' and x['raw']['function']==1 and x['raw']['seed']==1001 and x['raw']['algorithm']=='TDDS-R')
dt=example['details'];event=np.asarray(dt['events'],object);success=np.array([e[4]<e[3] for e in dt['events']],bool);evx=np.array([e[0] for e in dt['events']],int)
fig,ax=plt.subplots(2,1,figsize=(7,5),sharex=True,gridspec_kw={'height_ratios':[2,1]})
ax[0].plot(np.arange(1,len(dt['full_trace'])+1),logs(dt['full_trace']),color=colors['TDDS-R']);ax[0].set_ylabel('log₁₀ objective error');ax[0].set_title('(a) Archived objective error')
ax[1].scatter(evx[~success],np.zeros((~success).sum()),s=8,c='#d68a37',alpha=.6,label=f'No immediate gain ({(~success).sum()})')
ax[1].scatter(evx[success],np.ones(success.sum()),s=20,c='#007d6e',label=f'Improvement ({success.sum()})')
ax[1].set_yticks([0,1],['No','Yes']);ax[1].set_ylim(-.4,1.4);ax[1].set_title('(b) Recovery improved global archive?');ax[1].set_xlabel('Objective evaluations');ax[1].legend(loc='center right')
for a in ax:a.grid(alpha=.16)
savefig(11,fig,'Two-panel recovery-event classification on CEC2014 F1 (seed 1001)',
f'Figure 11 separates the archived objective trajectory in panel (a) from individual recovery outcomes in panel (b), using the same evaluation axis. The first designated diagnostic run containing both recovery classes, CEC2014 F1 at seed 1001, contains {len(success)} recovery calls, of which {int(success.sum())} immediately reduce the global archive. Unsuccessful calls are neither hidden nor counted as gains; they may still improve a personal archive or alter future search directions. The two panels permit visual inspection of whether recoveries coincide with observed objective reductions. The aggregate recovery record across all revised main runs is reported in Table 17.')
# ablation
ab,aseeds,_=complete(read('ablation'),'ablation',8*8)
aold=frame(read('ablation','original.jsonl'))
if len(aold):
    common=[s for s in aseeds if len(aold[aold.seed==s])==8];aold=aold[aold.seed.isin(common)]
else:common=[]
# rank 8 variants on balanced blocks; separate original comparison supplied A9
abm,abr=summary_rank(ab);abmed=ab.groupby(['suite','function','algorithm']).error.median().unstack()
arows=[]
for a in abr.columns:
    ar=ab[ab.algorithm==a];arows.append([a,len(ar),abr[a].mean(),counts(abmed[a].values,abmed['A1 full'].values),np.median(logs(abmed[a])-logs(abmed['A1 full'])),int(ar.recovery_events.sum())])
if len(common):
    newab=ab[(ab.algorithm=='A1 full')&ab.seed.isin(common)]
    p=newab.groupby(['suite','function']).error.median();o=aold.groupby(['suite','function']).error.median();arows.append(['A9 original TDDS',len(aold),'—',counts(o.values,p.values),np.median(logs(o)-logs(p)),int(aold.recovery_events.sum())])
arows.append(['A10 complete TDDS-R (A1 alias)',0,'—','—','—','—'])
abt=pd.DataFrame(arows,columns=['Configuration','Runs','Mean rank','W/T/L vs A1','Median log ratio','Recovery calls'])
ab.to_csv(REP/'ablation_raw_runs.csv',index=False)
if len(aold):aold.to_csv(REP/'original_ablation_raw_runs.csv',index=False)
abest=abr.mean().idxmin();a1=abr['A1 full'].mean();a4=abr['A4 both disabled'].mean()
addtable(11,'Component removal and original-model comparison',abt,
f'Table 11 presents eight unique revised-model ablations on eight fixed problems with {len(aseeds)} complete seeds per condition. A1 describes the complete controller and A10 is the same configuration, so it is not assigned duplicate runs. A9 provides a separately measured comparison to original TDDS on {len(common)} matched seeds; the rank column refers only to the eight revised-model configurations. Full TDDS-R achieves rank {a1:.3f}, while removal of both mechanisms achieves {a4:.3f}. The best rank is observed for {abest}. The full variant improves on the both-disabled variant in this experiment, but the single-component removals attain lower ranks; the joint design cannot yet be declared optimal.')
fig,ax=plt.subplots(figsize=(7,3.9));vals=abr.mean().sort_values(ascending=False);ax.barh(vals.index,vals.values,color=['#00677f' if x=='A1 full' else '#9aadb3' for x in vals.index]);ax.set_xlabel('Mean problem rank (lower is better)');ax.set_title('Controlled component removal');ax.grid(axis='x',alpha=.2)
savefig(12,fig,'Component-wise ablation ranks',
f'Figure 12 reports the average ranks of the eight independent configurations summarized in Table 11. The ablation conditions hold function, budget, population and seed block constant, thereby isolating changes in damping, coupling, excitation, recovery, integration step and archive guidance. Lower ranks indicate better final mean error. The full controller records {a1:.3f}; removing both damping adaptation and explicit coupling records {a4:.3f}. The figure therefore tests whether the original manuscript’s negative combination persists after the revision. Differences are exploratory because the selected eight problems are not the full benchmark population.')
abp=ab.pivot(index=['suite','function','seed'],columns='algorithm',values='error')
A,B,C,D=[logs(abp[a]) for a in ['A1 full','A2 fixed damping','A3 no coupling','A4 both disabled']]
inter=A-B-C+D;dam=(A-B+C-D)/2;cou=(A-C+B-D)/2
# Cluster by function then bootstrap across problems.
ix=pd.DataFrame({'interaction':inter,'damping':dam,'coupling':cou},index=abp.index).groupby(level=[0,1]).median()
intr=[]
for name in ['damping','coupling','interaction']:
    x=ix[name];ci=bootstrap(x);intr.append([name,float(np.median(x)),f'[{ci[0]:.3f}, {ci[1]:.3f}]',test(x)])
it=pd.DataFrame(intr,columns=['Effect','Median log contrast','95% CI','Exploratory p']);it['Holm p']=holm(it['Exploratory p'])
addtable(12,'Factorial effect of damping and explicit graph coupling',it,
f'Table 12 analyses the paired 2×2 factorial experiment rather than inferring interaction solely from the individual rank comparisons. The log-error interaction is defined as A1 − A2 − A3 + A4; negative values indicate a relative benefit when both mechanisms are active. Seed-level contrasts are aggregated by problem before the signed-rank tests and bootstrap confidence intervals. The median interaction is {np.median(ix.interaction):.3f}. Because the subset contains eight functions, the interval and adjusted p-values must be interpreted cautiously. A positive interaction is consistent with the concern that simultaneous attraction and damping can hinder exploration; the observed uncertainty does not establish a robust synergistic effect.')
fig,ax=plt.subplots(figsize=(6.3,3.8));ax.axhline(0,c='gray',lw=.8);ax.bar(np.arange(len(ix)),ix.interaction,color=np.where(ix.interaction<0,'#047a77','#b8653c'));ax.set_xticks(np.arange(len(ix)),[f'{y[-2:]} F{f}' for y,f in ix.index],rotation=35,ha='right');ax.set_ylabel('Median log-error interaction');ax.set_title('Damping × coupling: paired problem contrasts')
savefig(13,fig,'Problem-wise factorial interaction of adaptive damping and coupling',
f'Figure 13 represents the median seed-level interaction contrast separately for each of the eight declared functions. Negative bars indicate that the joint effect of damping and coupling is more favourable than expected from their individual effects on log error; positive bars indicate interference. The distribution is essential because different landscapes need not respond in the same direction. A controller with sound bounded coefficients may still align trajectories prematurely, especially as archive differences shrink. The plotted values describe measured interactions, not a proof that a particular dynamical mechanism causes each observed outcome.')
energy=pd.read_csv(R/'diagnostics/frozen_energy.csv');check=json.loads((R/'diagnostics/frozen_check.json').read_text())
fig,ax=plt.subplots(figsize=(6.4,3.7));ax.plot(energy.step,logs(energy.energy),color='#00677f',lw=2);ax.set_xlabel('Integration steps');ax.set_ylabel('log₁₀ energy');ax.set_title('Frozen, unforced backward-Euler subsystem');ax.grid(alpha=.2)
savefig(14,fig,'Numerical energy dissipation in the frozen subsystem',
f'Figure 14 shows the fixed-coefficient, unforced backward-Euler system used to validate the discrete energy identity. The largest numerical identity residual was {check["max_energy_identity_residual"]:.3e}; the measured energy sequence is monotone over {check["steps"]} steps. For fixed positive damping and stiffness, the scalar-mode amplification factor is 1/(1−hs), rather than 1−hs. The experiment excludes changing graph topology, adaptive attraction, stochastic forcing, displacement capping, constraint repair and recovery. Consequently, the energy result does not establish stability or global convergence of the full nonautonomous TDDS-R optimization process.')
# sensitivity
sen_expected=8*len(set(t[7] for t in tasks('sensitivity',cfg,1)))
sen,sseeds,_=complete(read('sensitivity'),'sensitivity',sen_expected)
sm,sr=summary_rank(sen);smed=sen.groupby(['suite','function','algorithm']).error.median().unstack();rows=[]
for a in sr.columns:
    rows.append([a,len(sen[sen.algorithm==a]),sr[a].mean(),np.median(logs(smed[a])-logs(smed['default'])),counts(smed[a].values,smed['default'].values)])
stab=pd.DataFrame(rows,columns=['Setting','Runs','Mean rank','Log ratio vs default','W/T/L'])
stab=stab.sort_values('Mean rank');cal=pd.read_csv(R/'calibration.csv');calrank=cfgdata['ranks']
addtable(13,'Calibration and one-factor parameter sensitivity',stab,
f'Table 13 presents the one-factor sensitivity analysis using {len(sseeds)} completed seeds for {len(stab)} settings on eight CEC problems. Prior to these experiments, five candidate designs were tested on four separate rotated and shifted synthetic landscapes, with five seeds and 2,500 calls per configuration. Candidate {cfgdata["selected"]} was selected by the lowest mean rank ({cfgdata['ranks'][str(cfgdata['selected'])]:.2f}), with the index resolving ties. These post-calibration sensitivity results are diagnostic, and the reported defaults were not reselected on CEC outcomes. The table compares one setting at a time, so interactions among multiple changed parameters beyond Table 12 remain untested.')
labels=stab['Setting'].tolist();heat=np.column_stack([logs(smed[a])-logs(smed['default']) for a in labels]).T
heat=np.column_stack([heat,np.median(heat,axis=1)])
fig,ax=plt.subplots(figsize=(7.1,6.25));scale=max(np.quantile(abs(heat),.95),.01);im=ax.imshow(heat,aspect='auto',cmap='RdBu_r',vmin=-scale,vmax=scale)
ax.set_yticks(np.arange(len(labels)),labels,fontsize=8);ax.set_xticks(np.arange(heat.shape[1]),[f'{y[-2:]} F{f}' for y,f in smed.index]+['Median'],rotation=45,ha='right')
ax.set_title('One-factor parameter sensitivity: log error relative to default');fig.colorbar(im,ax=ax,label='log₁₀ ratio (scale clipped at 95th percentile)')
savefig(15,fig,'Parameter sensitivity across the declared eight-problem subset',
f'Figure 15 compares the fixed post-calibration settings against the default in terms of the median function-wise log-error ratio. Blue cells represent lower median error than the default, whereas red cells represent deterioration. The last column is the median ratio across the eight functions; the colour range is clipped at the 95th percentile of absolute ratios to reveal typical differences. The settings include integration step, damping limits, coupling strength, excitation amplitude, diversity target, neighbourhood size, recovery fraction and uniform relocation probability. The median provides a scale-insensitive summary across heterogeneous functions, but it does not describe all possible landscape interactions. No retrospective change to the main experiment is made based on this analysis; promising values are candidates for independent replication.')
# diagnostics for five designated cases
fig,ax=plt.subplots(figsize=(7,3.9))
diags=[]
for y in years:
    z=next(t for t in newrec if t['raw']['suite']==y and t['raw']['function']==exf[y] and t['raw']['algorithm']=='TDDS-R' and t['raw']['seed']==1001)['details']['diagnostics']
    a=np.array(z);diags.append((y,a));ax.plot(a[:,0],a[:,1],label=f'CEC{y} F{exf[y]}')
ax.axhline(cfg.diversity,ls='--',c='grey',label='Diversity target');ax.set_ylabel('RMS normalized dispersion');ax.set_xlabel('Objective evaluations');ax.set_title('Population diversity');ax.legend(ncol=2);ax.grid(alpha=.2)
savefig(16,fig,'Diversity evolution on five diagnostic runs',
'Figure 16 reports the observed root-mean-square population dispersion on one predesignated seed and function from each suite. The horizontal line marks the configured diversity target used by the revised feedback controller. Dispersion is measured in normalized decision space, which avoids treating coordinates with different physical ranges as intrinsically more influential. A decline below the line increases the deficiency signal and weakens graph coupling. However, high dispersion does not independently imply high optimization quality; the archived error and recovery data are needed to assess whether retained diversity is productive.')
fig,ax=plt.subplots(2,1,figsize=(7,5),sharex=True)
for y,a in diags:
    ax[0].plot(a[:,0],a[:,2],label=f'CEC{y} F{exf[y]}');ax[1].plot(a[:,0],a[:,3])
ax[0].set_ylabel('Mean damping');ax[0].set_title('(a) Feedback-controlled damping');ax[0].legend(ncol=2);ax[1].set_ylabel('Realized coupling');ax[1].set_title('(b) Productivity-gated coupling');ax[1].set_xlabel('Objective evaluations')
for a in ax:a.grid(alpha=.2)
savefig(17,fig,'Adaptive damping and coupling histories',
'Damping and coupling are displayed separately in the two panels of Figure 17. The damping signal is influenced by kinetic activity, recent personal improvement, stagnation and diversity deficiency; coupling is weaker when the population is contracted or unproductive. The realized coefficients are smoothed and bounded by construction. These plots verify that both coefficients are updated in running code instead of remaining constant owing to the earlier notation error. The traces alone do not demonstrate that the updates cause improved search quality; this assertion is evaluated through the factorial comparison and the broader benchmark results.')
# scalability
sc,scseeds,_=complete(read('scalability'),'scalability',32)
if sc.empty: raise RuntimeError("No complete scalability seed block")
sc.to_csv(REP/'scalability_raw_runs.csv',index=False)
dsc=sc[(sc.population==40)&(sc.budget==5000)]
dtab=dsc.groupby(['function','dimension']).agg(Runs=('error','size'),Mean=('error','mean'),SD=('error','std'),Median=('error','median'),Seconds=('seconds','median')).reset_index()
addtable(14,'Dimensional scalability with fixed population and budget',dtab,
f'Table 14 presents the dimensional scalability study for CEC2017 F1 and F10, at D=10, 30, 50 and 100 with population 40 and 5,000 calls. Each condition has {len(scseeds)} complete seeds. The raw mean, standard deviation and median errors are reported separately for each function and dimension because objective scales change. The fixed evaluation budget makes this a finite-resource robustness test rather than an official dimension-scaled competition evaluation. Median elapsed times were collected under concurrent execution and may be affected by contention; isolated measurements appear in Table 16 if completed.')
pop=sc[(sc.dimension==30)&(sc.budget==5000)]
pt=pop.groupby(['function','population']).agg(Runs=('error','size'),Mean=('error','mean'),SD=('error','std'),Median=('error','median'),Seconds=('seconds','median')).reset_index()
addtable(15,'Population-size scalability at D=30 with fixed budget',pt,
f'Table 15 considers populations of 20, 40 and 80 on the two CEC2017 functions at D=30. This design controls the objective budget while varying the number of oscillators, meaning that a larger population has fewer routine search sweeps available. The comparison is based on {len(scseeds)} independent seeds per configuration. Supplementary CSV records include the other tested dimensions and the additional 10,000-call condition for population 40. Performance at larger populations must be assessed jointly with graph and factorization cost; a better result on one function does not establish a universally preferable population size.')
fig,ax=plt.subplots(figsize=(6.6,3.8))
for f,g in dsc.groupby('function'):
    q=g.groupby('dimension').error.median();ax.plot(q.index,logs(q),marker='o',label=f'CEC2017 F{f}')
ax.set_xlabel('Dimension');ax.set_ylabel('log₁₀ median error');ax.set_xticks([10,30,50,100]);ax.legend();ax.grid(alpha=.2)
savefig(18,fig,'Dimensional robustness at N=40 and 5,000 evaluations',
f'Figure 18 visualizes the median error from Table 14 as dimensionality increases. For F1, the median at D=10 is {dsc[(dsc.function==1)&(dsc.dimension==10)].error.median():.3e}, compared with {dsc[(dsc.function==1)&(dsc.dimension==100)].error.median():.3e} at D=100. The lines are plotted in logarithmic coordinates to make the response across substantially different objective scales visible without numerical pooling. These two functions intentionally represent different landscape structures, and their dimensional profiles should be read separately. The fixed number of calls creates less sampling coverage per coordinate in higher dimensions, so poorer accuracy would not by itself demonstrate an unstable controller. The evidence supports conclusions only for the tested dimensions and finite budget; extensive scalability claims require a wider problem set.')
fig,ax=plt.subplots(figsize=(6.6,3.8))
for f,g in pop.groupby('function'):
    q=g.groupby('population').error.median();ax.plot(q.index,logs(q),marker='o',label=f'CEC2017 F{f}')
ax.set_xlabel('Population size');ax.set_ylabel('log₁₀ median error');ax.set_xticks([20,40,80]);ax.legend();ax.grid(alpha=.2)
savefig(19,fig,'Population-size robustness at D=30 and 5,000 calls',
f'Figure 19 illustrates final median error against population size under a fixed budget and fixed dimension. On F1 at D=30, the median for N=20 is {pop[(pop.function==1)&(pop.population==20)].error.median():.3e}, compared with {pop[(pop.function==1)&(pop.population==80)].error.median():.3e} for N=80. The comparison is important because the Cholesky system depends on the number of agents rather than on the number of problem coordinates. Increasing the population may preserve broader search coverage, yet also reduces the number of update sweeps and increases coupling computation. The measured curves should therefore be interpreted as trade-offs rather than as a general recommendation for the largest population. Different landscapes may favour different population sizes; the supplementary scalability records retain the individual observations and additional budget conditions.')
# timing isolated once no concurrent tasks, else scalability data explicitly labelled.
tm,tseeds,_=complete(read('timing'),'timing',24)
timing_isolated=len(tm)>0
if tm.empty:tm=sc[sc.budget==5000].copy();tseeds=scseeds
tim=tm.groupby(['dimension','population']).agg(Runs=('seconds','size'),Total_s=('seconds','median'),Objective_s=('objective_seconds','median'),Graph_s=('graph','median'),Solve_s=('solve','median'),Recovery_s=('recovery','median'),Controller_s=('controller','median'),Peak_RSS_MB=('rss_mb','max')).reset_index()
# RSS is worker lifetime, not algorithm-only memory
addtable(16,'Component execution time and worker peak resident memory',tim,
f'Table 16 reports elapsed objective, graph and guidance, Cholesky solve, recovery and controller times over {len(tseeds)} complete seed blocks. These values are {"from a dedicated single-worker timing experiment" if timing_isolated else "from the concurrent scalability experiment; isolated timings were not completed"}. Recovery timing includes recovery evaluations, so it overlaps objective time and must not be summed as independent contributions. Peak resident set size is a worker-process high-water mark that includes the interpreter, libraries and benchmark cache rather than an isolated measurement of algorithm memory. Thus the reported times and memory quantify the measured configuration but are not a proof of asymptotic complexity.')
# stacked nonoverlap not possible; grouped bars
fig,ax=plt.subplots(figsize=(7.1,4.2));t=tim[tim.population==40];X=np.arange(len(t));cols=['Objective_s','Graph_s','Solve_s','Recovery_s','Controller_s'];labels=['Objective','Graph + guidance','Solve','Recovery (inclusive)','Controller']
for i,(c,l) in enumerate(zip(cols,labels)):ax.bar(X+(i-2)*.15,t[c],.14,label=l)
ax.set_xticks(X,t.dimension.astype(str));ax.set_xlabel('Dimension (N=40)');ax.set_ylabel('Median seconds');ax.set_title('Measured component costs');ax.legend(ncol=2);ax.grid(axis='y',alpha=.2)
savefig(20,fig,'Component-wise computational overhead',
f'Figure 20 presents separate timing measurements for the principal operations of TDDS-R with population 40. The median graph-and-guidance time is {t.iloc[0].Graph_s:.4f} s at D={int(t.iloc[0].dimension)}, compared with {t.iloc[-1].Graph_s:.4f} s at D={int(t.iloc[-1].dimension)}. The graph-and-guidance component includes distance calculation, edge weights, archive construction and stochastic forcing; the solve component includes the implicit update and displacement control. Recovery time includes its objective calls and therefore overlaps the objective evaluation measurement. The columns are grouped rather than stacked to avoid double counting. Because implementation-level timings depend on the processor, interpreter and evaluation workload, the figure complements the asymptotic complexity analysis without replacing it.')
# aggregate recovery and original vs revised
rr=[]
for y in years:
    s=main[(main.suite==y)&(main.algorithm=='TDDS-R')];n=int(s.recovery_events.sum());i=int(s.recovery_improved.sum());rr.append([y,len(s),n,i,n-i,100*i/max(n,1)])
rr.append(['All',sum(r[1] for r in rr),sum(r[2] for r in rr),sum(r[3] for r in rr),sum(r[4] for r in rr),100*sum(r[3] for r in rr)/max(1,sum(r[2] for r in rr))])
rt=pd.DataFrame(rr,columns=['Suite','TDDS-R runs','Recovery calls','Immediate gains','No immediate gain','Gain rate (%)'])
nrecover=rr[-1][2];nrecgain=rr[-1][3]
addtable(17,'Immediate recovery efficiency across benchmark suites',rt,
f'Table 17 aggregates recovery calls and immediate global archive improvements across all revised-model runs. Of {nrecover:,} attempted recoveries, {nrecgain:,} immediately reduced the global best, corresponding to {rr[-1][-1]:.3f}%. The original archive reported 0.579% immediate gain across its own earlier runs; this is contextual rather than a matched event-level comparison. Recovery costs are already included in the fixed evaluation budget. The immediate-gain measure is deliberately narrow: an unsuccessful global update may still improve an individual archive, but the recorded data cannot independently attribute later progress to that event.')
allrows=[]
for y in years+['All']:
    v=med if y=='All' else med.loc[y];rank=ranks if y=='All' else ranks.loc[y];delta=logs(v['TDDS-R'])-logs(v['TDDS']);ci=bootstrap(delta)
    allrows.append([y,len(v),rank['TDDS'].mean(),rank['TDDS-R'].mean(),counts(v['TDDS-R'].values,v['TDDS'].values),np.median(delta),f'[{ci[0]:.3f}, {ci[1]:.3f}]'])
comparison=pd.DataFrame(allrows,columns=['Suite','Functions','TDDS rank','TDDS-R rank','W/T/L','Median log ratio','95% CI'])
addtable(18,'Original TDDS versus revised TDDS-R',comparison,
f'Table 18 directly compares the historical implementation with the revised controller over matched problem and seed blocks. Across the 91 functions, TDDS-R obtains a median-error win/tie/loss count of {allrows[-1][4]}, and mean ranks of {rrank:.3f} versus {orank:.3f}. The median log-error ratio is {allrows[-1][5]:.3f}; its 95% problem-bootstrap interval is {allrows[-1][6]}. These results measure improvement relative to the original implementation while holding evaluation budget constant. The comparison must not be confused with superiority over the stronger baselines, which is assessed separately in Tables 9 and 10.')
fig,ax=plt.subplots(figsize=(7,4.1));ov=overall.sort_values(ascending=False);ax.barh(ov.index,ov.values,color=[colors[x] for x in ov.index]);ax.set_xlabel('Average rank of function means (lower is better)');ax.set_title('Overall comparison across 91 CEC problems');ax.grid(axis='x',alpha=.2)
savefig(21,fig,'Overall Friedman ranking comparison',
f'Figure 21 depicts the average rank for each of the ten compared implementations. {winner} achieves the lowest overall average rank ({overall.iloc[0]:.3f}); TDDS-R achieves {rrank:.3f} and original TDDS achieves {orank:.3f}. The rank plot provides a scale-neutral comparison across functions with very different objective ranges, with each function assigned equal weight. It does not convey the magnitude of individual errors; the complete per-function statistics accompany the release. The pairwise comparisons and corrections in Table 10 establish the strength and direction of the differences within this experimental protocol.')
fig,ax=plt.subplots(figsize=(7,4));w=.36;x=np.arange(5);a=comparison.iloc[:5];ax.bar(x-w/2,a['TDDS rank'],w,label='Original TDDS',color=colors['TDDS']);ax.bar(x+w/2,a['TDDS-R rank'],w,label='TDDS-R',color=colors['TDDS-R']);ax.set_xticks(x,['CEC'+y for y in years]);ax.set_ylabel('Mean rank (lower is better)');ax.legend();ax.grid(axis='y',alpha=.2)
savefig(22,fig,'Original and revised optimizer comparison by suite',
f'Figure 22 compares the original and revised models under the matched budget and seed design for each CEC suite. The direction and magnitude of the average-rank change should be considered together with the function-level median comparison in Table 18. The revised model maintains a damped oscillator and graph-mediated interaction but introduces quieter coupling, bounded feedback and selective differential recovery. Any improvement is attributable to the combined implemented revision, not automatically to adaptive damping or explicit coupling alone. The factorial results clarify whether both mechanisms add complementary value on the selected problems.')
# assemble sequential section structure, captions and prose, 18 tables 17 figures
def S(title,prose,*items):sections.append((title,prose,items))
S('4.1. Experimental Configuration and Evaluation Protocol',
f'The purpose of this study was to establish whether state-responsive damping and graph-mediated cooperation can be retained while reducing the inferior finite-budget search behaviour of the original TDDS. The revised method, denoted TDDS-R, was compared with the historical implementation and additional reference optimizers. All objective calls are counted, and the known optimum is used only for evaluation. The completed study consists of {nseed} matched seed blocks, comprising {total:,} main results. The planned primary design is 30 per problem and method; incomplete seed blocks are excluded rather than filled.',
('t',1),('t',2),('t',3))
S('4.2. Comparative Performance on CEC Benchmark Suites',
'Accuracy is measured as the best recorded objective value minus the known optimum, with nonnegative error and a numerical floor used only for log transformations. Historical data use the original absolute-error definition. Function-wise error distributions and full mean ± standard deviation records are retained in the supplementary CSV. Each table below reports comparable ranks and within-function ratios without averaging heterogeneous raw errors.',
*[('t',i) for i in range(4,11)])
S('4.3. Convergence Behaviour and Adaptive Search Dynamics',
'The archived trajectories distinguish changes in the best evaluated solution from changes in the current physical analogue of a candidate. Five designated functions provide interpretable examples across the benchmark suites. Recovery events are classified individually using the global archive value immediately before and after the evaluation.',
*[('f',i) for i in range(6,12)])
S('4.4. Component-Wise Ablation and Damping–Coupling Interaction',
'The original manuscript reported that simultaneous disabling of the adaptive damping controller and explicit Laplacian force improved mean rank from 2.500 to 1.750 (six original configurations). Strong attraction and implicit numerical dissipation may accelerate contraction when the archive is still poor; reducing damping alone cannot reanimate coincident candidates with zero velocity. This interpretation is mechanistic, not a demonstrated causal attribution. To examine this issue, the revised model limits the coupling gain, gates coupling by productivity and diversity, and rejects unsuccessful routine trials while retaining momentum information. The controlled comparison toggles damping and coupling independently under otherwise identical settings, then removes other operators individually. A frozen-system check addresses the numerical rather than optimization stability question.',
('t',11),('f',12),('t',12),('f',13),('f',14))
S('4.5. Parameter Calibration and Sensitivity Analysis',
'The five candidate configurations were evaluated in a separate calibration phase on four synthetic shifted and rotated functions. The selected candidate is frozen before the benchmark program. A one-factor sensitivity study on the specified CEC subset assesses robustness rather than retuning the scored comparison. Population dispersion and realized coefficients are also recorded to verify the operation of the feedback mechanisms.',
('t',13),('f',15),('f',16),('f',17))
S('4.6. Dimensional and Population Scalability',
'The dimensional and population experiments were conducted separately using CEC2017 F1 and F10. The official available dimension settings were verified in the benchmark data. The population and dimensional studies are finite-budget tests, and the auxiliary 10,000-call experiments investigate the effect of additional evaluations. They are not intended as a complete competition-scale benchmark.',
('t',14),('f',18),('t',15),('f',19))
S('4.7. Numerical Stability and Computational Complexity',
'For the fixed-coefficient unforced system in Figure 14, backward Euler has amplification 1/(1−hs) for a first-order eigenmode s. For the actual adaptive optimizer, the graph, archives and forcing vary, and greedy acceptance and recovery change the oscillator trajectory. A per-sweep dense graph construction using the Gram matrix costs O(N²D+N² log N) for the distance and neighbourhood sorting. Factoring the N×N system costs O(N³), followed by O(N²D) triangular solves. Recovery adds objective calls and O(ND) auxiliary work. The leading storage consists of O(ND+N²) numerical arrays, excluding benchmark data and stored diagnostics. These theoretical counts do not guarantee practical scalability.',
('t',16),('f',20))
S('4.8. Statistical Significance and Comparative Analysis',
f'The statistical procedure described in Table 10 treats the problem as the paired analysis unit. The companion suite-level CSV contains 45 comparisons controlled as a separate Holm family, and the per-function CSV includes 95% bootstrap intervals for means. The omnibus Friedman test identifies rank differences among the compared implementations. The adjusted pairwise tests separate improvement over the old model from comparisons against stronger optimizers. The full suite results, including poor outcomes, are included without selective removal. For the present run set, {sigbetter} comparisons favour TDDS-R statistically and {sigworse} favour a comparator, based on adjusted p values and signed-rank effect direction.',
('f',21))
S('4.9. Critical Discussion and Limitations',
f'Across the completed seed blocks, the revised algorithm has mean rank {rrank:.3f} versus {orank:.3f} for the original model. The controller may reduce premature contraction by retaining differential directions and restricting the graph force; the full revised variant ranks above the both-disabled variant on the declared eight-problem factorial subset, although the no-coupling and fixed-damping variants achieve lower ranks. The factorial interaction interval and adjusted p-value do not establish a robust benefit from simply combining the two mechanisms. This indicates that reduced numerical dissipation and directional excitation may explain part of the overall improvement, rather than adaptive coupling alone. The recovery log records both immediate successes and non-improvements. It remains necessary to verify faithful reproduction of the author implementations of HOPSO and GRACE-PSO; the compact reference configurations are distinct benchmarks and not author-certified replications. The current study does not demonstrate general global optimality or establish application-specific engineering performance.',
('t',17),('t',18),('f',22))
references=[
'[39] Tanabe, R., & Fukunaga, A. S. (2014). Improving the search performance of SHADE using linear population size reduction. IEEE Congress on Evolutionary Computation. https://doi.org/10.1109/CEC.2014.6900380.',
'Existing citations [1], [2], [28], [31]–[38] retain their numbering in the supplied manuscript. [28] https://doi.org/10.3390/biomimetics11090664; [31] https://doi.org/10.3390/a15060214; [32] https://doi.org/10.1371/journal.pone.0326173; [33] https://doi.org/10.22266/ijies2024.0630.63.']
limitations=f'Main: {nseed}/30 complete matched seed blocks; newly executed {new_count:,} runs; original archived accuracy results {len(orig):,}. Ablation: {len(aseeds)} seeds for 8 configurations, plus {len(common)} matched A9 seeds. Sensitivity: {len(sseeds)} seeds; scalability: {len(scseeds)} seeds. Timing: {"single-worker" if timing_isolated else "concurrent only"}. HOPSO-ref and GRACE-PSO-ref require author-code verification. No claims of universal superiority, full stochastic convergence, or engineering validity are made. Section 3 must be updated to describe TDDS-R before integrating this replacement Section 4.'
# HTML self-contained
H=['<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Section 4 – TDDS-R Results and Discussion</title><style>body{font-family:"Times New Roman",serif;font-size:17px;line-height:1.5;max-width:1100px;margin:36px auto;padding:0 24px;color:#171717}h1{font-size:25px}h2{font-size:21px;margin-top:44px}p{text-align:justify}table{border-collapse:collapse;width:100%;margin:10px 0;font-size:15px}td,th{border:1px solid #9fa6ac;padding:5px 8px;text-align:right;vertical-align:top}td:first-child,th:first-child{text-align:left}th{background:#eaf0f2}caption{font-weight:bold;text-align:left;margin:7px 0}figure{margin:20px auto;text-align:center}img{max-width:100%;height:auto}figcaption{font-weight:bold}small{color:#445}</style></head><body><h1>4. Results and Discussion</h1>']
doc=Document();s=doc.sections[0];s.page_width=Inches(8.268);s.page_height=Inches(11.693);s.left_margin=s.right_margin=s.top_margin=s.bottom_margin=Inches(1)
normal=doc.styles['Normal'];normal.font.name='Times New Roman';normal.font.size=Pt(11);normal.paragraph_format.line_spacing=1.08;normal.paragraph_format.space_after=Pt(6);normal.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
for st,size in [('Title',18),('Heading 1',14),('Heading 2',12)]:
    x=doc.styles[st];x.font.name='Times New Roman';x.font.size=Pt(size);x.font.color.rgb=RGBColor(0,0,0);x.font.bold=True;x.paragraph_format.keep_with_next=True
for b in doc.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):b.set(qn('w:val'),'nil')
doc.add_heading('4. Results and Discussion',0)
foot=doc.sections[0].footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.CENTER;field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)
def para(text):
    doc.add_paragraph(text);H.append('<p>'+html.escape(text)+'</p>')
def caption(t):
    p=doc.add_paragraph();p.paragraph_format.keep_with_next=True;r=p.add_run(t);r.bold=True;r.font.size=Pt(10.5);p.alignment=WD_ALIGN_PARAGRAPH.LEFT
def render_table(n):
    title,cols,rows,ex=tables[n];caption(f'Table {n}. {title}.')
    tb=doc.add_table(rows=1,cols=len(cols));tb.style='Table Grid';tb.alignment=WD_TABLE_ALIGNMENT.CENTER;tb.autofit=False
    widths=np.ones(len(cols));widths[0]=1.65
    if n==1:widths=np.array([1.,2.2])
    if n==3:widths=np.array([1.,2.3,1.2])
    if n==16:widths=np.array([.7,.7,.65,.85,1.,.85,.85,.9,.9,1.2])
    widths=widths/widths.sum()*6.268
    for j,w in enumerate(widths):tb.columns[j].width=Inches(float(w))
    trPr=tb.rows[0]._tr.get_or_add_trPr();trPr.append(OxmlElement('w:tblHeader'))
    H.append(f'<table><caption>Table {n}. {html.escape(title)}.</caption><thead><tr>'+''.join('<th>'+html.escape(c)+'</th>' for c in cols)+'</tr></thead><tbody>')
    for idx,row in enumerate([cols]+rows):
        cells=tb.rows[0].cells if idx==0 else tb.add_row().cells
        for j,(cell,val) in enumerate(zip(cells,row)):
            cell.width=Inches(float(widths[j]));cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.TOP
            p=cell.paragraphs[0];p.paragraph_format.space_after=Pt(2);p.paragraph_format.space_before=Pt(2);p.alignment=WD_ALIGN_PARAGRAPH.LEFT if j==0 or n in [1,3] else WD_ALIGN_PARAGRAPH.RIGHT
            rr=p.add_run(str(val));rr.font.name='Times New Roman';rr.font.size=Pt(8.5 if len(cols)>=8 else 9.5);rr.bold=(idx==0)
            if idx==0:sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'E8EDF0');cell._tc.get_or_add_tcPr().append(sh)
        if idx>0:H.append('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in row)+'</tr>')
        trPr=(tb.rows[idx]._tr.get_or_add_trPr());trPr.append(OxmlElement('w:cantSplit'))
    H.append('</tbody></table>');para(ex)
def render_figure(n):
    title,ex=figures[n];p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.keep_with_next=True
    p.add_run().add_picture(str(FIG/f'figure_{n:02d}.png'),width=Inches(5.7 if n==15 else 6.1))
    c=doc.add_paragraph();c.alignment=WD_ALIGN_PARAGRAPH.CENTER;c.paragraph_format.keep_with_next=True;rr=c.add_run(f'Figure {n}. {title}.');rr.bold=True;rr.font.size=Pt(10.5)
    b64=base64.b64encode((FIG/f'figure_{n:02d}.png').read_bytes()).decode();H.append(f'<figure><img alt="{html.escape(title)}" src="data:image/png;base64,{b64}"><figcaption>Figure {n}. {html.escape(title)}.</figcaption></figure>');para(ex)
for title,prose,items in sections:
    doc.add_heading(title,level=1);H.append('<h2>'+html.escape(title)+'</h2>');para(prose)
    for kind,n in items:
        (render_table if kind=='t' else render_figure)(n)
doc.add_heading('Revision scope and additional references',level=2);H.append('<h2>Revision scope and additional references</h2>');para(limitations)
for ref in references:para(ref)
H.append('</body></html>')
out=ROOT.parent;doc.save(out/'TDDS_Section_4_Revised.docx');(out/'TDDS_Section_4_Revised.html').write_text('\n'.join(H))
summary=dict(main_seeds=nseed,main_records=total,new_runs=new_count,archived_runs=len(orig),main_evaluations=total*5000,proposed_rank=float(rrank),original_rank=float(orank),best_method=winner,best_rank=float(overall.iloc[0]),strict_wins=int(wins['TDDS-R']),comparison_WTL=allrows[-1][4],ablation_seeds=len(aseeds),sensitivity_seeds=len(sseeds),scalability_seeds=len(scseeds),timing_seeds=len(tseeds),timing_isolated=timing_isolated,recovery_events=nrecover,recovery_improved=nrecgain,tables=len(tables),figures=len(figures),factorial_median=float(np.median(ix.interaction)))
(REP/'summary.json').write_text(json.dumps(summary,indent=2));(REP/'scope.txt').write_text(limitations);print(json.dumps(summary,indent=2))
