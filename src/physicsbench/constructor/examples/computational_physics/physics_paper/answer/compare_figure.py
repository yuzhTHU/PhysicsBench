"""Plot the reconstructed curves against points on the journal's vector paths."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def compare(reference, output):
    figdata = np.loadtxt(reference/"figure4_digitized.csv",delimiter=",",skiprows=1)
    sim = np.loadtxt(reference/"paper_curves.csv",delimiter=",",skiprows=1)[:len(figdata)]
    np.testing.assert_array_equal(figdata[:,0],sim[:,0])
    fig,axes=plt.subplots(2,3,figsize=(10.8,4.9),sharex=True,
                          gridspec_kw={"height_ratios":[2.4,1]},layout="constrained")
    for j,(title,color) in enumerate(zip(
            ["Optimal gain",r"Mean gain, $\lambda=1$",r"Mean gain, $\lambda=0.2$"],
            ["#193c68","#007374","#9d4926"],strict=True),1):
        t,y=sim[:,0],sim[:,j]
        ax,err=axes[:,j-1]
        ax.plot(t,y,color=color,lw=2,label="Matrix propagation")
        ax.plot(t[::8],figdata[::8,j],"o",markersize=4,mfc="white",mec=color,
                label="Published figure")
        ax.set_title(title); ax.set_ylim(bottom=0);ax.grid(alpha=.2)
        err.axhline(0,color=".5",lw=.7)
        diff=100*(y-figdata[:,j])/figdata[:,j].max()
        err.plot(t,diff,color=color,lw=1);err.grid(alpha=.2);err.set_xlabel("Time")
        err.set_ylim(-1,1)
    axes[0,0].legend(fontsize=8);axes[0,0].set_ylabel("Energy gain")
    axes[1,0].set_ylabel("Difference\n(% of peak)")
    fig.suptitle(r"Frame & Towne, figure 4: $Re=1000$, $\alpha=0$, $\beta=2$")
    fig.savefig(output,dpi=160)
    plt.close(fig)

def full_figure(reference, output):
    from matplotlib.lines import Line2D
    def load(name):
        return np.genfromtxt(reference/name,delimiter=",",names=True)
    sim = load("figure4_all_computed.csv")
    first = load("figure4_digitized.csv")
    others = load("figure4_other_waves.csv")
    right = load("figure4_panel_b_optimal.csv")
    waves = [("a0_b2","(0, 2)","#1f5378"),("a0p5_b2","(0.5, 2)","#908153"),
             ("a1_b2","(1, 2)","#c07838"),("a0_b1","(0, 1)","#393050"),
             ("a0_b3","(0, 3)","#528f79")]
    fig,axes=plt.subplots(1,2,figsize=(10.8,4.4),sharey=True)
    for panel,(ax,field,title) in enumerate(zip(axes,("mean_lambda1","mean_lambda0p2"),
                                               (r"(a)  $\lambda=1$",r"(b)  $\lambda=0.2$"),strict=True)):
        for key,_,color in waves:
            for metric,style,marker in [("optimal","--","x"),(field,"-","o")]:
                target = first[metric] if key=="a0_b2" else others[key+"_"+metric]
                if panel and metric=="optimal":
                    target=right[key]
                ax.plot(sim["t"],sim[key+"_"+metric],style,color=color,lw=1.6)
                ax.plot(sim["t"][::12],target[::12],ls="none",marker=marker,ms=3.4,
                        markeredgewidth=.85,mfc="white",color=color)
        ax.set_title(title,loc="left");ax.set(xlabel="Time",xlim=(0,200),ylim=(0,205))
        ax.grid(alpha=.16)
    axes[0].set_ylabel("Energy gain")
    handles=[Line2D([],[],color=c,lw=2,label=label) for _,label,c in waves]
    fig.legend(handles=handles,ncol=5,loc="lower center",frameon=False,
               title=r"Streamwise and spanwise wavenumbers $(\alpha,\beta)$",bbox_to_anchor=(.5,.035))
    fig.suptitle("Reproduction of Frame & Towne, figure 4",y=.99)
    fig.text(.5,.90,"Solid: mean gain     Dashed: optimal gain     Symbols: published curves",
             ha="center",fontsize=9)
    fig.subplots_adjust(top=.79,bottom=.27,left=.075,right=.98,wspace=.1)
    fig.savefig(output,dpi=165)
    plt.close(fig)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--full",type=Path,help="Also render both panels and all five wavenumbers")
    args=p.parse_args()
    compare(args.reference,args.output)
    if args.full:
        full_figure(args.reference,args.full)
