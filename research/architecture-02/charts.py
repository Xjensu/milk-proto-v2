from pathlib import Path
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np,os
from fanout import run
from summarize import rows
os.chdir(Path(__file__).resolve().parent)
navy,green,rust,blue='#15334d','#00766F','#b84926','#4776AB'
plt.rcParams.update({'text.color':navy,'axes.labelcolor':navy,'xtick.color':navy,'ytick.color':navy,'font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False})
def done(name,ax):
    ax.grid(axis='y',alpha=.2)
    ax.set_axisbelow(True)
    plt.tight_layout(pad=.4)
    plt.savefig(name+'.png',dpi=190)
    plt.close()
fig,ax=plt.subplots(figsize=(9,3.4))
for n,col,label,mark in [(1,rust,'Отдельная передача каждому','o'),(2,green,'Один шифротекст на группу','s')]:
    v=[run(10**8,j,1,12,60,32,'private' if n==1 else 'shared')[0] for j in range(1,13)]
    ax.plot(range(1,13),v,marker=mark,lw=2.5,label=label,color=col)
    ax.text(8.25,v[7]+12,'%.1f с'%v[7],color=col)
ax.axvline(5,color=navy,ls='--',alpha=.4)
ax.text(5.15,425,'Дальше ограничивает\nлокальная выдача',fontsize=10)
ax.set(xticks=range(1,13),xlabel='Количество получателей',ylabel='Время до последнего файла, с',ylim=(0,855))
ax.legend(frameon=False,loc='upper left')
done('group',ax)
fig,ax=plt.subplots(figsize=(9,3.3))
d=rows()
for j,(mode,col,lab) in enumerate([('one',rust,'Только 2,4 ГГц'),('fixed',blue,'Выбор канала'),('reuse',green,'Совместный план')]):
    v=[np.median(d[c,'short',100,mode][:,0]) for c in ['light_obstruction','weak_first_door','busy_24','severe_doors','rx_tx_self_interference']]
    bars=ax.bar(np.arange(5)+.26*(j-1),v,.245,label=lab,color=col)
    ax.bar_label(bars,fmt='%.1f',padding=2,fontsize=9)
ax.set(xticks=range(5),xticklabels=['Лёгкие условия','Узкий проход','Заняты 2,4 ГГц','Два барьера','Взаимные помехи'],ylabel='Медиана, с',ylim=(0,170))
ax.legend(ncol=3,frameon=False,loc='upper center')
done('chain',ax)
import csv
cells=list(csv.DictReader(open("stress.csv")))[:4][::-1]
def col(c):return [float(x[c]) for x in cells]
fig,ax=plt.subplots(figsize=(9,3))
for j,(lab,col,v) in enumerate([('Неподвижный план с завышенной оценкой',rust,col('stale_LP_s')),('Консервативная оценка',green,col('guarded_s')),('Выбор канала без совмещения краёв',blue,col('honest_fixed_s'))]):
    ax.plot([.25,.45,.65,.85],v,lw=2.5,marker='o',label=lab,color=col)
ax.set(xticks=[.25,.45,.65,.85],xlabel='Доля скорости каждого края при одновременной работе',ylabel='Медиана, с',ylim=(20,115))
ax.legend(frameon=False,loc='upper right',fontsize=10)
done('stress',ax)
