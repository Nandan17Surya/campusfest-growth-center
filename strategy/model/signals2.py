import sys, pandas as pd
x=pd.ExcelFile(sys.argv[1]); P=x.parse('People'); R=x.parse('Registrations').drop_duplicates('registration_id'); H=x.parse('Registration History').drop_duplicates('history_id'); C=x.parse('Check-ins').drop_duplicates('event_id'); I=x.parse('Interest and Engagement').drop_duplicates('interaction_id')
ext=set(P[P.person_type=='external'].person_id); R=R[R.person_id.isin(ext)]
fin=H.sort_values('effective_at').groupby('registration_id').tail(1).set_index('registration_id').status
Rc=R[R.registration_id.map(fin)=='confirmed'].copy()
Rc['att']=Rc.person_id.isin(set(C[(C.result=='admitted')&(C.verification=='verified')].person_id))
for evs in [['brochure_download','event_question_submitted'],['brochure_download','event_question_submitted','nurture_email_clicked']]:
    m=Rc.person_id.isin(set(I[I.event_type.isin(evs)].person_id))
    print(evs, round(Rc[m].att.mean(),3), m.sum(), round(m.mean(),3), round(Rc[~m].att.mean(),3))
