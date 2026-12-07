"""Draw the Hong Kong road-network figure (Fig 4) with local MATLAB.

Reads web/assets/hk_scene.json (OpenStreetMap geometry) and plots the directed
road graph, donors, receivers, base and an illustrative assignment using the
MATLAB engine.
"""
from __future__ import annotations

import json
from pathlib import Path

import matlab.engine

ROOT = Path(__file__).resolve().parents[5]
OUT = Path(__file__).resolve().parents[1]
SCENE = ROOT / "web" / "assets" / "hk_scene.json"


def main():
    scene = json.loads(SCENE.read_text(encoding="utf-8"))
    print("Starting MATLAB engine...", flush=True)
    eng = matlab.engine.start_matlab("-nosplash -nodesktop")

    # Downsample roads for a clean figure: keep major classes only
    roads = [r for r in scene["roads"] if r.get("hw") in
             ("primary", "trunk", "secondary", "tertiary")]
    # Use segments: build separate arrays via NaN separators
    lat_all, lon_all = [], []
    for r in roads:
        pts = r["pts"]
        lat_all.extend([p[0] for p in pts] + [float("nan")])
        lon_all.extend([p[1] for p in pts] + [float("nan")])
    eng.workspace["road_lat"] = matlab.double(lat_all)
    eng.workspace["road_lon"] = matlab.double(lon_all)

    donors = scene["donors"]
    recvs = scene["receivers"]
    base = scene["base"]
    eng.workspace["don_lat"] = matlab.double([d["xy"][0] for d in donors])
    eng.workspace["don_lon"] = matlab.double([d["xy"][1] for d in donors])
    eng.workspace["rec_lat"] = matlab.double([r["xy"][0] for r in recvs])
    eng.workspace["rec_lon"] = matlab.double([r["xy"][1] for r in recvs])
    eng.workspace["base_lat"] = matlab.double([base[0]])
    eng.workspace["base_lon"] = matlab.double([base[1]])

    # illustrative assignments: first 4 donors -> nearest receiver
    pairs = []
    for d in donors[:4]:
        target = min(recvs, key=lambda r: (r["xy"][0] - d["xy"][0]) ** 2 +
                     (r["xy"][1] - d["xy"][1]) ** 2)
        pairs.append([d["xy"][0], d["xy"][1], target["xy"][0], target["xy"][1]])
    eng.workspace["pair_mat"] = matlab.double(pairs)

    code = r"""
outdir = 'D:\trae\SafeSlack\paper\paper\batch02\figures';
fig = figure('Visible','off','Units','points','Position',[0 0 700 480], ...
    'PaperType','A4','PaperOrientation','landscape','PaperUnits','points', ...
    'PaperPosition',[40 40 762 470]);
ax = axes('Parent',fig,'Units','normalized','Position',[0.07 0.1 0.9 0.84]);
hold(ax,'on');
plot(ax,road_lon,road_lat,'-','Color',[0.72 0.72 0.72],'LineWidth',0.5);
for i=1:size(pair_mat,1)
    annotation(fig,'arrow', ...
        [(pair_mat(i,2)-min(road_lon))/(max(road_lon)-min(road_lon)) ...
         (pair_mat(i,4)-min(road_lon))/(max(road_lon)-min(road_lon))], ...
        [(pair_mat(i,1)-min(road_lat))/(max(road_lat)-min(road_lat)) ...
         (pair_mat(i,3)-min(road_lat))/(max(road_lat)-min(road_lat))], ...
        'Color',[0.13 0.40 0.72],'LineWidth',1);
end
plot(ax,don_lon,don_lat,'s','MarkerSize',7,'MarkerFaceColor',[0.13 0.40 0.72], ...
    'MarkerEdgeColor','w','LineStyle','none');
plot(ax,rec_lon,rec_lat,'^','MarkerSize',8,'MarkerFaceColor',[0.70 0.09 0.17], ...
    'MarkerEdgeColor','w','LineStyle','none');
plot(ax,base_lon,base_lat,'p','MarkerSize',12,'MarkerFaceColor',[0.88 0.51 0.08], ...
    'MarkerEdgeColor','w','LineStyle','none');
xlabel(ax,'Longitude'); ylabel(ax,'Latitude');
text(ax,0.02,1.02,'Directed Hong Kong road-network instance','Units','normalized', ...
    'FontWeight','bold','FontSize',12,'Color',[0.15 0.15 0.15]);
legend(ax,{'Roads','Donors','Receivers','Base'},'Location','northwest', ...
    'FontSize',9,'AutoUpdate','off');
axis(ax,'equal'); axis(ax,'tight'); grid(ax,'on'); grid(ax,'minor');
set(ax,'GridAlpha',0.1);
print(fig,fullfile(outdir,'figure4_hong_kong_matlab.pdf'),'-dpdf','-vector');
close(fig);
disp('MATLAB wrote figure4_hong_kong_matlab.pdf');
"""
    print("Drawing Fig 4 (Hong Kong road network)...", flush=True)
    eng.eval(code, nargout=0)

    out = OUT / "figure4_hong_kong.matlab.pdf"
    src = OUT / "figure4_hong_kong_matlab.pdf"
    if src.exists():
        out.write_bytes(src.read_bytes())
        print(f"  figure4_hong_kong.matlab.pdf: {out.stat().st_size}", flush=True)
    eng.exit()


if __name__ == "__main__":
    main()
