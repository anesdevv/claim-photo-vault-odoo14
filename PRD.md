# PRD TECHNIQUE — Module Odoo 14 `claim_photo_vault`

## 1. Vue d'ensemble & Stack Technique
- **Nom technique du module :** `claim_photo_vault`
- **Cible :** Odoo 14.0 Community Edition · Python 3.8 · PostgreSQL 12+ · `Pillow` (PIL)
- **Architecture de stockage :** **100 % Local / LAN** (aucun service cloud externe, aucune dépendance Internet). Les fichiers originaux et miniatures sont stockés sur le système de fichiers local (`ir.config_parameter` : `claim_vault.storage_root`), tandis que PostgreSQL stocke uniquement les métadonnées relationnelles normalisées en **3NF**, les empreintes **SHA-256** et les règles métier.
- **Objectif académique :** Projet de fin d'études (Spécialité Bases de données) démontrant la normalisation 3NF, les contraintes `CHECK` et `UNIQUE` partielles, les index `GIN` trigrammes (`pg_trgm`), les vues SQL et les déclencheurs (`PL/pgSQL triggers`).

---

## 2. Règles Strictes Odoo 14 (Garde-fous pour l'Agent IA)
1. **Syntaxe XML Odoo 14 uniquement :** Utiliser obligatoirement `attrs="{'invisible': [...]}"`, `attrs="{'readonly': [...]}"` et `states="..."`. **Ne jamais** utiliser la syntaxe Odoo 16/17+ (`invisible="..."` en expression Python directe).
2. **Séparation ORM / SQL (`post_init_hook`) :**
   - Laisser l'ORM d'Odoo créer les 7 tables métier à partir des modèles Python (`models/*.py`). **Ne jamais** exécuter `CREATE TABLE` manuellement pour ces modèles.
   - Exécuter `sql/init_db.sql` via `post_init_hook(cr, registry)` à l'installation du module pour ajouter ce que l'ORM ne crée pas nativement : `CREATE EXTENSION pg_trgm`, contraintes `CHECK`, index `UNIQUE` partiel, index `GIN`, vue SQL `v_claim_photo_summary` et triggers `PL/pgSQL`.
   - Dans `sql/init_db.sql`, éviter tout caractère `%` (utiliser `POSITION('..' IN relative_path) = 0` au lieu de `NOT LIKE '%..%'`) afin de prévenir toute collision avec `psycopg2`.
3. **Upload multi-fichiers natif Odoo 14 :** Dans l'assistant d'import (`TransientModel`), utiliser `attachment_ids = fields.Many2many('ir.attachment', string='Photos')` avec `widget="many2many_binary"` dans la vue XML. Après copie sur disque local et insertion dans `claim.photo`, supprimer les enregistrements temporaires `ir.attachment` pour ne pas alourdir le filestore Odoo.
4. **Gestion propre des exceptions Triggers :** Surcharger `write()` sur `insurance.claim` pour intercepter `psycopg2.Error` lorsqu'un trigger lève `VALIDATION_COMPLETUDE`, et relancer `odoo.exceptions.ValidationError` afin d'afficher une alerte utilisateur propre dans l'interface Odoo.

---

## 3. Arborescence Exacte du Module

```text
claim_photo_vault/
├── __init__.py
├── __manifest__.py
├── hooks.py
├── controllers/
│   ├── __init__.py
│   └── main.py
├── models/
│   ├── __init__.py
│   ├── insurance_vehicle.py
│   ├── insurance_claim.py
│   ├── claim_photo_category.py
│   ├── claim_photo.py
│   ├── claim_photo_tag.py
│   ├── claim_photo_audit.py
│   └── claim_photo_summary.py
├── wizards/
│   ├── __init__.py
│   ├── photo_import_wizard.py
│   └── integrity_check_wizard.py
├── security/
│   ├── security_groups.xml
│   └── ir.model.access.csv
├── data/
│   └── default_data.xml
├── views/
│   ├── vehicle_views.xml
│   ├── claim_views.xml
│   ├── photo_views.xml
│   ├── category_tag_audit_views.xml
│   ├── wizard_views.xml
│   └── menus.xml
├── sql/
│   └── init_db.sql
└── scripts/
    └── benchmark_100k.sql
```

---

## 4. Spécification des Modèles de Données (3NF)

