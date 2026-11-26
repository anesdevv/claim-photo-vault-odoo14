# AI Automated Installation & Verification Playbook

> **For Users:** Clone this repository into **any folder on any drive** (`C:\`, `D:\`, `E:\`, Linux, macOS), open it in your AI coding assistant, and simply say:
> **"Install this project"**

> **For the AI Agent:** Follow Phases 1–4 sequentially. Never move to the next phase until every command in the current phase succeeds (`exit code 0` or verified HTTP response). Use the actual current repository folder as `<REPO_ROOT>` — **never hardcode `D:\`**.

---

## Phase 1: Environment Detection & Native Setup (No Docker)

### Step 1.1 — Set `<REPO_ROOT>` & Create Working Folders
Detect the absolute path of the repository root (`$REPO_ROOT = (Get-Location).Path` on Windows PowerShell, `REPO_ROOT="$(pwd)"` on Linux/macOS) and create:
- `<REPO_ROOT>/storage` (local vault for photos & thumbnails)
- `<REPO_ROOT>/sessions` (Odoo `data_dir` for sessions/filestore)

PowerShell example:
```powershell
$REPO_ROOT = (Get-Location).Path
New-Item -ItemType Directory -Force -Path "$REPO_ROOT\storage", "$REPO_ROOT\sessions" | Out-Null
```

### Step 1.2 — Check OS Elevation (Windows Only)
```powershell
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
Write-Host "IsAdmin: $isAdmin"
```
Keep this in mind: if PostgreSQL 14 or Odoo 14 is NOT installed yet and `$isAdmin` is `$false`, you cannot run `winget` or silent `.exe` installers without UAC. Stop and give the user the exact Administrator PowerShell commands to install them, then resume once installed.

### Step 1.3 — Locate or Install PostgreSQL 12+ (14 Recommended)
- **Check existing PostgreSQL:**
  - Windows: `Get-Service *postgres*` and search `C:\Program Files\PostgreSQL`, `D:\PostgreSQL` for `psql.exe`.
  - Linux/macOS: `which psql` and `pg_isready`.
- **If missing:**
  - Windows (requires Admin):
    ```powershell
    winget install --id PostgreSQL.PostgreSQL.14 -e --accept-package-agreements --accept-source-agreements
    Start-Service postgresql-x64-14
    ```
  - Linux (Ubuntu/Debian):
    ```bash
    sudo apt-get update && sudo apt-get install -y postgresql postgresql-contrib
    sudo systemctl enable --now postgresql
    ```
- **Ensure PostgreSQL is running** (`Start-Service postgresql-x64-14` on Windows if stopped).
- **Create the `odoo` superuser role** (needed so `sql/init_db.sql` can run `CREATE EXTENSION IF NOT EXISTS pg_trgm;`):
  ```sql
  DO $$
  BEGIN
      IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'odoo') THEN
          CREATE USER odoo WITH SUPERUSER CREATEDB PASSWORD 'odoo';
      ELSE
          ALTER USER odoo WITH SUPERUSER CREATEDB PASSWORD 'odoo';
      END IF;
  END $$;
  ```
  Verify with `psql -U odoo -h localhost -p 5432 -d postgres -c "SELECT current_user, version();"`.

### Step 1.4 — Locate or Install Odoo 14.0 & Verify Pillow
- **Windows:**
  - Search `C:\Program Files\Odoo 14.0*`, `C:\Odoo14*`, `D:\Odoo14*` (and check `Get-CimInstance Win32_Service -Filter "Name LIKE '%odoo%'"`) for Odoo's bundled `python\python.exe`, `server\odoo-bin`, and `server\odoo\addons`.
  - If missing (requires Admin):
    1. Download `https://nightly.odoo.com/14.0/nightly/exe/odoo_14.0.latest.exe` to `$env:TEMP\odoo14_setup.exe`.
    2. Install silently (`Start-Process -FilePath "$env:TEMP\odoo14_setup.exe" -ArgumentList "/S /D=C:\Odoo14" -Wait -PassThru`), delete the installer, then search `C:\Odoo14*` and `C:\Program Files\Odoo 14.0*` to find the actual installed folder.
  - Stop any default Windows Odoo background service so port `8069` is free:
    ```powershell
    Stop-Service *odoo* -ErrorAction SilentlyContinue
    Set-Service -Name "odoo-server-14.0" -StartupType Manual -ErrorAction SilentlyContinue
    ```
