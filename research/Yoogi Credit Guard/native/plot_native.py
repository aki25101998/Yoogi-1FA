"""Chart the fixed-rule MT5 portfolio across rolling historical windows."""
from pathlib import Path
import sys

import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

native=Path(__file__).resolve().parent
bars=pd.read_csv(native/'Credit-CombinedV3.csv',parse_dates=['date'],date_format='%Y.%m.%d').set_index('date')
observed=bars.equity
month=observed.resample('ME').last()
month=month.loc[month.index<=observed.index[-1]]
values=((month/month.shift(60)).pow(1./5)-1.).dropna()
plt.rcParams.update({'font.family':'Segoe UI','font.size':11,'text.color':'#18252b','axes.labelcolor':'#18252b',
                     'axes.edgecolor':'#d8e4e5','axes.axisbelow':True,'xtick.color':'#495d62','ytick.color':'#495d62'})
fig,(upper,lower)=plt.subplots(2,1,figsize=(11,7.25),sharex=True,gridspec_kw={'height_ratios':[1,1.05]})
fig.patch.set_facecolor('#f5f8f8')
for ax in (upper,lower):
    ax.set_facecolor('#ffffff')
    ax.spines[['top','right']].set_visible(False)
    ax.grid(axis='y',color='#e4ecec',alpha=.9)
upper.plot(observed.index,observed/100000,color='#11665d',lw=1.9)
upper.set_yscale('log')
upper.set_yticks([1,2,4,8],labels=['1×','2×','4×','8×'])
upper.set_ylim(.74,10.8)
upper.set_ylabel('So với vốn ban đầu')
upper.set_title('Equity mô phỏng trên MT5',loc='left',fontweight='semibold',fontsize=13,pad=10)
upper.annotate('860.251 USD',xy=(observed.index[-1],observed.iloc[-1]/100000),xytext=(-8,10),
               textcoords='offset points',ha='right',color='#0b5148',fontweight='bold')
lower.plot(values.index,values,color='#11665d',lw=1.95,label='CAGR 5 năm')
lower.axhline(.15,color='#9b5618',lw=1.35,ls=(0,(4,3)),label='Mục tiêu 15%/năm')
lower.axhline(values.median(),color='#6b7e85',lw=.95,ls=(0,(2,3)),label='Trung vị 11,86%/năm')
lower.set_ylim(0.,.225)
lower.yaxis.set_major_formatter(ticker.PercentFormatter(xmax=1,decimals=0))
lower.set_title('Lợi nhuận kép theo cửa sổ 5 năm',loc='left',fontweight='semibold',fontsize=13,pad=10)
lower.legend(loc='lower center',bbox_to_anchor=(.5,-.37),ncol=3,frameon=False)
fig.suptitle('Yoogi Credit Guard · 2008–2026',x=.09,y=.974,ha='left',fontsize=20,fontweight='bold')
fig.text(.09,.909,'Dữ liệu ETF theo ngày, sau phí giao dịch mô phỏng',fontsize=11,color='#495d62')
fig.subplots_adjust(left=.09,right=.974,top=.839,bottom=.17,hspace=.32)
fig.text(.09,.049,'43/167 cửa sổ 5 năm đạt 15%/năm. Các cửa sổ chồng lấn theo tháng.',fontsize=10,color='#495d62')
fig.savefig(Path(sys.argv[1]),dpi=155,facecolor=fig.get_facecolor())
