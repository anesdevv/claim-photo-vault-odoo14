-- Benchmark PostgreSQL pg_trgm (GIN) sur 100 000 photos et 50 000 véhicules/clients synthétiques
\timing on

-- 1. Injection de 50 000 clients synthétiques
INSERT INTO res_partner (name, display_name, active, is_company, type, create_date, write_date)
SELECT
    'BENCH-Client ' || LPAD(g::text, 6, '0') || CASE WHEN g = 42424 THEN ' Benali-Target' ELSE '' END,
    'BENCH-Client ' || LPAD(g::text, 6, '0'),
    TRUE,
    FALSE,
    'contact',
    now(),
    now()
FROM generate_series(1, 50000) AS g;

-- 2. Injection de 50 000 véhicules synthétiques respectant chk_matricule_dz
WITH bench_partners AS (
    SELECT id, ROW_NUMBER() OVER (ORDER BY id) AS rn
    FROM res_partner
    WHERE name LIKE 'BENCH-Client %'
)
INSERT INTO insurance_vehicle (matricule, chassis_no, brand, model, year, partner_id, create_date, write_date)
SELECT
    CASE
        WHEN bp.rn = 42424 THEN '998877-199-99'
        ELSE LPAD((100000 + bp.rn)::text, 6, '0') || '-' || LPAD((100 + (bp.rn % 800))::text, 3, '0') || '-' || LPAD((10 + (bp.rn % 48))::text, 2, '0')
    END,
    'BENCHVIN' || LPAD(bp.rn::text, 9, '0'),
    'Renault',
    'Symbol',
    2021,
    bp.id,
    now(),
    now()
FROM bench_partners bp;

-- 3. Injection de 10 000 sinistres synthétiques
WITH bench_vehicles AS (
    SELECT id, ROW_NUMBER() OVER (ORDER BY id) AS rn
    FROM insurance_vehicle
    WHERE chassis_no LIKE 'BENCHVIN%'
    LIMIT 10000
)
INSERT INTO insurance_claim (name, accident_date, state, vehicle_id, driver_name, create_date, write_date)
SELECT
    'BENCH/2026/' || LPAD(bv.rn::text, 5, '0'),
    CURRENT_DATE - ((bv.rn % 180)::int),
    'in_progress',
    bv.id,
    'Conducteur Bench',
    now(),
    now()
FROM bench_vehicles bv;

-- 4. Injection de 100 000 photos de sinistres pointant vers un chemin factice
WITH bench_claims AS (
    SELECT id, ROW_NUMBER() OVER (ORDER BY id) AS rn
    FROM insurance_claim
    WHERE name LIKE 'BENCH/2026/%'
),
cat AS (
    SELECT id FROM claim_photo_category ORDER BY sequence, id LIMIT 1
)
INSERT INTO claim_photo (
    name,
    claim_id,
    category_id,
    relative_path,
    thumbnail_path,
    file_size_bytes,
    mime_type,
    checksum,
    active,
    create_date,
    write_date
)
SELECT
    'bench_dummy_' || g || '.jpg',
    bc.id,
    cat.id,
    'benchmark/2026/dummy_' || g || '.jpg',
    'benchmark/2026/thumbs/dummy_' || g || '_thumb.jpg',
    102400,
    'image/jpeg',
    repeat('0', 32) || md5('bench-' || g::text),
    TRUE,
    now(),
    now()
FROM generate_series(1, 100000) AS g
JOIN bench_claims bc ON bc.rn = ((g - 1) % 10000) + 1
CROSS JOIN cat;

ANALYZE res_partner;
ANALYZE insurance_vehicle;
ANALYZE insurance_claim;
ANALYZE claim_photo;

-- 5. Requête EXPLAIN ANALYZE #1 : Recherche floue pg_trgm sur matricule
EXPLAIN (ANALYZE, BUFFERS)
SELECT v.id, v.matricule, p.name, count(cp.id) AS photos
FROM insurance_vehicle v
JOIN res_partner p ON p.id = v.partner_id
LEFT JOIN insurance_claim c ON c.vehicle_id = v.id
LEFT JOIN claim_photo cp ON cp.claim_id = c.id AND cp.active = TRUE
WHERE v.matricule % '998877-199-98'
GROUP BY v.id, v.matricule, p.name
ORDER BY similarity(v.matricule, '998877-199-98') DESC
LIMIT 20;

-- 6. Requête EXPLAIN ANALYZE #2 : Recherche floue pg_trgm sur nom client
EXPLAIN (ANALYZE, BUFFERS)
SELECT p.id, p.name, v.matricule, count(cp.id) AS photos
FROM res_partner p
JOIN insurance_vehicle v ON v.partner_id = p.id
LEFT JOIN insurance_claim c ON c.vehicle_id = v.id
LEFT JOIN claim_photo cp ON cp.claim_id = c.id AND cp.active = TRUE
WHERE p.name % 'Benali-Target'
GROUP BY p.id, p.name, v.matricule
ORDER BY similarity(p.name, 'Benali-Target') DESC
LIMIT 20;

-- 7. Nettoyage complet des données synthétiques de benchmark
DELETE FROM claim_photo WHERE relative_path LIKE 'benchmark/%';
DELETE FROM insurance_claim WHERE name LIKE 'BENCH/2026/%';
DELETE FROM insurance_vehicle WHERE chassis_no LIKE 'BENCHVIN%';
DELETE FROM res_partner WHERE name LIKE 'BENCH-Client %';

ANALYZE res_partner;
ANALYZE insurance_vehicle;
ANALYZE insurance_claim;
ANALYZE claim_photo;
