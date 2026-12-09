from hashlib import sha256
import json

from domain import scans, spectral, timing


def _groups_from_rows(rows):
    return [
        {"region": row["region"], "count": row["count"],
         "bounds": [row["x_min"], row["x_max"], row["y_min"], row["y_max"]]}
        for row in rows
    ]


def stored_groups(conn, item):
    rows = conn.execute(
        "SELECT cluster_no AS region, point_count AS count, x_min, x_max, y_min, y_max "
        "FROM flash_clusters WHERE scan_id=%s ORDER BY cluster_no", (item,),
    ).fetchall()
    return _groups_from_rows(rows)


def map_regions(conn,item,*,force=False,**_options):
    row=scans.scan(conn,item,lock=True)
    status=row["status"]
    scan_unit=row["timing_unit"] if "timing_unit" in row.keys() else timing.MS

    # Archived sheets are frozen: reruns must never touch their partition.
    if status=="archived":
        return {"state":"archived","processed":False,"timing_unit":scan_unit,
                "groups":stored_groups(conn,item)}

    # A successful map is the stable record.  Retrying the same mapping is a
    # no-op so the same record never produces a second set of regions.
    if status=="mapped" and not force:
        return {"state":"mapped","processed":False,"timing_unit":scan_unit,
                "groups":stored_groups(conn,item),
                "stability":row["fit_stability"]}

    points=scans.points(conn,item)
    try:
        labels,separation,stability=spectral.fit(points,gap_unit=scan_unit)
    except ValueError as error:
        # Clustering failed: keep any previously committed partition instead
        # of leaving the sheet without its original flash zones.
        previous=stored_groups(conn,item)
        if previous:
            conn.execute("UPDATE contact_scans SET status='mapped' WHERE id=%s",(item,))
            return {"state":"mapped","processed":False,"restored":True,
                    "reason":str(error),"timing_unit":scan_unit,
                    "groups":previous,"stability":row["fit_stability"]}
        conn.execute("UPDATE contact_scans SET status='unstable' WHERE id=%s",(item,))
        return {"state":"unstable","reason":str(error),"timing_unit":scan_unit}

    groups={}
    for point,group in zip(points,labels,strict=True):
        groups.setdefault(group,[]).append(point)
    output=[]
    for group, members in sorted(groups.items()):
        x=[p["x"] for p in members]
        y=[p["y"] for p in members]
        output.append({"region":group,"count":len(members),"bounds":[min(x),max(x),min(y),max(y)]})

    # Replace the whole partition in one transaction.  Deleting first makes
    # a rerun (including one that found partial rows from an earlier attempt)
    # idempotent: retrying a record can never duplicate regions/assignments.
    with conn.cursor() as cursor:
        cursor.execute("DELETE FROM flash_assignments WHERE scan_id=%s",(item,))
        cursor.execute("DELETE FROM flash_clusters WHERE scan_id=%s",(item,))
        cursor.executemany(
            "INSERT INTO flash_clusters(scan_id,cluster_no,point_count,x_min,x_max,y_min,y_max) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s)",
            [(item,g["region"],g["count"],*g["bounds"]) for g in output],
        )
        cursor.executemany("INSERT INTO flash_assignments(scan_id,position,cluster_no) VALUES (%s,%s,%s)",
                           [(item,p["position"],label) for p,label in zip(points,labels,strict=True)])
    state="mapped" if separation>=0.35 and stability>=0.75 else "unstable"
    digest=sha256(json.dumps(points,sort_keys=True,default=str).encode()).hexdigest()
    conn.execute("UPDATE contact_scans SET status=%s,fit_stability=%s,fit_digest=%s "
                 "WHERE id=%s",
                 (state,stability,digest,item))
    return {"state":state,"method":"RBF spectral clustering and perturbed rerun",
            "timing_unit":scan_unit,"groups":output,
            "stability":round(stability,6),"silhouette":round(separation,6),"digest":digest}
