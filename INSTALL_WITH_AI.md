# AI Automated Installation & Verification Playbook

> **For Users:** Clone this repository, open it in any AI coding assistant (Antigravity, Claude Code, Cursor, Codex, Gemini CLI, etc.), and tell the AI:
> **"Read `AGENTS.md` and `INSTALL_WITH_AI.md`, then install, seed, verify, and start this project on my machine."**

> **For the AI Agent:** Execute Phases 1–4 **in order**. Do not proceed to the next phase until every command in the current phase succeeds (`exit code 0` or verified HTTP response). Detect the user's OS (`Windows` vs `Linux/macOS`) and adapt paths dynamically to `<REPO_ROOT>` (the cloned directory).

---

## Phase 1: Check Prerequisites & Privileges

### 1. Check OS & Elevation (Windows)
- On **Windows**, run:
  ```powershell
  $isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
  Write-Host "IsAdmin: $isAdmin"
  ```
  - If PostgreSQL or Odoo 14 is missing and `IsAdmin` is `False`, **stop and ask the user** to either restart the IDE/agent as Administrator or run the two installers in an elevated PowerShell (`winget` and NSIS `/S` require elevation and will hang or fail with `requires elevation` otherwise).

### 2. Locate or Install PostgreSQL 12+ (14 recommended)
- **Windows:**
  - Check `Get-Service *postgres*` and `psql.exe` under `C:\Program Files\PostgreSQL` or `D:\PostgreSQL`.
  - If missing (requires Admin):
    ```powershell
    winget install --id PostgreSQL.PostgreSQL.14 -e --accept-package-agreements --accept-source-agreements
    Start-Service postgresql-x64-14
    ```
- **Linux (Ubuntu/Debian):**
  ```bash
  sudo apt-get update && sudo apt-get install -y postgresql postgresql-contrib
  sudo systemctl enable --now postgresql
  ```
- **Create the `odoo` database role:**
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
  Verify login works: `psql -U odoo -h localhost -p 5432 -d postgres -c "SELECT current_user, version();"`.

### 3. Locate or Install Odoo 14.0 Community Edition & Pillow
- **Windows:**
  - Search `D:\Odoo14*`, `C:\Program Files\Odoo 14.0*`, `C:\Odoo14*` for `python\python.exe` and `server\odoo-bin`.
  - If missing (requires Admin):
    - Download the latest Windows installer from `https://nightly.odoo.com/14.0/nightly/exe/odoo_14.0.latest.exe`.
    - Run silent install (`Start-Process -FilePath "<exe>" -ArgumentList "/S /D=D:\Odoo14" -Wait -PassThru`), then re-search `D:\Odoo14*` and `C:\Program Files\Odoo 14.0*` (NSIS may install to `C:\Program Files\Odoo 14.0.<date>`). Delete the installer `.exe` afterward.
  - Stop any default Odoo Windows service so port `8069` is free:
    ```powershell
    Stop-Service *odoo* -ErrorAction SilentlyContinue
    Set-Service -Name "odoo-server-14.0" -StartupType Manual -ErrorAction SilentlyContinue
    ```
- **Verify `Pillow` inside Odoo's Python (`$ODOO_PY`):**
  ```powershell
  & $ODOO_PY -c "import PIL; from PIL import Image; print('PIL OK:', PIL.__version__)"
  ```
  If missing, install into Odoo's Python: `& $ODOO_PY -m pip install Pillow`.

