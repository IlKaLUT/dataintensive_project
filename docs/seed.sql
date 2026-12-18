-- =============================================================================
-- docs/seed.sql — demo data for showing usage
--
-- Run with: just db-seed   (no-op if the demo users already exist)
-- All demo accounts share one password; see the $argon2id$v=19$m=65536,t=3,p=4$u1qDvb7SNGvsWIeBCv645A$DUI9+8PTaHP1rEmWrtpI+ybVe8NF3m5jYe9xUbayLlQ placeholder.
-- Deliberately NOT part of fullinstall — demo data is opt-in.
-- =============================================================================
 
USE meddb;
 
-- -----------------------------------------------------------------------------
-- 1. Users: 1 admin, 8 doctors, 5 pharmacies, 50 patients
-- -----------------------------------------------------------------------------
INSERT INTO app.users (email, password_hash, role, name)
SELECT src.email, '$argon2id$v=19$m=65536,t=3,p=4$u1qDvb7SNGvsWIeBCv645A$DUI9+8PTaHP1rEmWrtpI+ybVe8NF3m5jYe9xUbayLlQ', src.role, src.name
FROM (
  SELECT 'admin@demo.example' AS email, 'admin' AS role, 'Demo Admin' AS name
  UNION ALL
  SELECT
    'doctor' || n::STRING || '@demo.example', 'doctor',
    (ARRAY['Sara','Milo','Ade','Yuki','Tomas','Nadia','Owen','Priti'])[1 + (n % 8)]
    || ' ' ||
    (ARRAY['Haas','Lindgren','Okafor','Tanaka','Duarte','Kaur','Weiss','Bello'])[1 + ((n * 3) % 8)]
  FROM generate_series(1, 8) AS g(n)
  UNION ALL
  SELECT
    'pharmacy' || n::STRING || '@demo.example', 'pharmacy',
    (ARRAY['City','Riverside','Central','Northgate','Sunnyvale'])[n] || ' Pharmacy'
  FROM generate_series(1, 5) AS g(n)
  UNION ALL
  SELECT
    'patient' || n::STRING || '@demo.example', 'patient',
    (ARRAY['Anna','Ben','Clara','David','Elin','Felix','Greta','Henrik','Iris','Jonas'])[1 + (n % 10)]
    || ' ' ||
    (ARRAY['Koskinen','Weber','Novak','Silva','Okafor','Marsh','Lindqvist','Aydin','Petit','Moretti'])[1 + (n % 10)]
  FROM generate_series(1, 50) AS g(n)
) AS src
WHERE NOT EXISTS (SELECT 1 FROM app.users WHERE email = src.email);
 
-- -----------------------------------------------------------------------------
-- 2. Prescriptions: 140, with deterministically varied statuses and refills
--    (some unassigned, some cancelled, some expired, some fully refilled)
-- -----------------------------------------------------------------------------
WITH
  demo_users AS (
    SELECT id, role, (row_number() OVER (PARTITION BY role ORDER BY id) - 1)::INT AS rn
    FROM app.users
    WHERE email LIKE '%@demo.example'
  ),
  doctors    AS (SELECT id, rn FROM demo_users WHERE role = 'doctor'),
  patients   AS (SELECT id, rn FROM demo_users WHERE role = 'patient'),
  pharmacies AS (SELECT id, rn FROM demo_users WHERE role = 'pharmacy'),
  base AS (
    SELECT
      n,
      (n * 5) % 540 AS age_days,              -- issued 0..535 days ago
      (n % 4)       AS refills_allowed,
      (n % 7 = 0)   AS unassigned,
      90 + (n % 180) AS validity_days,        -- valid 90..269 days after issue
      (ARRAY['Metformin','Lisinopril','Atorvastatin','Amoxicillin',
             'Levothyroxine','Amlodipine','Sertraline','Salbutamol'])[1 + (n % 8)]
        AS drug_name,
      (ARRAY['500 mg twice daily','10 mg once daily','20 mg in the evening',
             '1 inhalation as needed'])[1 + (n % 4)]
        AS dosage
    FROM generate_series(1, 140) AS g(n)
  ),
  joined AS (
    SELECT
      b.*,
      d.id  AS doctor_id,
      p.id  AS patient_id,
      ph.id AS pharmacy_id,
      b.age_days > b.validity_days AS past_expiry
    FROM base b
    JOIN doctors    d  ON d.rn  = b.n % 8
    JOIN patients   p  ON p.rn  = b.n % 50
    LEFT JOIN pharmacies ph ON ph.rn = b.n % 5
  ),
  final AS (
    SELECT
      j.*,
      CASE
        WHEN j.unassigned OR j.n % 13 = 0 THEN 0   -- cancelled/unassigned: no refills
        WHEN j.age_days < 40                THEN 0 -- too new to have history
        ELSE LEAST(j.refills_allowed, j.n % 5)
      END AS refills_used
    FROM joined j
  )