- **Linux:** Locate `python3`, `odoo-bin` (or install Odoo 14 nightly/source), and its core `odoo/addons` directory.
- **Verify `Pillow` in Odoo's Python (`$ODOO_PY`):**
  ```powershell
  & $ODOO_PY -c "import PIL; from PIL import Image; print('PIL OK:', PIL.__version__)"
  ```
  If missing: `& $ODOO_PY -m pip install Pillow`.

### Step 1.5 — Generate `<REPO_ROOT>/odoo.conf`
Write `<REPO_ROOT>/odoo.conf` dynamically using the detected `<ODOO_CORE_ADDONS>` and `<REPO_ROOT>`:

```ini
[options]
addons_path = <ODOO_CORE_ADDONS>,<REPO_ROOT>/custom_addons
admin_passwd = admin
bin_path = <ODOO_THIRDPARTY_BIN_IF_WINDOWS>
data_dir = <REPO_ROOT>/sessions
db_host = localhost
db_port = 5432
db_user = odoo
db_password = odoo
http_port = 8069
longpolling_port = 8072
logfile = <REPO_ROOT>/odoo.log
log_level = info
```

Verify checkpoint:
- `& $ODOO_PY $ODOO_BIN -c "$REPO_ROOT\odoo.conf" --version` exits with code `0`.
- Port `8069` is not in use.

---

## Phase 2: Initialize Database `claim_dev` & Install `claim_photo_vault`

1. Run:
   ```powershell
   & $ODOO_PY $ODOO_BIN -c "$REPO_ROOT\odoo.conf" -d claim_dev -i claim_photo_vault --without-demo=all --stop-after-init
   ```
   - Must exit with code `0`.
   - `hooks.py` automatically runs `sql/init_db.sql` and sets `claim_vault.storage_root` to `<REPO_ROOT>/storage` (unless `D:\ClaimVault_Storage` already exists).
2. Confirm `claim_vault.storage_root` points to a valid directory on the current machine, and verify PostgreSQL objects in `claim_dev`:
   - Triggers: `claim_complete_check`, `claim_photo_audit_trg`
   - Indexes: `uq_active_claim_photo_checksum`, `idx_vehicle_matricule_trgm`, `idx_partner_name_trgm`
   - View: `v_claim_photo_summary`

---

## Phase 3: Seed Demo Data & Realistic Inspection Photos

On Windows, always set `$env:ODOO_RC = "$REPO_ROOT\odoo.conf"` before calling `odoo-bin shell`:

```powershell
$env:ODOO_RC = "$REPO_ROOT\odoo.conf"
Get-Content "$REPO_ROOT\custom_addons\claim_photo_vault\scripts\seed_demo.py" -Raw | `
  & $ODOO_PY $ODOO_BIN shell -c "$REPO_ROOT\odoo.conf" -d claim_dev --no-http
```

Verify:
- Output contains `SEED_OK: partners=5, vehicles=6, claims=4, photos=13`.
- `<STORAGE_ROOT>` contains `26` `.jpg` files (`13` full-resolution photos + `13` `256x256` thumbnails).

---

## Phase 4: Automated Verification & Launch

1. **Run functional checks via `odoo-bin shell`** (use a temporary test claim and clean it up afterward):
   - Transitioning an incomplete claim to `expert_report_received` raises `odoo.exceptions.ValidationError`.
   - Attaching *Avant*, *Arrière*, and *Châssis* photos allows transitioning to `expert_report_received`.
   - Re-importing the exact same image bytes into the same claim skips the duplicate (`was_dup == True`).
   - Archiving a photo (`photo.write({'active': False})`) inserts an `ARCHIVE` row in `claim.photo.audit`.
   - `env['claim.photo.integrity.wizard'].create({}).action_check_integrity()` returns `missing_count == 0`.
2. **Start the Odoo 14 server** as a background/daemon process:
   ```powershell
   & $ODOO_PY $ODOO_BIN -c "$REPO_ROOT\odoo.conf"
   ```
3. **Verify live HTTP endpoints:**
   - `GET http://localhost:8069/` returns HTTP `200` or `303`.
   - Authenticate via `POST http://localhost:8069/web/session/authenticate` (`db='claim_dev'`, `login='admin'`, `password='admin'`) and verify `GET http://localhost:8069/claim_vault/image/<photo_id>/thumb` returns HTTP `200` with `Content-Type: image/jpeg`.
4. **Report to the user:**
   - Live URL: `http://localhost:8069`
   - Database: `claim_dev`
   - Credentials: `admin` / `admin`
   - Local storage path: `<STORAGE_ROOT>`
   - Summary of all passed checks and how to open **Coffre Photos Sinistres** in Odoo.
