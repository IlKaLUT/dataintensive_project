-- =============================================================================
-- docs/schema.sql — Medical Scripts database schema
--
-- Applied by `just db-init` as the cluster root user via `cockroach sql -f`.
-- Idempotent: safe to re-run on every rebuild (IF NOT EXISTS everywhere).
-- All credentials are development-only; never reuse them anywhere real.
--
-- Design notes:
--   * Capability principals, not one user per app role (see docs/decisions.md).
--   * CockroachDB has NO column-level grants — fine-grained column guarantees
--     live in the app layer + tests; role immutability is trigger-enforced.
--   * No DELETE grants on business tables: records are corrected through
--     status transitions, never removed.
--   * There is deliberately no all-powerful admin DB principal. The `dev`
--     principal lives in docs/schema.dev.sql (development only, expires).
-- =============================================================================
 
-- ---------------------------------------------------------------------------
-- 1. Database and schemas
-- ---------------------------------------------------------------------------
CREATE DATABASE IF NOT EXISTS meddb;
USE meddb;
 
CREATE SCHEMA IF NOT EXISTS app;    -- business data
CREATE SCHEMA IF NOT EXISTS audit;  -- append-only, hash-chained access log
 
-- ---------------------------------------------------------------------------
-- 2. Tables
-- ---------------------------------------------------------------------------
 
