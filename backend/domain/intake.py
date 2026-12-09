from psycopg.errors import UniqueViolation

from core.jobs import enqueue
from domain import frames, timing
from domain.contracts import ScanIn


def register(conn,body: ScanIn,actor):
    frames.frame(conn,body.frame_code)
    unit=body.timing_unit or timing.MS

    # Retrying the same scan sheet code must return the original record
    # instead of creating a second sheet (and a second mapping pipeline).
    existing=conn.execute(
        "SELECT id, job_id FROM contact_scans WHERE code=%s",(body.code,),
    ).fetchone()
    if existing is not None:
        return {"scan_id":existing["id"],"job_id":existing["job_id"],
                "timing_unit":unit,"reused":True}

    try:
        with conn.transaction():
            item=conn.execute(
                "INSERT INTO contact_scans(code,frame_code,started_by,timing_unit,gap_unit,time_unit) "
                "VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
                (body.code,body.frame_code,actor,unit,unit,unit),
            ).fetchone()
            with conn.cursor() as cursor:
                cursor.executemany(
                    "INSERT INTO flash_points(scan_id,position,x,y,gap_ms,dwell_ms,gap_unit) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    [(item["id"],pos,p.x,p.y,p.gap_ms,p.dwell_ms,p.gap_unit or unit)
                     for pos,p in enumerate(body.points,1)],
                )
            job=enqueue(conn,"map_projection_flashes",{"scan_id":item["id"]})
            conn.execute("UPDATE contact_scans SET job_id=%s WHERE id=%s",(job["id"],item["id"]))
    except UniqueViolation:
        # A concurrent retry won the insert; hand back the stored record.
        row=conn.execute(
            "SELECT id, job_id FROM contact_scans WHERE code=%s",(body.code,),
        ).fetchone()
        return {"scan_id":row["id"],"job_id":row["job_id"],
                "timing_unit":unit,"reused":True}
    return {"scan_id":item["id"],"job_id":job["id"],"timing_unit":unit}
