import json, glob, math, numpy as np, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
FD='/usr/local/lib/python3.13/site-packages/koreanize_matplotlib/fonts/'
for f in ('NanumGothic.ttf','NanumGothicBold.ttf'): fm.fontManager.addfont(FD+f)
plt.rcParams.update({'font.family':'NanumGothic','axes.unicode_minus':False,'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
R='/mnt/project-files/rev22_control/hw_classic/report/'
C={'PID':'#2a6fb0','LQR':'#d1495b','LMPC':'#2e9e6b'}; INK='#222'; GRID='#e6e6e6'
def load(nm):
    f=glob.glob(R+f'raw/trials/{nm}_v0__*/*.csv')[0]; d=np.genfromtxt(f,delimiter=',',names=True)
    ph=np.degrees(np.arctan2(np.sin(d['alpha']-np.pi),np.cos(d['alpha']-np.pi)))
    return d['t'],ph,np.degrees(d['theta']),d['theta_dot'],d['iq']*0.01
D={k:load(k) for k in C}
S=json.load(open(R+'raw/sim_overlay.json'))
# fig1: whole trial, 3 rows
fig,ax=plt.subplots(3,1,figsize=(9,7.2),sharex=True)
for k,(t,ph,th,v,i) in D.items():
    ax[0].plot(t,ph,color=C[k],lw=1.1,label=k); ax[1].plot(t,v,color=C[k],lw=1.0); ax[2].plot(t,i,color=C[k],lw=0.7,alpha=0.85)
ax[0].axhspan(-5,5,color='#999',alpha=0.15,lw=0); ax[0].set_ylabel('진자 각도 (위=0) [°]'); ax[0].set_ylim(-190,190); ax[0].set_yticks([-180,-90,0,90,180])
ax[0].legend(loc='upper right',frameon=False,ncol=3)
ax[1].axhline(15,color='#555',ls='--',lw=0.8); ax[1].axhline(-15,color='#555',ls='--',lw=0.8); ax[1].text(14.9,15.3,'안전정지 15 rad/s',ha='right',fontsize=8.5,color='#555')
ax[1].set_ylabel('팔 속도 [rad/s]'); ax[1].set_ylim(-17,17)
ax[2].set_ylabel('전류 명령 [A]'); ax[2].set_ylim(-1.7,1.7); ax[2].set_xlabel('시간 [s]')
for a in ax: a.grid(color=GRID)
ax[0].set_title('그림 1. 실물 15초 시험: 매달린 상태에서 스윙업 후 균형 (세 제어기 모두 첫 시도)',loc='left',fontsize=11.5,color=INK,fontweight='bold')
fig.tight_layout(); fig.savefig(R+'figures/fig1_trials.png',dpi=170); plt.close(fig)
# fig2: balance zoom 3..15 s pendulum + current per controller
fig,ax=plt.subplots(2,3,figsize=(10,5.2),sharex=True,sharey='row')
for j,(k,(t,ph,th,v,i)) in enumerate(D.items()):
    b=t>=3
    ax[0,j].plot(t[b],ph[b],color=C[k],lw=0.9); ax[0,j].axhspan(-5,5,color='#999',alpha=0.12,lw=0); ax[0,j].set_ylim(-5.5,5.5)
    ax[1,j].plot(t[b],i[b],color=C[k],lw=0.5); ax[1,j].set_ylim(-1.7,1.7)
    rms=np.sqrt(np.mean(ph[b]**2)); sat=100*np.mean(np.abs(i[b])>=1.49); irms=np.sqrt(np.mean(i[b]**2))
    ax[0,j].set_title(f'{k}: 흔들림 RMS {rms:.2f}°',fontsize=10.5,color=C[k],loc='left')
    ax[1,j].set_title(f'전류 RMS {irms:.2f} A, 포화 {sat:.0f}%',fontsize=9.5,color='#444',loc='left')
    ax[1,j].set_xlabel('시간 [s]'); ax[0,j].grid(color=GRID); ax[1,j].grid(color=GRID)
    if k=='LMPC': ax[0,j].annotate('12.1 s부터 진자 값 고정\n(마찰로 멈춤 추정)',xy=(13.2,-0.8),xytext=(9.3,-3.8),fontsize=8.5,color='#444',arrowprops=dict(arrowstyle='->',color='#666'))
ax[0,0].set_ylabel('진자 각도 [°]'); ax[1,0].set_ylabel('전류 명령 [A]')
fig.suptitle('그림 2. 균형 구간(3~15 s) 확대: 셋 다 ±5° 안, LQR은 전류가 ±1.5 A 사이를 오감',x=0.01,ha='left',fontsize=11.5,fontweight='bold',color=INK)
fig.tight_layout(); fig.savefig(R+'figures/fig2_balance.png',dpi=170); plt.close(fig)
# fig3: sim vs real (pendulum, first 4 s)
fig,ax=plt.subplots(1,3,figsize=(10,3.4),sharey=True)
for j,(k,(t,ph,th,v,i)) in enumerate(D.items()):
    ts=np.arange(1,1501)*0.01; ps=np.degrees(np.arctan2(np.sin(np.array(S[k]['pend'])),np.cos(np.array(S[k]['pend']))))
    if np.sign(ps[20])!=np.sign(ph[20]): ps=-ps   # mirror: first kick direction is set by a sub-degree rest offset
    m=t<=4; ax[j].plot(t[m],ph[m],color=C[k],lw=1.4,label='실물'); ax[j].plot(ts[ts<=4],ps[ts<=4],color='#333',lw=1.0,ls='--',label='시뮬 (맞춘 모델, 방향 맞춤)')
    ax[j].set_title(k,loc='left',color=C[k]); ax[j].set_xlabel('시간 [s]'); ax[j].grid(color=GRID)
ax[0].set_ylabel('진자 각도 (위=0) [°]'); ax[0].legend(frameon=False,fontsize=8.5,loc='lower right')
fig.suptitle('그림 3. 스윙업 구간의 실물과 시뮬레이션 비교 (같은 제어기·같은 출발)',x=0.01,ha='left',fontsize=11.5,fontweight='bold',color=INK)
fig.tight_layout(); fig.savefig(R+'figures/fig3_sim_vs_real.png',dpi=170); plt.close(fig)
# fig4: identified vs CAD/old assumptions
fig,ax=plt.subplots(1,2,figsize=(10,3.3))
lab=['γ/β₂','δ/β₂ ÷100','β/β₂']; cad=[0.660,0.809,0.997]; hw=[0.643,0.814,1.041]
x=np.arange(3); ax[0].bar(x-0.18,cad,0.36,color='#bbb',label='CAD 계산'); ax[0].bar(x+0.18,hw,0.36,color='#2a6fb0',label='실물 로그 맞춤')
for xi,a,b in zip(x,cad,hw): ax[0].text(xi-0.18,a+0.02,f'{a:.3f}',ha='center',fontsize=8.5); ax[0].text(xi+0.18,b+0.02,f'{b:.3f}',ha='center',fontsize=8.5)
ax[0].set_xticks(x); ax[0].set_xticklabels(lab); ax[0].set_ylim(0,1.25); ax[0].legend(frameon=False,fontsize=8.5); ax[0].set_title('진자 식 (R² 0.99)',loc='left')
lab=['팔 관성 α\n[×0.01 kg·m²]','점성 [N·m·s]','쿨롱 [N·m]']; old=[2.24,0.12,0.40]; hw=[2.40,0.155,0.30]
ax[1].bar(x-0.18,old,0.36,color='#bbb',label='이전 설계 가정 (ident09)'); ax[1].bar(x+0.18,hw,0.36,color='#d1495b',label='실물 로그 맞춤')
for xi,a,b in zip(x,old,hw): ax[1].text(xi-0.18,a+0.04,f'{a:g}',ha='center',fontsize=8.5); ax[1].text(xi+0.18,b+0.04,f'{b:g}',ha='center',fontsize=8.5)
ax[1].set_xticks(x); ax[1].set_xticklabels(lab); ax[1].set_ylim(0,2.9); ax[1].legend(frameon=False,fontsize=8.5); ax[1].set_title('팔 식 (R² 0.92, 실효 지연 15 ms)',loc='left')
fig.suptitle('그림 4. SAC/PPO 실물 로그 14개로 다시 맞춘 모델 값',x=0.01,ha='left',fontsize=11.5,fontweight='bold',color=INK)
fig.tight_layout(); fig.savefig(R+'figures/fig4_model_fit.png',dpi=170); plt.close(fig)
print('figs ok')
