# Claim Photo Vault (`claim_photo_vault`) — Odoo 14

A **100% local-first** Odoo 14 Community module for managing motor insurance claim photos with a **3NF PostgreSQL relational model**, **SHA-256 deduplication**, **local disk storage + Pillow `256x256` thumbnails**, **PL/pgSQL triggers**, **SQL views**, and **fuzzy trigram search (`pg_trgm` + `GIN` indexes)**.

---

## Quick Install with an AI Coding Assistant

Anyone who clones this repository can have an AI coding agent (**Antigravity, Claude Code, Cursor, Codex, Gemini CLI, etc.**) install, seed, verify, and start the entire stack automatically:

1. Clone the repository:
   ```bash
   git clone https://github.com/anesdevv/claim-photo-vault-odoo14.git
   ```
2. Open the cloned folder in your AI coding tool (on Windows, open **as Administrator** if PostgreSQL 14 or Odoo 14 is not installed yet).
3. Send this prompt:
   > **Read `AGENTS.md` and `INSTALL_WITH_AI.md`, then install, seed, verify, and start this project on my machine.**

Both [`AGENTS.md`](AGENTS.md) and [`INSTALL_WITH_AI.md`](INSTALL_WITH_AI.md) contain the complete step-by-step automation playbook and cross-platform/Windows safeguards.

---

## Key Features

- **3NF Relational Schema (`models/`):**
  - `insurance.vehicle` — Algerian matricule uniqueness & regex constraint (`^[0-9]{5,6}-[0-9]{3}-[0-9]{2}$`)
  - `insurance.claim` — Sequenced claim numbers (`CLM/YYYY/0001`), 3NF `partner_id` relation (non-stored), missing mandatory categories alert banner
  - `claim.photo.category` — 8 default categories (*Avant*, *Arrière*, *Châssis* marked `is_mandatory=True`)
  - `claim.photo` — SHA-256 duplicate prevention per active claim, logical archiving (`active`), local paths & thumbnails
  - `claim.photo.tag` — Color-coded damage tags
  - `claim.photo.audit` — Immutable audit trail populated by PostgreSQL trigger (`ARCHIVE`, `RESTORE`, `RECATEGORIZE`)
  - `claim.photo.summary` — Read-only model (`_auto = False`) backed by SQL view `v_claim_photo_summary`
- **Database Integrity & Performance (`sql/init_db.sql` via `post_init_hook`):**
  - `pg_trgm` extension + `GIN` indexes (`idx_vehicle_matricule_trgm`, `idx_partner_name_trgm`)
  - `CHECK` constraints (`chk_matricule_dz`, `chk_accident_date_valid`, `chk_claim_state_valid`, `chk_file_size_positive`, `chk_relative_path_safe`)
  - Partial unique index `uq_active_claim_photo_checksum` (`WHERE active = TRUE`)
  - `trg_check_claim_complete()` — Blocks transitioning a claim to `expert_report_received` unless all mandatory categories have active photos (caught in `insurance.claim.write()` and surfaced as a clean Odoo `ValidationError`)
  - `trg_audit_claim_photo()` — Automatically logs archiving, restoring, and recategorizing actions
- **Local Storage, Security & Wizards:**
  - Multi-file upload wizard (`many2many_binary`, max 15 MB/file, Pillow validation, disk rollback on SQL failure, automatic cleanup of temporary `ir.attachment` rows)
  - Authenticated image controller (`/claim_vault/image/<photo_id>/<full|thumb>`) with ACL checks and path-traversal protection
  - Disk-vs-DB integrity scanner & 1-click ZIP export grouped by category folder
  - 3 RBAC groups under *Coffre Photos Sinistres*: **Expert** (read-only), **Employé** (create/import), **Responsable** (archive/categories/audit)

---

## Repository Layout

```text
├── custom_addons/
│   └── claim_photo_vault/
│       ├── __init__.py
│       ├── __manifest__.py
│       ├── hooks.py
│       ├── controllers/
│       ├── models/
│       ├── wizards/
│       ├── security/
│       ├── data/
│       ├── views/
│       ├── sql/init_db.sql
│       └── scripts/
│           ├── seed_demo.py
│           └── benchmark_100k.sql
├── AGENTS.md
├── INSTALL_WITH_AI.md
├── odoo.conf.example
├── PRD.md
├── BENCHMARK_RESULTS.txt
└── README.md
```

---

## Prerequisites

1. **Odoo 14.0 Community Edition** (Python 3.7 / 3.8)
2. **PostgreSQL 12+** (tested on PostgreSQL 14) with `pg_trgm` extension available
3. **Pillow (`PIL`)** installed in Odoo's Python environment

---

## Installation & Setup Guide (Windows Native)

### 1. Clone the Repository & Create Storage Folders

```powershell
git clone https://github.com/anesdevv/claim-photo-vault-odoo14.git D:\ClaimPhotoVault_PFE
New-Item -ItemType Directory -Force -Path "D:\ClaimVault_Storage", "D:\Odoo14\sessions"
```

> **Linux/macOS users:** Adjust paths in `odoo.conf` and update the system parameter `claim_vault.storage_root` (in `custom_addons/claim_photo_vault/data/default_data.xml` or via *Settings → Technical → Parameters → System Parameters* after install) to a local folder such as `/var/lib/claim_vault_storage`.

