<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme-hero-dark.svg">
  <img src="assets/readme-hero-light.svg" width="100%" alt="Claim Photo Vault PostgreSQL 3NF schema, GIN benchmark, and triggers">
</picture>

# Claim Photo Vault (`claim_photo_vault`)

Local-first **Odoo 14 Community** module for motor insurance claim photo management, backed by a 3NF PostgreSQL schema, SHA-256 deduplication, `pg_trgm` GIN search, and PL/pgSQL audit triggers.

## Quick start (Windows / Odoo 14 + PostgreSQL 14)

> Commands below are taken from [`odoo.conf.example`](odoo.conf.example) and [`custom_addons/claim_photo_vault/scripts/`](custom_addons/claim_photo_vault/scripts/). They require Odoo 14 Community, PostgreSQL 12+ (`pg_trgm`), and `Pillow` installed in Odoo's Python environment, and were not executed during this README pass.

```powershell
git clone https://github.com/anesdevv/claim-photo-vault-odoo14.git
cd claim-photo-vault-odoo14
$REPO_ROOT = (Get-Location).Path
New-Item -ItemType Directory -Force -Path "$REPO_ROOT\storage", "$REPO_ROOT\sessions"
```

1. Create a PostgreSQL superuser role (`odoo`) so `post_init_hook` can run `CREATE EXTENSION IF NOT EXISTS pg_trgm`.
2. Copy [`odoo.conf.example`](odoo.conf.example) to `odoo.conf` and set `addons_path` to Odoo core `addons` plus `<REPO_ROOT>\custom_addons`.
3. Initialize database `claim_dev` and install the module:

```powershell
$py = "C:\Program Files\Odoo 14.0.20231205\python\python.exe"
$odooBin = "C:\Program Files\Odoo 14.0.20231205\server\odoo-bin"
& $py $odooBin -c "$REPO_ROOT\odoo.conf" -d claim_dev -i claim_photo_vault --without-demo=all --stop-after-init
& $py $odooBin -c "$REPO_ROOT\odoo.conf"
```

Open `http://localhost:8069`, select `claim_dev` (`admin` / `admin`), and open **Coffre Photos Sinistres**.

## What it enforces in PostgreSQL (`sql/init_db.sql`)

- **3NF Schema & Validation:** Algerian vehicle plate format (`chk_matricule_dz`), claim state checks, path-traversal guard (`chk_relative_path_safe`), and 3 RBAC groups (*Expert*, *Employé*, *Responsable*).
- **SHA-256 Deduplication & Disk Storage:** Partial unique index `uq_active_claim_photo_checksum` (`WHERE active = TRUE`) prevents duplicate active uploads while generating `256x256` Pillow thumbnails served through an authenticated ACL controller.
- **PL/pgSQL Triggers & SQL View:** `trg_check_claim_complete()` blocks moving a claim to `expert_report_received` unless all mandatory categories (*Avant*, *Arrière*, *Châssis*) have active photos; `trg_audit_claim_photo()` logs `ARCHIVE`, `RESTORE`, and `RECATEGORIZE` events; `v_claim_photo_summary` aggregates counts per category.
- **Verified 100k `pg_trgm` Benchmark ([`BENCHMARK_RESULTS.txt`](BENCHMARK_RESULTS.txt)):** Measured on PostgreSQL 14.25 across 50,000 vehicles, 50,000 partners, 10,000 claims, and 100,000 photos — `20.723 ms` execution time for fuzzy matricule lookup (`idx_vehicle_matricule_trgm`) and `95.723 ms` for partner lookup (`idx_partner_name_trgm`).

## Current scope & limits

- Built specifically for **Odoo 14.0** (Python 3.7/3.8) and PostgreSQL with `pg_trgm`; not tested against newer Odoo versions.
- No `LICENSE` file is currently present in this repository.

<details>
<summary>Demo seeding, 100k benchmark command, and repository layout</summary>

- **Seed 4 demo claims and 13 inspection photos:**
  ```powershell
  $env:ODOO_RC = "$REPO_ROOT\odoo.conf"
  Get-Content "$REPO_ROOT\custom_addons\claim_photo_vault\scripts\seed_demo.py" -Raw | & $py $odooBin shell -c "$REPO_ROOT\odoo.conf" -d claim_dev --no-http
  ```
- **Run 100k `pg_trgm` benchmark:**
  ```powershell
  $env:PGPASSWORD = "odoo"
  & "C:\Program Files\PostgreSQL\14\bin\psql.exe" -U odoo -h localhost -p 5432 -d claim_dev -v ON_ERROR_STOP=1 -f ".\custom_addons\claim_photo_vault\scripts\benchmark_100k.sql"
  ```
- **Layout:** `custom_addons/claim_photo_vault/` (`models/`, `controllers/`, `wizards/`, `security/`, `views/`, `sql/init_db.sql`, `scripts/`), [`PRD.md`](PRD.md), [`BENCHMARK_RESULTS.txt`](BENCHMARK_RESULTS.txt), [`INSTALL_WITH_AI.md`](INSTALL_WITH_AI.md).

</details>

Built by [Sebai Anes](https://github.com/anesdevv).