### A. `insurance.vehicle` (Table : `insurance_vehicle`)
- `matricule` : `Char(required=True, index=True)` — Unicité SQL (`_sql_constraints`), format algérien validé par contrainte `CHECK` (`^[0-9]{5,6}-[0-9]{3}-[0-9]{2}$`).
- `chassis_no` : `Char(required=True)` — Unicité SQL (`_sql_constraints`).
- `brand` : `Char(required=True)`
- `model` : `Char(required=True)`
- `year` : `Integer()`
- `partner_id` : `Many2one('res.partner', string='Propriétaire', required=True, ondelete='restrict')`
- `claim_ids` : `One2many('insurance.claim', 'vehicle_id', string='Sinistres')`
- `_rec_name = 'matricule'`

### B. `insurance.claim` (Table : `insurance_claim`)
- `name` : `Char(string='N° Sinistre', required=True, copy=False, readonly=True, default='Nouveau')` — Séquence `ir.sequence` (`CLM/%(year)s/%(range_y)s` -> `CLM/2026/0001`).
- `accident_date` : `Date(string="Date de l'accident", required=True, default=fields.Date.context_today)`
- `state` : `Selection([('draft', 'Brouillon'), ('in_progress', 'En cours'), ('expert_report_received', "Rapport d'expertise reçu"), ('closed', 'Clôturé')], default='draft', required=True, tracking=True)`
- `vehicle_id` : `Many2one('insurance.vehicle', string='Véhicule', required=True, ondelete='restrict')`
- `partner_id` : `Many2one('res.partner', string='Assuré', related='vehicle_id.partner_id', store=False, readonly=True)` *(Garantit la 3FN sans dépendance transitive en base)*.
- `driver_name` : `Char(string='Conducteur déclaré')`
- `notes` : `Text(string='Circonstances / Observations')`
- `photo_ids` : `One2many('claim.photo', 'claim_id', string='Photos')`
- `photo_count` : `Integer(compute='_compute_photo_stats')`
- `missing_mandatory_info` : `Char(compute='_compute_photo_stats')` — Liste les catégories obligatoires encore vides pour affichage préventif dans le formulaire.
- **Actions boutons :** `action_set_in_progress`, `action_set_expert_received` (déclenche la vérification par le trigger PostgreSQL), `action_close`, `action_open_import_wizard`, `action_export_zip`.

### C. `claim.photo.category` (Table : `claim_photo_category`)
- `name` : `Char(required=True)` — Unique.
- `code` : `Char(required=True)` — Unique (ex. `AVANT`, `ARRIERE`, `GAUCHE`, `DROITE`, `INTERIEUR`, `CHASSIS`, `DOCS`, `DEVIS`).
- `is_mandatory` : `Boolean(default=False)`
- `sequence` : `Integer(default=10)`

### D. `claim.photo` (Table : `claim_photo`)
- `name` : `Char(string='Nom du fichier', required=True)`
- `claim_id` : `Many2one('insurance.claim', string='Sinistre', required=True, ondelete='cascade', index=True)`
- `category_id` : `Many2one('claim.photo.category', string='Catégorie', required=True, ondelete='restrict', index=True)`
- `relative_path` : `Char(required=True)` — Unique (ex. `2026/CLM-2026-0001/AVANT_a1b2c3d4.jpg`).
- `thumbnail_path` : `Char(required=True)` — (ex. `2026/CLM-2026-0001/thumbs/AVANT_a1b2c3d4_thumb.jpg`).
- `file_size_bytes` : `Integer(required=True)`
- `mime_type` : `Char(required=True, default='image/jpeg')`
- `checksum` : `Char(string='Empreinte SHA-256', size=64, required=True, index=True)`
- `active` : `Boolean(default=True, index=True)` — Archivage logique.
- `tag_ids` : `Many2many('claim.photo.tag', 'claim_photo_tag_rel', 'photo_id', 'tag_id', string='Tags')`
- `thumbnail_url` : `Char(compute='_compute_urls')` -> `/claim_vault/image/<id>/thumb`
- `image_url` : `Char(compute='_compute_urls')` -> `/claim_vault/image/<id>/full`
- `vehicle_matricule` : `Char(related='claim_id.vehicle_id.matricule', readonly=True)`
- `partner_name` : `Char(related='claim_id.vehicle_id.partner_id.name', readonly=True)`
- **Recherche floue (`pg_trgm`) :** Surcharger `_search` ou ajouter des méthodes de recherche utilisant l'opérateur trigramme PostgreSQL (`%` / `similarity()`) sur `matricule` et `partner_id.name`.

### E. `claim.photo.tag` (Table : `claim_photo_tag`)
- `name` : `Char(required=True)` — Unique.

