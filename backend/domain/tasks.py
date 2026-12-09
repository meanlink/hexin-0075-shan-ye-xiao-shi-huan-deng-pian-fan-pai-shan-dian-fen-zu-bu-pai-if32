from core.errors import DomainError
from domain.grouping import map_regions


def run(conn,kind,payload):
    if kind=="map_projection_flashes":
        force=bool(payload.get("force") or payload.get("rerun"))
        return map_regions(conn,payload["scan_id"],force=force)
    raise DomainError(400,"Unknown worker calculation")