### 4. Create Local Directories & `odoo.conf`
- Choose storage root:
  - On Windows, if `D:\` exists, use `D:\ClaimVault_Storage` (matches `data/default_data.xml`); otherwise use `<REPO_ROOT>\storage`.
  - Create `<REPO_ROOT>\sessions` and `<STORAGE_ROOT>`.
- Create `<REPO_ROOT>\odoo.conf` from `odoo.conf.example`, setting:
  - `addons_path = <ODOO_CORE_ADDONS_PATH>,<REPO_ROOT>/custom_addons` (verify `<ODOO_CORE_ADDONS_PATH>` actually exists and contains `base` and `mail`)
  - `data_dir = <REPO_ROOT>/sessions`
  - `db_host = localhost`, `db_port = 5432`, `db_user = odoo`, `db_password = odoo`
  - `http_port = 8069`, `admin_passwd = admin`
  - `logfile = <REPO_ROOT>/odoo.log`
- Check `<ODOO_PY> <ODOO_BIN> -c <REPO_ROOT>/odoo.conf --version` exits `0` and port `8069` is free.

---

## Phase 2: Initialize Database `claim_dev` & Install `claim_photo_vault`

1. Run module installation:
   ```powershell
   & $ODOO_PY $ODOO_BIN -c "<REPO_ROOT>/odoo.conf" -d claim_dev -i claim_photo_vault --without-demo=all --stop-after-init
   ```
   - Must exit with code `0`. If it fails, inspect `<REPO_ROOT>/odoo.log` and resolve before continuing.
2. Verify `sql/init_db.sql` objects exist in PostgreSQL (`claim_dev`):
   - Triggers: `claim_complete_check` on `insurance_claim`, `claim_photo_audit_trg` on `claim_photo`
   - Indexes: `uq_active_claim_photo_checksum`, `idx_vehicle_matricule_trgm`, `idx_partner_name_trgm`
   - View: `v_claim_photo_summary`
3. **If `<STORAGE_ROOT>` is NOT `D:\ClaimVault_Storage`** (e.g., Linux/macOS or Windows without `D:\`), update the system parameter right now via `odoo-bin shell`:
   ```python
   env['ir.config_parameter'].sudo().set_param('claim_vault.storage_root', r'<STORAGE_ROOT>')
   env.cr.commit()
   ```

---

## Phase 3: Seed Demo Data

On Windows, always set `$env:ODOO_RC = "<REPO_ROOT>\odoo.conf"` before calling `odoo-bin shell` so Odoo uses `<REPO_ROOT>/sessions` instead of `AppData\Local\OpenERP S.A\Odoo`.

```powershell
$env:ODOO_RC = "<REPO_ROOT>\odoo.conf"
Get-Content "<REPO_ROOT>/custom_addons/claim_photo_vault/scripts/seed_demo.py" -Raw | `
  & $ODOO_PY $ODOO_BIN shell -c "<REPO_ROOT>/odoo.conf" -d claim_dev --no-http
```

Verify output prints `SEED_OK: partners=5, vehicles=6, claims=4, photos=13` and that `<STORAGE_ROOT>` contains `26` `.jpg` files (`13` full-size + `13` `256x256` thumbnails).

---

## Phase 4: Automated Verification & Server Launch

1. **Run functional checks in `odoo-bin shell` (create a temporary claim, test, then clean up):**
   - **Completeness Trigger (`VALIDATION_COMPLETUDE`):** Transitioning an incomplete claim to `expert_report_received` must raise `odoo.exceptions.ValidationError`; once *Avant*, *Arrière*, and *Châssis* photos are attached, the transition succeeds.
   - **SHA-256 Deduplication:** Calling `Photo.store_and_create_photo(...)` twice with identical bytes on the same claim returns `(empty, True)` on the second call.
   - **Audit Trigger:** `photo.write({'active': False})` inserts an `ARCHIVE` row in `claim.photo.audit`.
   - **Disk Integrity Check:** `env['claim.photo.integrity.wizard'].create({}).action_check_integrity()` reports `missing_count == 0`.
2. **Start the Odoo 14 server** in the background (with `<REPO_ROOT>/odoo.conf`):
   ```powershell
   & $ODOO_PY $ODOO_BIN -c "<REPO_ROOT>/odoo.conf"
   ```
3. **Verify HTTP endpoints:**
   - `GET http://localhost:8069/` returns HTTP `200` or `303`.
   - Authenticate via `POST http://localhost:8069/web/session/authenticate` (`db='claim_dev'`, `login='admin'`, `password='admin'`) and verify `GET http://localhost:8069/claim_vault/image/<photo_id>/thumb` returns HTTP `200` with `Content-Type: image/jpeg`.
4. **(Optional) Benchmark:** Run `custom_addons/claim_photo_vault/scripts/benchmark_100k.sql` via `psql` to verify `GIN` trigram index plans (the script cleans up its 100k synthetic rows automatically).

---

## Report Back to the User

Provide:
- Live URL (`http://localhost:8069`)
- Database (`claim_dev`) & credentials (`admin` / `admin`)
- Local storage path (`<STORAGE_ROOT>`)
- Confirmation that all verification checks passed and where to click **Coffre Photos Sinistres** in the Odoo UI.
