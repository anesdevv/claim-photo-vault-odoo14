# AI Agent Instructions — Claim Photo Vault (`claim_photo_vault`)

## Trigger Behavior
When the user says **"install this project"**, **"set up this project"**, **"run this project"**, or anything similar:
- **Immediately read `INSTALL_WITH_AI.md` in full and execute Phases 1–4 sequentially** using the **current cloned repository directory** (`<REPO_ROOT>`) on **whatever drive or OS** the user cloned it into (`C:\`, `D:\`, `E:\`, Linux, macOS).
- **Do NOT require `D:\` drive.** Every file, session folder, photo storage folder, and `odoo.conf` should live inside `<REPO_ROOT>` (or standard OS install paths for PostgreSQL / Odoo 14).
- **Do NOT ask the user for configuration choices** when sensible defaults exist (`db_name=claim_dev`, `db_user=odoo`, `db_password=odoo`, `http_port=8069`, `admin_passwd=admin`, `storage_root=<REPO_ROOT>/storage`). Only pause to ask the user if an OS-level permission block (such as Windows UAC / non-Administrator shell) prevents installing PostgreSQL or Odoo 14.

## Critical Technical Guardrails (Must Follow)

1. **Do NOT modify `custom_addons/claim_photo_vault/` source code** unless fixing a verified environment issue — the module is complete and verified on Odoo 14.0 + PostgreSQL 14.
2. **Strict Odoo 14 XML syntax:** Never convert `attrs="{'invisible': [...]}"` or `states="..."` to Odoo 16/17+ syntax.
3. **PostgreSQL `odoo` role MUST be `SUPERUSER` + `CREATEDB`:** `hooks.py` runs `sql/init_db.sql` (`CREATE EXTENSION IF NOT EXISTS pg_trgm;`) during module install.
4. **Use Odoo's bundled Python for `Pillow` and `odoo-bin`:** On Windows, installing `Pillow` into system Python does NOT make it available to Odoo's bundled `python.exe`.
5. **Windows Privilege Check:** Check `IsAdmin` before running `winget` or silent `.exe` installers on Windows. If `IsAdmin` is `False` and PostgreSQL or Odoo 14 is missing, tell the user to run the exact installer commands in an Administrator PowerShell (or restart the AI tool as Administrator) rather than hanging on a hidden UAC prompt.
6. **Windows `ODOO_RC` Variable:** Before running `odoo-bin shell` on Windows, always set `ODOO_RC=<REPO_ROOT>\odoo.conf` so `odoo.cli.command.main()` uses `<REPO_ROOT>\sessions` instead of `AppData\Local\OpenERP S.A\Odoo`.
7. **Stop Default Windows Odoo Service:** If the Odoo 14 Windows installer registered `odoo-server-14.0`, stop it (`Stop-Service *odoo* -ErrorAction SilentlyContinue`) so port `8069` is free for `<REPO_ROOT>\odoo.conf`.
8. **Strict Checkpoint Rule:** Verify every command exits `0` (and HTTP `200`/`303` responds on `http://localhost:8069`) before reporting success.

## Repository Map

- `INSTALL_WITH_AI.md` — Complete 4-phase autonomous installation & verification procedure
- `README.md` — Human-readable setup, usage guide, and benchmark summary
- `PRD.md` — Technical specification (3NF schema, triggers, security, controllers)
- `odoo.conf.example` — Config template (copy/generate `odoo.conf`; `odoo.conf` is gitignored)
- `custom_addons/claim_photo_vault/` — The Odoo 14 module (`hooks.py` auto-creates `<REPO_ROOT>/storage` if `D:\ClaimVault_Storage` does not exist)
- `custom_addons/claim_photo_vault/scripts/seed_demo.py` — Seeds 5 clients, 6 vehicles, 4 claims, and 13 realistic car photos from `data/demo_images/`
- `custom_addons/claim_photo_vault/scripts/benchmark_100k.sql` — 100k-row `pg_trgm` GIN benchmark + automatic cleanup
