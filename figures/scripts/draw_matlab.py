"""Draw schematic figures (Fig 1, Fig 2) by driving local MATLAB engine.

Run:
    C:\\Users\\33092\\MatlabMCP\\.venv\\Scripts\\python.exe -W ignore ^
        paper/paper/batch02/figures/scripts/draw_matlab.py

MATLAB R2025b Engine API. Engine is started in-process and stays alive for the
whole drawing session.
"""
from __future__ import annotations

from pathlib import Path

import matlab.engine

OUT = Path(__file__).resolve().parents[1]

FIG1 = r"""
outdir = 'D:\trae\SafeSlack\paper\paper\batch02\figures';
fig = figure('Visible','off','Units','points','Position',[0 0 720 440], ...
    'PaperType','A4','PaperOrientation','landscape','PaperUnits','points','PaperPosition',[40 40 762 460]);
ax = axes('Parent',fig,'Units','normalized','Position',[0.02 0.06 0.96 0.88]);
axis(ax,[0 10 0 10]); axis(ax,'off'); hold(ax,'on');
text(ax,0.3,9.7,'SafeSlack dispatch architecture','FontWeight','bold','FontSize',13);
blue=[0.13 0.40 0.72]; grey=[0.42 0.42 0.42];
orange=[0.85 0.50 0.08]; green=[0.28 0.55 0.12];
B = [0.3 7.5 2.85 1.7; 3.55 7.5 3.1 1.7; 7.05 7.5 2.65 1.7; ...
     0.3 4.3 2.15 1.7; 2.75 4.3 2.15 1.7; 5.2 4.3 2.15 1.7; 7.65 4.3 2.15 1.7; ...
     2.4 1.6 3.1 1.5; 6.6 1.6 3.1 1.5];
T = {sprintf('Input confirmation\nconfirmed source / quantity\navailability / deadline / type'), ...
     sprintf('Common feasibility model\ndonation / receiver / vehicle\ncapacity / reachability'), ...
     sprintf('Objective isolation\nsame variables and\nconstraints for all methods'), ...
     sprintf('Stage 1\nmaximize service\nquantity Q'), ...
     sprintf('Stage 2\nrobust deliverable\nquantity Q_rob'), ...
     sprintf('Stage 3\nminimum effective\nslack M'), ...
     sprintf('Stage 4\nweighted aggregate\nslack S'), ...
     sprintf('Frozen-plan replay\n15-min delay propagation\nno re-optimization'), ...
     sprintf('Reported metrics\ndelivered / min slack\nfrozen retention')};
C = [grey; blue; grey; blue; blue; blue; blue; orange; green];
for i=1:9
    b = B(i,:);
    rectangle('Parent',ax,'Position',b,'Curvature',[0.06 0.06], ...
        'FaceColor',C(i,:),'EdgeColor',[0.2 0.2 0.2],'LineWidth',0.7);
    text(ax,b(1)+b(3)/2,b(2)+b(4)/2,T{i},'FontSize',8,'Color','w', ...
        'HorizontalAlignment','center','VerticalAlignment','middle');
end
A = [1.7 7.5 1.7 6.3; 5.1 7.5 5.1 6.3; 8.4 7.5 8.4 6.3; ...
     1.5 4.3 3.3 3.1; 4.7 4.3 7.1 3.1; 5.5 2.35 6.6 2.35];
AC = [grey; blue; grey; orange; orange; green];
for i=1:6
    a=A(i,:); plot(ax,[a(1) a(3)],[a(2) a(4)],'-','Color',AC(i,:),'LineWidth',1);
end
text(ax,5,9.55,'data and constraints','HorizontalAlignment','center','FontSize',9,'Color',grey,'FontAngle','italic');
text(ax,5,6.12,'optimization','HorizontalAlignment','center','FontSize',9,'Color',blue,'FontAngle','italic');
text(ax,5,3.35,'evaluation','HorizontalAlignment','center','FontSize',9,'Color',orange,'FontAngle','italic');
print(fig,fullfile(outdir,'figure1_architecture_matlab.pdf'),'-dpdf','-vector');
close(fig);
disp('MATLAB wrote figure1_architecture_matlab.pdf');
"""

