CREATE EXTENSION IF NOT EXISTS pg_trgm;

ALTER TABLE insurance_vehicle
    DROP CONSTRAINT IF EXISTS chk_matricule_dz,
    ADD CONSTRAINT chk_matricule_dz
    CHECK (matricule ~ '^[0-9]{5,6}-[0-9]{3}-[0-9]{2}$');

ALTER TABLE insurance_claim
    DROP CONSTRAINT IF EXISTS chk_accident_date_valid,
    ADD CONSTRAINT chk_accident_date_valid
    CHECK (accident_date <= CURRENT_DATE),
    DROP CONSTRAINT IF EXISTS chk_claim_state_valid,
    ADD CONSTRAINT chk_claim_state_valid
    CHECK (state IN ('draft', 'in_progress', 'expert_report_received', 'closed'));

ALTER TABLE claim_photo
    DROP CONSTRAINT IF EXISTS chk_file_size_positive,
    ADD CONSTRAINT chk_file_size_positive
    CHECK (file_size_bytes > 0),
    DROP CONSTRAINT IF EXISTS chk_relative_path_safe,
    ADD CONSTRAINT chk_relative_path_safe
    CHECK (POSITION('..' IN relative_path) = 0);

CREATE UNIQUE INDEX IF NOT EXISTS uq_active_claim_photo_checksum
    ON claim_photo (claim_id, checksum)
    WHERE active = TRUE;

CREATE INDEX IF NOT EXISTS idx_vehicle_matricule_trgm
    ON insurance_vehicle USING gin (matricule gin_trgm_ops);

CREATE INDEX IF NOT EXISTS idx_partner_name_trgm
    ON res_partner USING gin (name gin_trgm_ops);

CREATE OR REPLACE VIEW v_claim_photo_summary AS
SELECT
    ROW_NUMBER() OVER (ORDER BY c.id, cat.sequence, cat.id) AS id,
    c.id AS claim_id,
    c.name AS claim_number,
    cat.id AS category_id,
    cat.name AS category_name,
    cat.is_mandatory,
    COUNT(p.id)::INT AS photo_count
FROM insurance_claim c
CROSS JOIN claim_photo_category cat
LEFT JOIN claim_photo p
    ON p.claim_id = c.id
    AND p.category_id = cat.id
    AND p.active = TRUE
GROUP BY c.id, c.name, cat.id, cat.name, cat.is_mandatory, cat.sequence;

CREATE OR REPLACE FUNCTION trg_check_claim_complete() RETURNS trigger AS $$
DECLARE
    v_missing TEXT;
BEGIN
    IF NEW.state = 'expert_report_received' AND OLD.state IS DISTINCT FROM NEW.state THEN
        SELECT STRING_AGG(cat.name, ', ' ORDER BY cat.sequence)
        INTO v_missing
        FROM claim_photo_category cat
        WHERE cat.is_mandatory = TRUE
          AND NOT EXISTS (
              SELECT 1
              FROM claim_photo p
              WHERE p.claim_id = NEW.id
                AND p.category_id = cat.id
                AND p.active = TRUE
          );

        IF v_missing IS NOT NULL THEN
            RAISE EXCEPTION 'VALIDATION_COMPLETUDE: Catégories obligatoires manquantes (%) pour le sinistre %', v_missing, NEW.name;
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS claim_complete_check ON insurance_claim;
CREATE TRIGGER claim_complete_check
    BEFORE UPDATE OF state ON insurance_claim
    FOR EACH ROW EXECUTE FUNCTION trg_check_claim_complete();

CREATE OR REPLACE FUNCTION trg_audit_claim_photo() RETURNS trigger AS $$
DECLARE
    v_claim_num VARCHAR;
BEGIN
    SELECT name INTO v_claim_num FROM insurance_claim WHERE id = NEW.claim_id;

    IF OLD.active IS DISTINCT FROM NEW.active THEN
        INSERT INTO claim_photo_audit (photo_id, claim_number, photo_filename, action, old_value, new_value, user_id, created_at)
        VALUES (
            NEW.id,
            COALESCE(v_claim_num, 'INCONNU'),
            NEW.name,
            CASE WHEN NEW.active THEN 'RESTORE' ELSE 'ARCHIVE' END,
            OLD.active::TEXT,
            NEW.active::TEXT,
            NEW.write_uid,
            now()
        );
    END IF;

    IF OLD.category_id IS DISTINCT FROM NEW.category_id THEN
        INSERT INTO claim_photo_audit (photo_id, claim_number, photo_filename, action, old_value, new_value, user_id, created_at)
        VALUES (
            NEW.id,
            COALESCE(v_claim_num, 'INCONNU'),
            NEW.name,
            'RECATEGORIZE',
            OLD.category_id::TEXT,
            NEW.category_id::TEXT,
            NEW.write_uid,
            now()
        );
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS claim_photo_audit_trg ON claim_photo;
CREATE TRIGGER claim_photo_audit_trg
    AFTER UPDATE OF active, category_id ON claim_photo
    FOR EACH ROW EXECUTE FUNCTION trg_audit_claim_photo();
