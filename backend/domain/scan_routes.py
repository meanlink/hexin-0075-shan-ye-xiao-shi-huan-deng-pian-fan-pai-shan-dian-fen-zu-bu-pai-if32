from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from core.errors import DomainError
from core.jobs import enqueue
from domain import archive, intake, proofs, scans
from domain.contracts import ArchiveIn, ProofIn, ScanIn

router=APIRouter(prefix="/contact-scans",tags=["Flash clustering and local retake proof"])


@router.post("",status_code=202)
def submit(body: ScanIn,user=Depends(allow("operator"))):
    with transaction() as conn:
        return intake.register(conn,body,user["id"])


@router.get("/{item}")
def detail(item: int,_=Depends(allow())):
    with transaction() as conn:
        return scans.detail(conn,item)


@router.post("/{item}/proofs",status_code=201)
def record(item: int,body: ProofIn,user=Depends(allow("operator"))):
    with transaction() as conn:
        return proofs.verify(conn,scans.scan(conn,item,lock=True),body,user["id"])


@router.post("/{item}/archive")
def file_card(item: int,body: ArchiveIn,user=Depends(allow("admin"))):
    with transaction() as conn:
        return archive.sign(conn,scans.scan(conn,item,lock=True),body,user["id"])


def _schedule_rerun(conn,item):
    scan=scans.scan(conn,item,lock=True)
    if scan["status"]=="archived":
        raise DomainError(409,"Archived scan keeps its original partition and cannot be rerun")
    # Once a retake proof binds a zone, the partition is part of the
    # retake evidence and must not be recomputed.
    bound=conn.execute(
        "SELECT 1 FROM retake_proofs WHERE scan_id=%s LIMIT 1",(item,),
    ).fetchone()
    if bound is not None:
        raise DomainError(409,"Retake records already bind the selected zone; the partition is fixed")
    job=enqueue(conn,"map_projection_flashes",{"scan_id":item,"rerun":True})
    conn.execute("UPDATE contact_scans SET job_id=%s WHERE id=%s",(job["id"],item))
    return {"scan_id":item,"job_id":job["id"],"state":"queued","rerun":True}


# The ticket wording calls this a rerun/retry of the same scan record; accept
# the common route spellings so operational clients can retry either way.
@router.post("/{item}/retry",status_code=202)
@router.post("/{item}/rerun",status_code=202)
@router.post("/{item}/recluster",status_code=202)
@router.post("/{item}/reprocess",status_code=202)
def rerun(item: int,user=Depends(allow("operator"))):
    with transaction() as conn:
        return _schedule_rerun(conn,item)