### 2. Install PostgreSQL & Create the `odoo` Role

If PostgreSQL 14 is not installed yet:
```powershell
winget install --id PostgreSQL.PostgreSQL.14 -e --accept-package-agreements --accept-source-agreements
```

Connect as `postgres` and create the `odoo` role (`SUPERUSER` is required so `post_init_hook` can run `CREATE EXTENSION IF NOT EXISTS pg_trgm`):

```sql
CREATE USER odoo WITH SUPERUSER CREATEDB PASSWORD 'odoo';
```

### 3. Install Odoo 14 & Verify Pillow

Download and install the Windows Odoo 14 nightly build (`https://nightly.odoo.com/14.0/nightly/exe/`) if not already installed, then verify `PIL` imports cleanly in Odoo's bundled Python:

```powershell
$py = "C:\Program Files\Odoo 14.0.20231205\python\python.exe"
& $py -c "import PIL; print('Pillow:', PIL.__version__)"
```

If `PIL` is missing:
```powershell
& $py -m pip install Pillow
```

### 4. Configure `odoo.conf`

Stop any default Odoo Windows service so port `8069` is free:
```powershell
Stop-Service *odoo* -ErrorAction SilentlyContinue
```

Copy the template config and verify `addons_path` points to **both** Odoo's core `addons` directory and `D:\ClaimPhotoVault_PFE\custom_addons`:
```powershell
Copy-Item D:\ClaimPhotoVault_PFE\odoo.conf.example D:\ClaimPhotoVault_PFE\odoo.conf
```

### 5. Initialize Database `claim_dev` & Install `claim_photo_vault`

```powershell
$py = "C:\Program Files\Odoo 14.0.20231205\python\python.exe"
$odooBin = "C:\Program Files\Odoo 14.0.20231205\server\odoo-bin"

& $py $odooBin -c "D:\ClaimPhotoVault_PFE\odoo.conf" -d claim_dev -i claim_photo_vault --without-demo=all --stop-after-init
```

This creates the `claim_dev` database, builds the ORM tables, loads security groups/categories/sequences, and runs `sql/init_db.sql` via `post_init_hook`.

### 6. (Optional) Seed Demo Data & Sample Inspection Images

Populate 5 Algerian clients (`+213`), 6 vehicles, and 4 claims with real Pillow-generated JPEG inspection photos and thumbnails in `D:\ClaimVault_Storage`:

```powershell
Get-Content "D:\ClaimPhotoVault_PFE\custom_addons\claim_photo_vault\scripts\seed_demo.py" -Raw | `
  & $py $odooBin shell -c "D:\ClaimPhotoVault_PFE\odoo.conf" -d claim_dev --no-http
```

### 7. Start the Odoo 14 Server

```powershell
& $py $odooBin -c "D:\ClaimPhotoVault_PFE\odoo.conf"
```

Open **http://localhost:8069** in your browser:
- **Database:** `claim_dev`
- **Login:** `admin`
- **Password:** `admin`
- Open the app switcher and select **Coffre Photos Sinistres**.

---

## How to Use

1. **Vehicles (`Véhicules`):** Create or search vehicles using the Algerian matricule format (`14523-116-13`). Use **Recherche floue (Matricule / Propriétaire)** in the search bar for trigram-ranked fuzzy matching.
2. **Claims (`Sinistres`):** Create a claim, link a vehicle (*Assuré* populates automatically in 3NF), click **Passer en cours**, then click **Importer des photos** to upload multiple photos per category.
3. **Completeness Enforcement:** A warning banner shows missing mandatory categories (*Avant*, *Arrière*, *Châssis*). Clicking **Rapport d'expertise reçu** before all mandatory categories have active photos raises a clean `ValidationError`.
4. **Photo Gallery & Audit (`Galerie Photos` / `Configuration → Journal d'audit`):** View thumbnails grouped by category, archive/restore photos, or change categories—PostgreSQL triggers record every change in `claim.photo.audit`.
5. **Integrity Check & ZIP Export (`Outils → Intégrité disque & Export ZIP` / `Exporter ZIP`):** Verify every active DB record exists on disk or download a claim's photos organized into category subfolders.

---

## PostgreSQL 100k `pg_trgm` Benchmark

To reproduce the 100,000-photo trigram benchmark (injects 50k partners, 50k vehicles, 10k claims, 100k photos, runs `EXPLAIN (ANALYZE, BUFFERS)`, and cleans up all synthetic rows automatically):

```powershell
$env:PGPASSWORD = "odoo"
& "C:\Program Files\PostgreSQL\14\bin\psql.exe" -U odoo -h localhost -p 5432 -d claim_dev -v ON_ERROR_STOP=1 `
  -f "D:\ClaimPhotoVault_PFE\custom_addons\claim_photo_vault\scripts\benchmark_100k.sql"
```

Reference output on PostgreSQL 14.25 (saved in [`BENCHMARK_RESULTS.txt`](BENCHMARK_RESULTS.txt)):
- **Fuzzy matricule query (`idx_vehicle_matricule_trgm` Bitmap Index Scan):** `20.723 ms`
- **Fuzzy partner name query (`idx_partner_name_trgm` Bitmap Index Scan):** `95.723 ms` (`0.306 ms` index scan)
