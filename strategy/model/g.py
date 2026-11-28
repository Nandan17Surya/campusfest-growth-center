import importlib.util, io, contextlib
spec=importlib.util.spec_from_file_location('m',__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'model.py')); m=importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(m)
m.PEN=1.6
a={'C01':60000,'C02':28000,'C03':12000,'C04':85000,'C05':40000,'C06':18000,'C07':18000}
m.run(a,{'C02':.55},{'C02':100.0},0,0,150,'mix only')
m.run(a,{'C01':.78,'C02':.55},{'C02':100.0},60,.10,150,'full')
