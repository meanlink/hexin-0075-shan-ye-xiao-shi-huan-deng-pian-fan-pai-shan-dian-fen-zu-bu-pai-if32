-- Timing-scale marker for scan sheets.
--
-- Two copy machines recorded the same flash intervals on different scales:
-- the legacy machine used milliseconds (the original gap_ms CHECK limited
-- readings to 1..1000), the fine gear used tenths of a millisecond, whose
-- raw numbers exceed the old range.  Every scan sheet now carries the
-- marker; rows created by earlier migrations default to 'ms', which keeps
-- archived sheets interpreted exactly as before.
ALTER TABLE contact_scans ADD COLUMN IF NOT EXISTS timing_unit text NOT NULL DEFAULT 'ms';
ALTER TABLE contact_scans ADD COLUMN IF NOT EXISTS gap_unit text NOT NULL DEFAULT 'ms';
ALTER TABLE contact_scans ADD COLUMN IF NOT EXISTS time_unit text NOT NULL DEFAULT 'ms';
ALTER TABLE contact_scans DROP CONSTRAINT IF EXISTS contact_scans_timing_unit_check;
ALTER TABLE contact_scans ADD CONSTRAINT contact_scans_timing_unit_check
    CHECK (timing_unit IN ('ms', 'dms'));

-- Per-point marker so a sheet may mix the two scales if ever needed; the
-- scan-level marker is the source of truth for the two-machine records.
ALTER TABLE flash_points ADD COLUMN IF NOT EXISTS gap_unit text NOT NULL DEFAULT 'ms';
ALTER TABLE flash_points DROP CONSTRAINT IF EXISTS flash_points_gap_unit_check;
ALTER TABLE flash_points ADD CONSTRAINT flash_points_gap_unit_check
    CHECK (gap_unit IN ('ms', 'dms'));

-- Widen the raw recorded interval range: fine-gear readings are tenfold
-- numbers (up to 100000 tenths-of-a-ms == 10000 ms) before normalisation.
ALTER TABLE flash_points DROP CONSTRAINT IF EXISTS flash_points_gap_ms_check;
ALTER TABLE flash_points ADD CONSTRAINT flash_points_gap_ms_check
    CHECK (gap_ms BETWEEN 1 AND 100000);
