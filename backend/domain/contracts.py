from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from domain import timing

Code=Annotated[str,Field(min_length=3,max_length=32,pattern=r"^[A-Z0-9]+(?:-[A-Z0-9]+)*$")]
Position=Annotated[int,Field(ge=0,le=100)]


class PointIn(BaseModel):
    # Extra keys let the two machines send their own timing marker spelling.
    model_config = ConfigDict(extra="allow")

    x: Position
    y: Position
    # Raw recorded interval.  Millisecond sheets stay within the legacy
    # 1..1000 range; fine (0.1 ms) sheets record tenfold values, which the
    # widened bound accepts before domain.timing converts them to ms.
    gap_ms: int=Field(ge=1,le=100_000)
    dwell_ms: int=Field(ge=1,le=400)
    gap_unit: str | None = None

    @model_validator(mode="after")
    def _resolve_gap_unit(self):
        marker = self.gap_unit
        if marker is None:
            marker = timing.unit_from_mapping(self.model_extra or {}, default=None)
        if marker is not None:
            self.gap_unit = timing.canonical_unit(marker)
        return self


class ScanIn(BaseModel):
    model_config = ConfigDict(extra="allow")

    code: Code
    frame_code: Code
    # Scan-sheet timing gear marker.  Old sheets omit it and default to ms.
    timing_unit: str | None = None
    points: list[PointIn]=Field(min_length=10,max_length=80)

    @model_validator(mode="after")
    def _resolve_timing_unit(self):
        marker = self.timing_unit
        if marker is None:
            marker = timing.unit_from_mapping(self.model_extra or {}, default=None)
        self.timing_unit = timing.canonical_unit(marker) if marker is not None else timing.MS
        return self


class ProofIn(BaseModel):
    code: Code
    frame_code: Code
    cluster_no: int=Field(ge=1,le=4)
    control_code: Code
    measured_density: int=Field(ge=0,le=1000)
    remaining_flashes: int=Field(ge=0,le=30)


class ArchiveIn(BaseModel):
    proof_code: Code
    archive_label: Code
