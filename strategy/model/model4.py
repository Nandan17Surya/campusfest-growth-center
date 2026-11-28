import importlib.util, io, contextlib
spec=importlib.util.spec_from_file_location('m',__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'model.py')); m=importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(m)
def q(f):
    with contextlib.redirect_stdout(io.StringIO()): return f()
def B(a,pen=1.6,rec=.10,shut=60,amb=.78,v=False):
    m.PEN=pen; f=lambda: m.run(a,{'C01':amb,'C02':.55},{'C02':100.0},shut,rec,150,'B'); return f() if v else q(f)
for name,a in {'v2':{'C01':60000,'C02':28000,'C03':12000,'C04':65000,'C05':60000,'C06':18000,'C07':18000},
 'ref40_res20unalloc':{'C01':60000,'C02':28000,'C03':12000,'C04':65000,'C05':40000,'C06':18000,'C07':18000},
 'ref40_res_to_C04':{'C01':60000,'C02':28000,'C03':12000,'C04':85000,'C05':40000,'C06':18000,'C07':18000}}.items():
    t=B(a); print(name, round(t), 'chan spend', sum(a.values()))
a={'C01':60000,'C02':28000,'C03':12000,'C04':85000,'C05':40000,'C06':18000,'C07':18000}
t=B(a,v=True)
print({k:round(t-v) for k,v in dict(college=B({**a,'C04':31000}),ref=B({**a,'C05':19000}),amb=B({**a,'C01':42000},amb=.75),shut=B(a,shut=0),noshow=B(a,rec=0)).items()})
for pen in [1.3,1.6,2.0]: print(pen,[round(B(a,pen=pen,rec=r)) for r in [0,.1,.2]])
print('downside',round(B(a,pen=2.0,rec=0,shut=0,amb=.75)))
st={'C01':60000,'C02':28000,'C03':12000,'C04':120000,'C05':45000,'C06':18000,'C07':18000}
m.PEN=1.6; s=m.run(st,{'C01':.80,'C02':.55,'C04':.87,'C05':.80},{'C02':100.0},100,.20,150,'STRETCH'); print('stretch total spend', sum(st.values())+50000+14000)
