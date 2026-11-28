import sys, pandas as pd
x=pd.ExcelFile(sys.argv[1]); P=x.parse('People'); R=x.parse('Registrations').drop_duplicates('registration_id'); H=x.parse('Registration History').drop_duplicates('history_id'); C=x.parse('Check-ins').drop_duplicates('event_id'); I=x.parse('Interest and Engagement').drop_duplicates('interaction_id')
print(I.event_type.value_counts()); print(R.columns.tolist()); print(I.columns.tolist())
ext=set(P[P.person_type=='external'].person_id); R=R[R.person_id.isin(ext)]
fin=H.sort_values('effective_at').groupby('registration_id').tail(1).set_index('registration_id').status
R=R.copy(); R['fin']=R.registration_id.map(fin)
att=set(C[(C.result=='admitted')&(C.verification=='verified')].person_id)
R['att']=R.person_id.isin(att)
print(R.fin.value_counts()); print('confirm rate',(R.fin=='confirmed').mean())
print(R.groupby('fin').att.mean())
Rc=R[R.fin=='confirmed'].copy()
eng=set(I[I.event_type.isin(['brochure_download','event_question_submitted'])].person_id)
Rc['eng']=Rc.person_id.isin(eng)
print('engaged share',Rc.eng.mean(), Rc.groupby('eng').att.mean())
ch=[c for c in Rc.columns if 'campaign' in c or 'channel' in c or 'source' in c]; print(ch)
Cm=x.parse('Campaigns'); print(Cm.columns.tolist())
chcol=[c for c in Cm.columns if 'channel' in c.lower()][0]
Rc['ch']=Rc.campaign_id.map(Cm.drop_duplicates('campaign_id').set_index('campaign_id')[chcol])
g=Rc.groupby(['ch','eng']).att.agg(['mean','size']).unstack()
print(g.round(3))
# weighted within-channel lift
w=g['mean'][True]-g['mean'][False]; n=g['size'].sum(axis=1)
print('within-channel avg lift',(w*n).sum()/n.sum())
print(Rc.groupby('ch').att.agg(['mean','size']).round(3))
print(Rc.groupby('ch').eng.mean().round(3))
E=x.parse('Event'); print(E.T)
Ib=I[I.event_type.isin(['brochure_download','event_question_submitted'])]
print(pd.to_datetime(Ib.occurred_at).describe())
clk=set(I[I.event_type=='nurture_email_clicked'].person_id); sent=set(I[I.event_type=='nurture_email_sent'].person_id)
s=Rc[Rc.person_id.isin(sent)]; print('clicked vs not among sent', s.groupby(s.person_id.isin(clk)).att.agg(['mean','size']))
# referrals share of regs
R['ch']=R.campaign_id.map(Cm.drop_duplicates('campaign_id').set_index('campaign_id')[chcol]); print(R.ch.value_counts(normalize=True).round(3))
