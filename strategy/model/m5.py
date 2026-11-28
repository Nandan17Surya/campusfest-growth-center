import importlib.util, io, contextlib
spec=importlib.util.spec_from_file_location('m',__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'model.py')); m=importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(m)
m.PEN=1.6
for c4,c5,rec in [(130000,45000,.20),(125000,45000,.25),(120000,50000,.25)]:
    st={'C01':60000,'C02':28000,'C03':12000,'C04':c4,'C05':c5,'C06':18000,'C07':18000}
    with contextlib.redirect_stdout(io.StringIO()): t=m.run(st,{'C01':.80,'C02':.55,'C04':.87,'C05':.80},{'C02':100.0},100,rec,150,'S')
    print(c4,c5,rec,round(t),'total',sum(st.values())+64000)
st={'C01':60000,'C02':28000,'C03':12000,'C04':125000,'C05':45000,'C06':18000,'C07':18000}
m.run(st,{'C01':.80,'C02':.55,'C04':.87,'C05':.80},{'C02':100.0},100,.25,150,'STRETCH')
