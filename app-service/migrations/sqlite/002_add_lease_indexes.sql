-- 002: indexes for lease recovery and reservation expiry.

CREATE INDEX IF NOT EXISTS idx_jobs_lease ON jobs(status, lease_expires_at);
CREATE INDEX IF NOT EXISTS idx_reservations_expiry ON credit_reservations(status, expires_at);
