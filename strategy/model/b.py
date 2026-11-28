import sys, pandas as pd, json
pd.set_option('display.width',250)
x = pd.ExcelFile(sys.argv[1]); d={s:x.parse(s) for s in x.sheet_names}
for s,k in [('Daily Marketing','activity_id'),('People','person_id'),('Interest and Engagement','interaction_id'),('Registrations','registration_id'),('Registration History','history_id'),('Check-ins','event_id')]:
    n=len(d[s]); d[s]=d[s].drop_duplicates(k); print(s,'dups',n-len(d[s]))
P=d['People']; ext=set(P[P.person_type=='external'].person_id)
dm=d['Daily Marketing']; R=d['Registrations']; H=d['Registration History']; C=d['Check-ins']; I=d['Interest and Engagement']
print('dm date range',dm.activity_date.min(),dm.activity_date.max()); print(dm.groupby('campaign_name')[['activity_date']].agg(['min','max','count']))
mk=dm.groupby('campaign_id')[['impressions','reported_reach','clicks','landing_page_sessions','registration_starts','marketing_spend_inr']].sum()
Re=R[R.person_id.isin(ext)]
print('ext regs',len(Re),'distinct persons',Re.person_id.nunique(), 'all regs',len(R))
# final status at event start
evs=pd.Timestamp('2025-04-12 10:00')
Hs=H.sort_values('effective_at')
fin=Hs.groupby('registration_id').tail(1).set_index('registration_id').status
fin_ev=Hs[Hs.effective_at<=evs].groupby('registration_id').tail(1).set_index('registration_id').status
everc=set(H[H.status=='cancelled'].registration_id)
Re=Re.assign(final=Re.registration_id.map(fin), atev=Re.registration_id.map(fin_ev), everc=Re.registration_id.isin(everc))
print(Re.final.value_counts(dropna=False)); print(Re.atev.value_counts(dropna=False))
adm=C[(C.result=='admitted')&(C.verification=='verified')&C.person_id.isin(ext)]
vis=set(adm.person_id); print('verified ext visitors',len(vis))
print('visitors with reg', len(vis & set(Re.person_id)), 'without', len(vis-set(Re.person_id)))
print('day split', adm.groupby(adm.occurred_at.dt.date).person_id.nunique(), 'both days', (adm.groupby('person_id').occurred_at.apply(lambda s:s.dt.date.nunique())>1).sum())
Re['att']=Re.person_id.isin(vis)
print(pd.crosstab(Re.final,Re.att,margins=True)); print(pd.crosstab(Re.atev,Re.att,margins=True))
# walk-ins
Pv=P[P.person_id.isin(vis)]; print(Pv.first_touch_source.value_counts())
# per campaign
Pe=P[P.person_type=='external']
g=pd.DataFrame({'ident':Pe.groupby('first_campaign_id').size()})
g['regs']=Re.groupby('campaign_id').person_id.nunique()
g['confirmed_final']=Re[Re.final=='confirmed'].groupby('campaign_id').size()
g['cancel_final']=Re[Re.final=='cancelled'].groupby('campaign_id').size()
g['wait_final']=Re[Re.final=='waitlisted'].groupby('campaign_id').size()
g['attended']=Re[Re.att].groupby('campaign_id').person_id.nunique()
g=g.join(mk)
g['name']=d['Campaigns'].set_index('campaign_id').campaign_name
g['reg/ident']=g.regs/g.ident; g['att/reg']=g.attended/g.regs; g['noshow_of_confirmed']=1-Re[(Re.final=='confirmed')].groupby('campaign_id').att.mean()
g['cancel_rate']=g.cancel_final/g.regs
g['cpa_att']=g.marketing_spend_inr/g.attended; g['cpr']=g.marketing_spend_inr/g.regs; g['ctr']=g.clicks/g.impressions; g['start/sess']=g.registration_starts/g.landing_page_sessions
print(g.round(3).to_string())
print('TOTAL', g[['ident','regs','attended','marketing_spend_inr','impressions','reported_reach','clicks','landing_page_sessions','registration_starts']].sum().to_string())
# opt-out per campaign, email
print(pd.crosstab(I.campaign_id,I.event_type))
# monthly spend & regs
dm['m']=dm.activity_date.dt.to_period('M'); print(dm.groupby(['m'])['marketing_spend_inr'].sum())
Re['m']=Re.registered_at.dt.to_period('W'); print(Re.groupby('m').size().to_string())
print('spend after event', dm[dm.activity_date>'2025-04-13'].marketing_spend_inr.sum(), 'neg spend rows',(dm.marketing_spend_inr<0).sum())
# lead time registration to event for attended vs not
Re['lead']=(evs-Re.registered_at).dt.days
print(Re.groupby(pd.cut(Re.lead,[-1,7,14,30,60,120])).att.agg(['mean','size']))
print('denied/pending ext persons', C[(C.result!='admitted')].person_id.isin(ext).sum())
print('non-ext admitted', C[(C.result=='admitted')&~C.person_id.isin(ext)].person_id.nunique())
