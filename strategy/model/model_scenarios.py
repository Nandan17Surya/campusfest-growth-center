import importlib.util, io, contextlib
spec=importlib.util.spec_from_file_location('m',__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'model.py')); m=importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(m)
# base: channels 246k + shuttle pilot 25k + no-show 14k + 15k reserve (released at wk-6 to best channel; modelled as referrals)
base={'C01':60000,'C02':28000,'C03':12000,'C04':65000,'C05':60000,'C06':18000,'C07':18000}
def q(f):
    with contextlib.redirect_stdout(io.StringIO()): return f()
def B(pen=1.6,rec=.10,shut=60,amb=.78,a=base,verbose=False):
    m.PEN=pen
    f=lambda: m.run(a,{'C01':amb,'C02':.55},{'C02':100.0},shut,rec,150,'BASE')
    return f() if verbose else q(f)
t=B(verbose=True); print('spend', sum(base.values())+25000+14000)
d=dict(i_college=t-B(a={**base,'C04':31000}), i_ref=t-B(a={**base,'C05':19000}), i_amb=t-B(a={**base,'C01':42000},amb=.75), i_shut=t-B(shut=0), i_noshow=t-B(rec=0))
print({k:round(v) for k,v in d.items()})
mix=B(a={**base,'C04':31000,'C05':19000,'C01':42000},amb=.75,shut=0,rec=0); print('2025 channels at new paid/creator levels', round(mix))
print('SENS rows pen, cols rec 0/.10/.20')
for pen in [1.3,1.6,2.0]: print(pen,[round(B(pen=pen,rec=r)) for r in [0,.10,.20]])
print('downside pen2 rec0 shut0 amb75', round(B(pen=2.0,rec=0,shut=0,amb=.75)))
st={'C01':70000,'C02':28000,'C03':12000,'C04':95000,'C05':60000,'C06':18000,'C07':18000}
m.PEN=1.6; s=m.run(st,{'C01':.80,'C02':.55,'C04':.87,'C05':.80},{'C02':100.0},200,.20,150,'STRETCH'); print('stretch spend', sum(st.values())+55000+14000)
for c4,sh in [(95000,100),(110000,100),(110000,120)]:
    st2={**st,'C04':c4}
    with contextlib.redirect_stdout(io.StringIO()): t2=m.run(st2,{'C01':.80,'C02':.55,'C04':.87,'C05':.80},{'C02':100.0},sh,.20,150,'S')
    print(c4,sh,round(t2), 'spend', sum(st2.values())+40000+sh*0+14000)
m.run({**st,'C04':110000},{'C01':.80,'C02':.55,'C04':.87,'C05':.80},{'C02':100.0},100,.20,150,'STRETCH2')
