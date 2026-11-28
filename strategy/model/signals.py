import sys, pandas as pd, numpy as np
x = pd.ExcelFile(sys.argv[1]); d={s:x.parse(s) for s in x.sheet_names}
for s,k in [('Daily Marketing','activity_id'),('Registration History','history_id'),('Check-ins','event_id'),('Interest and Engagement','interaction_id')]:
    d[s]=d[s].drop_duplicates(k)
P=d['People']; ext=set(P[P.person_type=='external'].person_id)
R=d['Registrations']; R=R[R.person_id.isin(ext)].copy(); H=d['Registration History']; C=d['Check-ins']; I=d['Interest and Engagement']; dm=d['Daily Marketing']
vis=set(C[(C.result=='admitted')&(C.verification=='verified')].person_id)
R['att']=R.person_id.isin(vis)
Hs=H.sort_values('effective_at')
fin=Hs.groupby('registration_id').tail(1).set_index('registration_id').status
R['final']=R.registration_id.map(fin)
# first confirmation time
fc=H[H.status=='confirmed'].groupby('registration_id').effective_at.min()
R['conf_lag_h']=(R.registration_id.map(fc)-R.registered_at).dt.total_seconds()/3600
print('confirmed ever',R.conf_lag_h.notna().mean())
print(R.groupby(pd.cut(R.conf_lag_h,[-1,24,72,168,10000]),observed=False).att.agg(['mean','size']))
print('never confirmed att', R[R.conf_lag_h.isna()].att.mean(), R.conf_lag_h.isna().sum())
# ever cancelled then reconfirmed
everc=set(H[H.status=='cancelled'].registration_id)
print('ever-cancelled', R[R.registration_id.isin(everc)].groupby('final').att.agg(['mean','size']))
# engagement signals per person
for ev in ['brochure_download','nurture_email_opened','nurture_email_clicked','event_question_submitted','opted_out','nurture_email_sent']:
    ps=set(I[I.event_type==ev].person_id)
    m=R.person_id.isin(ps)
    print(ev, 'with', round(R[m].att.mean(),3), m.sum(), 'without', round(R[~m].att.mean(),3), (~m).sum())
# among confirmed only
Rc=R[R.final=='confirmed']
for ev in ['brochure_download','nurture_email_opened','event_question_submitted','opted_out']:
    ps=set(I[I.event_type==ev].person_id); m=Rc.person_id.isin(ps)
    print('CONF',ev, round(Rc[m].att.mean(),3), m.sum(), round(Rc[~m].att.mean(),3), (~m).sum())
# number of engagement touches
cnt=I[~I.event_type.isin(['nurture_email_sent','page_visit','registration_start'])].groupby('person_id').size()
Rc=Rc.assign(t=Rc.person_id.map(cnt).fillna(0))
print(Rc.groupby(pd.cut(Rc.t,[-1,0,1,2,100]),observed=False).att.agg(['mean','size']))
# pacing
start=pd.Timestamp('2025-01-15')
R['day']=(R.registered_at-start).dt.days
tot=len(R)
for w in [4,6,8,10,12]:
    print('week',w,'cum share',round((R.day<=w*7).mean(),3), (R.day<=w*7).sum())
# spend pacing
dm['day']=(dm.activity_date-start).dt.days
for w in [4,6,8,10,12]: print('spend wk',w, dm[dm.day<=w*7].marketing_spend_inr.sum())
# ident per reach by channel
Pe=P[P.person_type=='external']
g=pd.DataFrame({'ident':Pe.groupby('first_campaign_id').size(),'reach':dm.groupby('campaign_id').reported_reach.sum(),'sess':dm.groupby('campaign_id').landing_page_sessions.sum(),'spend':dm.groupby('campaign_id').marketing_spend_inr.sum()})
g['ident_per_reach']=g.ident/g.reach; g['reach_per_rs']=g.reach/g.spend; g['ident_per_sess']=g.ident/g.sess
print(g.round(4)); print('total', g.ident.sum()/g.reach.sum(), g.reach.sum()/g.spend.sum(), g.ident.sum()/g.sess.sum())
