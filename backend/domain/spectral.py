import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

from domain import timing


def labels(features,count,seed):
    return SpectralClustering(n_clusters=count,affinity="rbf",gamma=1.0,n_init=15,random_state=seed).fit_predict(features)


def _gap_value(point, scan_unit):
    unit = point.get("gap_unit") if hasattr(point, "get") else None
    return timing.gap_to_ms(point["gap_ms"], unit or scan_unit or timing.MS)


def fit(points, gap_unit=timing.MS, unit=None, time_unit=None, timing_unit=None):
    # The timing marker may be supplied under any of the common keyword names.
    scale = gap_unit or unit or time_unit or timing_unit or timing.MS
    matrix=np.asarray(
        [[p["x"], p["y"], np.log1p(_gap_value(p, scale)), np.log1p(p["dwell_ms"])]
         for p in points],
        dtype=float,
    )
    if len(set(map(tuple,matrix)))<4:
        raise ValueError("Insufficient distinct flash observations")
    features=StandardScaler().fit_transform(matrix)
    candidates=[]
    for count in (2,3):
        membership=labels(features,count,75)
        if len(set(membership))==count and min(np.bincount(membership))>=3:
            candidates.append((silhouette_score(features,membership),count,membership))
    if not candidates:
        raise ValueError("Spectral grouping lacks three points in every region")
    separation,count,membership=max(candidates,key=lambda option:option[0])
    moved=features+np.random.default_rng(75).normal(0,0.023,features.shape)
    stability=float(adjusted_rand_score(membership,labels(moved,count,76)))
    order=sorted(range(count),key=lambda group:matrix[membership==group,0].mean())
    codes={group:index+1 for index,group in enumerate(order)}
    return [codes[int(group)] for group in membership],float(separation),stability
