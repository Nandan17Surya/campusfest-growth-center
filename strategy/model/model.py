# Channel-level plan model. 2025 rates are from the dataset (b.py / v.py); PEN, lifts and allocations are assumptions.
H = {  # id: (name, spend25, regs25, show25, reg_per_ident, ident_per_reach, reach_per_rs)
 'C01':('Ambassadors',42000,520,.750,.867,.0067,2.12),
 'C02':('Paid social',93000,680,.500,.708,.0048,2.16),
 'C03':('Creators',59000,350,.500,.714,.0035,2.39),
 'C04':('College partners',31000,450,.856,.900,.0051,3.18),
 'C05':('Referrals',19000,350,.786,.854,.0084,2.57),
 'C06':('Organic',14000,250,.780,.862,.0064,3.22),
 'C07':('Community',16000,200,.825,.800,.0058,2.68)}
PEN=1.3  # marginal cost per registration above 2025 spend is 30% higher (diminishing returns)
def run(alloc, show_override, cpr_override, shuttle_add, recover, walkins=150, label=''):
    tot_reg=tot_att=tot_ident=tot_reach=0; rows=[]
    for k,(n,s25,r25,sh,rpi,ipr,rpr) in H.items():
        s=alloc[k]; cpr=cpr_override.get(k, s25/r25)
        regs = s/cpr if (s<=s25 or k in cpr_override) else r25 + (s-s25)/(cpr*PEN)
        show=show_override.get(k,sh)
        att_pre=regs*show; att=att_pre+(regs-att_pre)*recover
        ident=regs/rpi; reach=ident/ipr
        rows.append((n,s,round(regs),round(att),round(ident),round(reach)))
        tot_reg+=regs; tot_att+=att; tot_ident+=ident; tot_reach+=reach
    total=tot_att+shuttle_add+walkins
    spend=sum(alloc.values())
    print(f'== {label}: spend {spend} | ident {tot_ident:.0f} | regs {tot_reg:.0f} | reg-rate {tot_reg/tot_ident:.3f} | reg attendees {tot_att:.0f} | show {tot_att/tot_reg:.3f} | shuttle {shuttle_add} | walk-ins {walkins} | TOTAL {total:.0f} | Rs/att {spend/total:.0f} | reach needed {tot_reach:.0f} | ident/reach {tot_ident/tot_reach:.4f}')
    for r in rows: print('   ',r)
    return total
a25={'C01':42000,'C02':93000,'C03':59000,'C04':31000,'C05':19000,'C06':14000,'C07':16000}
run(a25,{},{},0,0,125,'2025 check')
base={'C01':60000,'C02':28000,'C03':12000,'C04':65000,'C05':45000,'C06':18000,'C07':18000}
# other base spend: shuttle 40k, no-show program 14k
B=dict(show={'C01':.80,'C02':.55},cpr={'C02':100.0},shuttle=150,rec=.17)
run(base,B['show'],B['cpr'],B['shuttle'],B['rec'],150,'BASE (+40k shuttle +14k no-show = 300k)')
# idea contributions: remove each
print('--- contributions (base minus base-without-idea)')
tb=run(base,B['show'],B['cpr'],150,B['rec'],150,'b')
no1=run(base,B['show'],B['cpr'],150,0,150,'no idea1')
# idea2: college partners back to 2025 spend, money not spent
a=dict(base); a['C04']=31000; no2=run(a,B['show'],B['cpr'],150,B['rec'],150,'no idea2')
a=dict(base); a['C05']=19000; no3=run(a,B['show'],B['cpr'],150,B['rec'],150,'no idea3')
no4=run(base,B['show'],B['cpr'],0,B['rec'],150,'no idea4')
a=dict(base); a['C01']=42000; s=dict(B['show']); s.pop('C01'); no5=run(a,s,B['cpr'],150,B['rec'],150,'no idea5')
print('contrib',{k:round(tb-v) for k,v in dict(i1=no1,i2=no2,i3=no3,i4=no4,i5=no5).items()})
stretch={'C01':70000,'C02':28000,'C03':12000,'C04':95000,'C05':60000,'C06':18000,'C07':18000}
# shuttle 55k (more routes), no-show 14k  -> total
print('stretch spend', sum(stretch.values())+55000+14000)
run(stretch,{'C01':.82,'C02':.55,'C04':.88,'C05':.80},{'C02':100.0},250,.30,150,'STRETCH')
