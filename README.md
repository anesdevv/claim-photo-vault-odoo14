# Claim Photo Vault (`claim_photo_vault`) — Odoo 14

A **100% local-first** Odoo 14 Community module for managing motor insurance claim photos with a **3NF PostgreSQL relational model**, **SHA-256 deduplication**, **local disk storage + Pillow `256x256` thumbnails**, **PL/pgSQL triggers**, **SQL views**, and **fuzzy trigram search (`pg_trgm` + `GIN` indexes)**.

---

## Quick Install with an AI Coding Assistant

Clone this repository into **any folder on any drive** (`C:\`, `D:\`, `E:\`, Linux, macOS) and let an AI coding agent (**Antigravity, Claude Code, Cursor, Codex, Gemini CLI, etc.**) install, seed, verify, and start everything automatically:

1. Clone the repository:
   ```bash
   git clone https://github.com/anesdevv/claim-photo-vault-odoo14.git
   cd claim-photo-vault-odoo14
   ```
2. Open the cloned folder in your AI coding tool *(on Windows, open it **as Administrator** if PostgreSQL 14 or Odoo 14 is not installed yet)*.
3. Type:
   > **Install this project**

[`AGENTS.md`](AGENTS.md), [`CLAUDE.md`](CLAUDE.md), and [`INSTALL_WITH_AI.md`](INSTALL_WITH_AI.md) are automatically picked up by AI agents to detect your OS/drive, set up PostgreSQL 14 + Odoo 14 + Pillow, create local storage inside `<REPO_ROOT>/storage`, initialize `claim_dev`, seed the demo data, verify all checks, and launch the server.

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
├── CLAUDE.md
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

## Manual Installation & Setup Guide

### 1. Clone the Repository & Create Local Folders (Any Drive / Any OS)

```powershell
git clone https://github.com/anesdevv/claim-photo-vault-odoo14.git
cd claim-photo-vault-odoo14
$REPO_ROOT = (Get-Location).Path
New-Item -ItemType Directory -Force -Path "$REPO_ROOT\storage", "$REPO_ROOT\sessions"
```

> By default, `post_init_hook` automatically creates `<REPO_ROOT>/storage` and configures `claim_vault.storage_root` to it (unless `D:\ClaimVault_Storage` already exists). You can change it anytime under *Settings → Technical → Parameters → System Parameters*.

### 2. Install PostgreSQL & Create the `odoo` Role

If PostgreSQL 14 is not installed yet (Windows PowerShell as Administrator):
```powershell
winget install --id PostgreSQL.PostgreSQL.14 -e --accept-package-agreements --accept-source-agreements
```

Connect as `postgres` and create the `odoo` role (`SUPERUSER` is required so `post_init_hook` can run `CREATE EXTENSION IF NOT EXISTS pg_trgm`):

```sql
CREATE USER odoo WITH SUPERUSER CREATEDB PASSWORD 'odoo';
```

### 3. Install Odoo 14 & Verify Pillow

Download and install Odoo 14 (`https://nightly.odoo.com/14.0/nightly/exe/` on Windows) if not already installed, then verify `PIL` imports cleanly in Odoo's bundled Python:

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

Copy `odoo.conf.example` to `odoo.conf` and replace `<ODOO_CORE_ADDONS>` and `<REPO_ROOT>` with your actual paths (`addons_path` must include **both** Odoo's core `addons` directory and `<REPO_ROOT>/custom_addons`).

### 5. Initialize Database `claim_dev` & Install `claim_photo_vault`

```powershell
$py = "C:\Program Files\Odoo 14.0.20231205\python\python.exe"
$odooBin = "C:\Program Files\Odoo 14.0.20231205\server\odoo-bin"

& $py $odooBin -c "$REPO_ROOT\odoo.conf" -d claim_dev -i claim_photo_vault --without-demo=all --stop-after-init
```

This creates `claim_dev`, builds the ORM tables, loads security groups/categories/sequences, and runs `sql/init_db.sql` via `post_init_hook`.

### 6. (Optional) Seed Demo Data & Realistic Inspection Photos

Populate 5 Algerian clients (`+213`), 6 vehicles, and 4 claims with 13 realistic JPEG inspection photos and `256x256` thumbnails in your storage folder:

```powershell
$env:ODOO_RC = "$REPO_ROOT\odoo.conf"
Get-Content "$REPO_ROOT\custom_addons\claim_photo_vault\scripts\seed_demo.py" -Raw | `
  & $py $odooBin shell -c "$REPO_ROOT\odoo.conf" -d claim_dev --no-http
```

### 7. Start the Odoo 14 Server

```powershell
& $py $odooBin -c "$REPO_ROOT\odoo.conf"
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
  -f ".\custom_addons\claim_photo_vault\scripts\benchmark_100k.sql"
```

Reference output on PostgreSQL 14.25 (saved in [`BENCHMARK_RESULTS.txt`](BENCHMARK_RESULTS.txt)):
- **Fuzzy matricule query (`idx_vehicle_matricule_trgm` Bitmap Index Scan):** `20.723 ms`
- **Fuzzy partner name query (`idx_partner_name_trgm` Bitmap Index Scan):** `95.723 ms` (`0.306 ms` index scan)