FIG2 = r"""
outdir = 'D:\trae\SafeSlack\paper\paper\batch02\figures';
fig = figure('Visible','off','Units','points','Position',[0 0 720 380], ...
    'PaperType','A4','PaperOrientation','landscape','PaperUnits','points','PaperPosition',[40 100 762 320]);
ax = axes('Parent',fig,'Units','normalized','Position',[0.05 0.1 0.9 0.8]);
axis(ax,[-2 112 -1.3 3]); axis(ax,'off'); hold(ax,'on');
text(ax,-1.5,2.9,'Effective slack is the tightest residual margin','FontWeight','bold','FontSize',12);
blue=[0.13 0.40 0.72]; red=[0.70 0.09 0.17]; grey=[0.42 0.42 0.42]; green=[0.28 0.55 0.12];
handoff=42; donor=78; recv=64; vend=96; vret=71; slack=recv-handoff;
plot(ax,[0 108],[0 0],'-','Color',[0.2 0.2 0.2],'LineWidth',1);
plot(ax,[105 108],[0.8 0],'-','Color',[0.2 0.2 0.2],'LineWidth',1);
plot(ax,[105 108],[-0.8 0],'-','Color',[0.2 0.2 0.2],'LineWidth',1);
text(ax,109,0,'time','FontSize',9,'VerticalAlignment','middle');
marks=[handoff recv donor vend]; ly=[1.05 1.05 0.72 0.72];
labs={'handoff','receiver closing','donor deadline','vehicle shift end'};
cols={blue red grey grey};
for i=1:4
    x=marks(i); plot(ax,[x x],[-0.12 0.98],'--','Color',cols{i},'LineWidth',1);
    text(ax,x,ly(i),labs{i},'FontSize',8,'Color',cols{i}, ...
        'HorizontalAlignment','center','VerticalAlignment','bottom');
end
plot(ax,[0 handoff],[0.35 0.35],'-','Color',blue,'LineWidth',3);
plot(ax,[0 handoff],[0.35 0.35],'o','Color',blue,'MarkerSize',6,'MarkerFaceColor',blue);
text(ax,handoff/2,0.55,'depart -> handoff','FontSize',8,'Color',blue,'HorizontalAlignment','center');
plot(ax,[handoff vret],[0.05 0.05],'-','Color',green,'LineWidth',2.2);
plot(ax,vret,0.05,'o','Color',green,'MarkerSize',6,'MarkerFaceColor',green);
text(ax,(handoff+vret)/2,-0.42,'return to base','FontSize',8,'Color',green,'HorizontalAlignment','center');
PX = [handoff handoff vret; recv donor vend; 2.35 -0.72 -0.72];
PC = {red, grey, grey};
for i=1:3
    x1=PX(1,i); x2=PX(2,i); y=PX(3,i); c=PC{i};
    plot(ax,[x1 x2],[y y],'-','Color',c,'LineWidth',1.2);
    plot(ax,[x1 x1+1.5],[y y+0.6],'-','Color',c,'LineWidth',1.2);
    plot(ax,[x1 x1+1.5],[y y-0.6],'-','Color',c,'LineWidth',1.2);
    plot(ax,[x2 x2-1.5],[y y+0.6],'-','Color',c,'LineWidth',1.2);
    plot(ax,[x2 x2-1.5],[y y-0.6],'-','Color',c,'LineWidth',1.2);
end
text(ax,(handoff+recv)/2,2.55,sprintf('effective slack = %d min\n(receiver closing is binding)',slack), ...
    'FontSize',9,'Color',red,'FontWeight','bold','HorizontalAlignment','center');
text(ax,(handoff+donor)/2,-0.88,sprintf('donor margin %d',donor-handoff), ...
    'FontSize',8,'Color',grey,'HorizontalAlignment','center','VerticalAlignment','top');
text(ax,(vret+vend)/2,-0.88,sprintf('return margin %d',vend-vret), ...
    'FontSize',8,'Color',grey,'HorizontalAlignment','center','VerticalAlignment','top');
print(fig,fullfile(outdir,'figure2_slack_matlab.pdf'),'-dpdf','-vector');
close(fig);
disp('MATLAB wrote figure2_slack_matlab.pdf');
"""


def main():
    print("Starting MATLAB engine...", flush=True)
    eng = matlab.engine.start_matlab("-nosplash -nodesktop")
    print("Engine ready.", flush=True)

    print("Drawing Fig 1 (architecture)...", flush=True)
    eng.eval(FIG1, nargout=0)
    print("Drawing Fig 2 (slack timeline)...", flush=True)
    eng.eval(FIG2, nargout=0)

    for name in ["figure1_architecture_matlab.pdf", "figure2_slack_matlab.pdf"]:
        p = OUT / name
        print(f"  {name}: {p.stat().st_size if p.exists() else 'MISSING'}", flush=True)
    eng.exit()


if __name__ == "__main__":
    main()