INSERT INTO app.prescriptions (
  doctor_id, patient_id, pharmacy_id,
  drug_name, dosage, quantity,
  refills_allowed, refills_used, status,
  issued_at, expires_at
)
SELECT
  f.doctor_id,
  f.patient_id,
  CASE WHEN f.unassigned THEN NULL ELSE f.pharmacy_id END,
  f.drug_name,
  f.dosage,
  20 + (f.n % 3) * 10,
  f.refills_allowed,
  f.refills_used,
  CASE
    WHEN f.n % 13 = 0       THEN 'cancelled'
    WHEN f.past_expiry      THEN 'expired'
    WHEN f.refills_allowed > 0
         AND f.refills_used = f.refills_allowed
         AND f.n % 2 = 0    THEN 'completed'
    ELSE 'active'
  END,
  now() - f.age_days * INTERVAL '1 day',
  now() - f.age_days * INTERVAL '1 day' + f.validity_days * INTERVAL '1 day'
FROM final f
WHERE NOT EXISTS (
  SELECT 1
  FROM app.prescriptions p
  JOIN app.users u ON u.id = p.doctor_id
  WHERE u.email LIKE 'doctor%@demo.example'
);
 
-- -----------------------------------------------------------------------------
-- 3. Refills: one row per used refill, dispensed by the assigned pharmacy
-- -----------------------------------------------------------------------------
INSERT INTO app.refills (prescription_id, refill_number, dispensed_by, dispensed_at)
SELECT
  p.id,
  k.n,
  p.pharmacy_id,
  p.issued_at + k.n * INTERVAL '12 days'
FROM app.prescriptions p
JOIN generate_series(1, 3) AS k(n) ON k.n <= p.refills_used
JOIN app.users d ON d.id = p.doctor_id AND d.email LIKE 'doctor%@demo.example'
WHERE p.pharmacy_id IS NOT NULL
  AND p.issued_at + k.n * INTERVAL '12 days' < now();
 
-- -----------------------------------------------------------------------------
-- Sanity checks — run manually via `just sql`:
--   SELECT role, count(*) FROM app.users GROUP BY role;
--   SELECT status, count(*) FROM app.prescriptions GROUP BY status;
--   SELECT count(*) FROM app.refills;
--   -- internal consistency (expect zero rows):
--   SELECT p.id, p.refills_used, count(r.id) AS refill_rows
--     FROM app.prescriptions p
--     LEFT JOIN app.refills r ON r.prescription_id = p.id
--    WHERE p.refills_used > 0
--    GROUP BY p.id, p.refills_used
--   HAVING count(r.id) <> p.refills_used;
--   -- a pharmacy's active queue:
--   SELECT p.drug_name, p.refills_allowed - p.refills_used AS refills_left
--     FROM app.prescriptions p
--     JOIN app.users u ON u.id = p.pharmacy_id
--    WHERE u.email = 'pharmacy1@demo.example' AND p.status = 'active';
-- -----------------------------------------------------------------------------