### F. `claim.photo.audit` (Table : `claim_photo_audit`)
- `photo_id` : `Many2one('claim.photo', string='Photo', ondelete='set null')`
- `claim_number` : `Char(string='N° Sinistre', required=True)`
- `photo_filename` : `Char(string='Fichier', required=True)`
- `action` : `Selection([('ARCHIVE', 'Archivage'), ('RESTORE', 'Restauration'), ('RECATEGORIZE', 'Recatégorisation')], required=True)`
- `old_value` : `Text(string='Ancienne valeur')`
- `new_value` : `Text(string='Nouvelle valeur')`
- `user_id` : `Many2one('res.users', string='Utilisateur', ondelete='set null')`
- `created_at` : `Datetime(string='Date', default=fields.Datetime.now)`

### G. `claim.photo.summary` (Vue SQL : `v_claim_photo_summary`, `_auto = False`)
- `claim_id` (`Many2one('insurance.claim')`), `claim_number` (`Char`), `category_id` (`Many2one('claim.photo.category')`), `category_name` (`Char`), `is_mandatory` (`Boolean`), `photo_count` (`Integer`).

---

## 5. Logique Métier Locale, Miniatures & Contrôleur HTTP

1. **Assistant d'import (`wizards/photo_import_wizard.py`) :**
   - Récupère `claim_vault.storage_root` depuis `ir.config_parameter`.
   - Pour chaque pièce jointe (`attachment_ids`) :
     - Décode les octets, vérifie `0 < taille <= 15 Mo`, valide l'image via `PIL.Image.open()`, calcule le hash `SHA-256`.
     - Vérifie si une photo active (`active=True`) possède déjà ce `checksum` pour ce `claim_id` -> si oui, incrémente un compteur de doublons ignorés.
     - Écrit l'original dans `<storage_root>/<ANNÉE>/<SINISTRE_SAFE>/<CODE_CAT>_<UUID8>.jpg` et génère une miniature `256x256` (qualité JPEG 80) dans `<storage_root>/<ANNÉE>/<SINISTRE_SAFE>/thumbs/<CODE_CAT>_<UUID8>_thumb.jpg`.
     - Crée l'enregistrement `claim.photo` dans un bloc `try...except` : en cas d'échec SQL, supprime immédiatement les deux fichiers écrits sur le disque.
   - Supprime les `ir.attachment` temporaires de l'assistant et affiche une notification récapitulative (`X photos importées, Y doublons ignorés`).
2. **Contrôleur HTTP (`controllers/main.py`) :**
   - Route `@http.route('/claim_vault/image/<int:photo_id>/<string:variant>', type='http', auth='user')`.
   - Vérifie `photo.exists()`, `photo.check_access_rights('read')` et `photo.check_access_rule('read')`.
   - Résout le chemin absolu (`os.path.abspath`), vérifie que `abs_path.startswith(abs_root)` (anti Path Traversal) et renvoie l'image avec `Content-Type: image/jpeg` et `Cache-Control: private, max-age=3600`.
3. **Export ZIP & Contrôle d'intégrité (`wizards/integrity_check_wizard.py`) :**
   - Vérifie l'existence physique de tous les fichiers référencés dans `claim.photo` (`active=True`) et liste les anomalies éventuelles.
   - Permet de télécharger une archive `.zip` contenant toutes les photos actives d'un sinistre, classées par sous-dossier de catégorie.

---

## 6. Script SQL `sql/init_db.sql` (exécuté par `post_init_hook`)

```sql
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
```

---

## 7. Sécurité, Données Initiales & Benchmark SQL
- **Groupes (`security/security_groups.xml`) :**
  1. `group_claim_vault_expert` : Consultation uniquement (`perm_read=1`, `0` sur écriture/création/suppression).
  2. `group_claim_vault_employee` (hérite d'Expert) : Création et import de photos (`perm_create=1`, `perm_write=1`, `perm_unlink=0`).
  3. `group_claim_vault_manager` (hérite d'Employé) : Archivage logique, gestion des catégories, lecture du journal d'audit `claim.photo.audit`.
- **Données initiales (`data/default_data.xml`) :**
  - Séquence `insurance.claim` (`CLM/%(year)s/`).
  - Paramètre système `claim_vault.storage_root` (valeur par défaut : `/tmp/claim_vault_storage`, modifiable en un clic dans Odoo).
  - Catégories par défaut : *Avant* (`mandatory=True`), *Arrière* (`mandatory=True`), *Châssis* (`mandatory=True`), *Côté gauche*, *Côté droit*, *Intérieur*, *Documents*, *Devis de réparation*.
- **Script Benchmark (`scripts/benchmark_100k.sql`) :**
  - Script SQL autonome utilisant `generate_series(1, 100000)` pour injecter 100 000 lignes de test pointant vers un même chemin d'image factice, suivi de deux requêtes `EXPLAIN ANALYZE` (recherche floue sur matricule et nom client) pour la soutenance.