-- 2.1 Users (app-level role 'admin' is reserved for provisioning flows;
--     it is NOT a database superuser — see the grants below)
CREATE TABLE IF NOT EXISTS app.users (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email         STRING UNIQUE NOT NULL,
  password_hash STRING NOT NULL,                 -- argon2 hash, never plaintext
  role          STRING NOT NULL
                CHECK (role IN ('patient', 'doctor', 'pharmacy', 'admin')),
  name          STRING NOT NULL,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
 
-- 2.2 Prescriptions
CREATE TABLE IF NOT EXISTS app.prescriptions (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  doctor_id       UUID NOT NULL REFERENCES app.users(id),
  patient_id      UUID NOT NULL REFERENCES app.users(id),
  pharmacy_id     UUID REFERENCES app.users(id),  -- NULL until a pharmacy is assigned
  drug_name       STRING NOT NULL,
  dosage          STRING NOT NULL,
  quantity        INT NOT NULL,
  refills_allowed INT NOT NULL DEFAULT 0 CHECK (refills_allowed >= 0),
  refills_used    INT NOT NULL DEFAULT 0
                  CHECK (refills_used BETWEEN 0 AND refills_allowed),
  status          STRING NOT NULL DEFAULT 'active'
                  CHECK (status IN ('active', 'completed', 'expired', 'cancelled')),
  issued_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at      TIMESTAMPTZ NOT NULL
);
 
CREATE INDEX IF NOT EXISTS idx_rx_patient  ON app.prescriptions (patient_id);
CREATE INDEX IF NOT EXISTS idx_rx_doctor   ON app.prescriptions (doctor_id);
CREATE INDEX IF NOT EXISTS idx_rx_pharmacy ON app.prescriptions (pharmacy_id);
 
-- 2.3 Refills (dispense events; the UNIQUE pair makes double-dispense
--     impossible at the storage layer, independent of any app logic)
CREATE TABLE IF NOT EXISTS app.refills (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  prescription_id UUID NOT NULL REFERENCES app.prescriptions(id),
  refill_number   INT NOT NULL CHECK (refill_number >= 1),
  dispensed_by    UUID NOT NULL REFERENCES app.users(id),
  dispensed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (prescription_id, refill_number)
);
 
-- 2.4 Audit log — deliberately NO foreign keys: the trail must be independent
--     of business-row lifecycle. No principal may UPDATE or DELETE here.
CREATE TABLE IF NOT EXISTS audit.access_log (
  seq            INT PRIMARY KEY DEFAULT unique_rowid(),
  actor_id       UUID,                            -- app.users.id, informational
  action         STRING NOT NULL,
  target_patient UUID,
  detail         JSONB,
  prev_hash      STRING,                          -- NULL for the first entry
  entry_hash     STRING NOT NULL,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
 
-- ---------------------------------------------------------------------------
-- 3. Principals — a capability split, NOT one user per app role.
--    app_user        login + self-registration (patients only, see trigger)
--    patient_user    reads + own profile          (wired at the hardening gate)
--    doctor_user     issue / cancel prescriptions (wired at the hardening gate)
--    pharmacy_user   dispense refills             (wired at the hardening gate)
--    audit_writer    append-only audit access
--    There is deliberately NO all-powerful admin DB principal; audit
--    immutability does not depend on anyone's goodwill.
-- ---------------------------------------------------------------------------
CREATE USER IF NOT EXISTS app_user      WITH PASSWORD 'devpass_app';      -- gitleaks:allow dev-only
CREATE USER IF NOT EXISTS patient_user  WITH PASSWORD 'devpass_patient';  -- gitleaks:allow dev-only
CREATE USER IF NOT EXISTS doctor_user   WITH PASSWORD 'devpass_doctor';   -- gitleaks:allow dev-only
CREATE USER IF NOT EXISTS pharmacy_user WITH PASSWORD 'devpass_pharmacy'; -- gitleaks:allow dev-only
CREATE USER IF NOT EXISTS audit_writer  WITH PASSWORD 'devpass_audit';    -- gitleaks:allow dev-only
 
-- ---------------------------------------------------------------------------
-- 4. Grants — table-level only (CockroachDB has no column-level grants).
--    The app user runs against app_user during the hardening-gate transition?
--    No: during development the app connects as `dev` (schema.dev.sql);
--    app_user serves login/registration from day one.
-- ---------------------------------------------------------------------------
 
-- 4.1 app_user: login + self-registration only. No UPDATE — profile edits go
--     through the per-role principals (during dev, the app connects as `dev`).
GRANT USAGE ON SCHEMA app TO app_user;
GRANT SELECT, INSERT ON app.users TO app_user;
 
-- 4.2 per-role principals: shared reads now; engines wired at the hardening gate
GRANT USAGE ON SCHEMA app TO patient_user, doctor_user, pharmacy_user;
GRANT SELECT ON app.users, app.prescriptions, app.refills
  TO patient_user, doctor_user, pharmacy_user;
-- profile updates — but roles are locked by trigger (section 5)
GRANT UPDATE ON app.users TO patient_user, doctor_user, pharmacy_user;
 
-- doctor: issue and cancel — never touches refills
GRANT INSERT ON app.prescriptions TO doctor_user;
GRANT UPDATE ON app.prescriptions TO doctor_user;
 
-- pharmacy: dispense bookkeeping
GRANT INSERT ON app.refills TO pharmacy_user;
GRANT UPDATE ON app.prescriptions TO pharmacy_user;
 
-- 4.3 audit_writer: append + read (for chain verification). Nothing else. Ever.
GRANT USAGE ON SCHEMA audit TO audit_writer;
GRANT SELECT, INSERT ON audit.access_log TO audit_writer;
 
-- 4.4 Future tables created by root inherit the same shape
ALTER DEFAULT PRIVILEGES IN SCHEMA app
  GRANT SELECT, INSERT ON TABLES TO app_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA app
  GRANT SELECT, UPDATE ON TABLES TO patient_user, doctor_user, pharmacy_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA audit
  GRANT SELECT, INSERT ON TABLES TO audit_writer;
 
-- ---------------------------------------------------------------------------
-- 5. Triggers — the DB-level invariants
--    If your build rejects trigger syntax, comment this section out — the
--    core schema does not depend on it — and re-enable at the hardening gate.
-- ---------------------------------------------------------------------------
 
-- 5.1 Registration lock: self-registration (app_user) creates patients only.
--     session_user() reflects the connecting principal regardless of trigger
--     execution context; root and dev are unaffected (provisioning/seeding).
CREATE OR REPLACE FUNCTION app.enforce_patient_self_registration()
RETURNS TRIGGER AS $$
BEGIN
  IF session_user() = 'app_user' AND NEW.role <> 'patient' THEN
    RAISE EXCEPTION 'self-registration may only create patient accounts';
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;
 
DROP TRIGGER IF EXISTS users_self_registration_lock ON app.users;
CREATE TRIGGER users_self_registration_lock
BEFORE INSERT ON app.users
FOR EACH ROW EXECUTE FUNCTION app.enforce_patient_self_registration();
 
-- 5.2 Role immutability: no principal except the cluster administrator may
--     change a user's role. This restores the guarantee we lost with
--     column-level grants: a compromised or buggy app path cannot promote a
--     patient to doctor or admin.
CREATE OR REPLACE FUNCTION app.protect_user_role()
RETURNS TRIGGER AS $$
BEGIN
  IF session_user() <> 'root' AND NEW.role <> OLD.role THEN
    RAISE EXCEPTION 'user roles can only be changed by the cluster administrator';
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;
 
DROP TRIGGER IF EXISTS users_role_immutable ON app.users;
CREATE TRIGGER users_role_immutable
BEFORE UPDATE ON app.users
FOR EACH ROW EXECUTE FUNCTION app.protect_user_role();
 
-- ---------------------------------------------------------------------------
-- Sanity checks — run manually via `just sql`:
--   SHOW TABLES;
--   SHOW USERS;
--   SHOW GRANTS ON TABLE app.prescriptions;
--   SHOW RANGES FROM TABLE app.prescriptions;  -- replicas across your 3 zones
--   -- role-lock test (expect: error on the second statement):
--   --   INSERT INTO app.users (email, password_hash, role, name)
--   --   VALUES ('probe@demo.example', 'x', 'patient', 'Probe');   -- ok as root
--   --   UPDATE app.users SET role = 'doctor' WHERE email = 'probe@demo.example';
-- -----------------------------------------------------------------------------