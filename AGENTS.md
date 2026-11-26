# AI Agent Instructions — Claim Photo Vault (`claim_photo_vault`)

If the user asks you to **install, configure, seed, verify, or run** this repository on their machine, read **`INSTALL_WITH_AI.md`** in full and execute its phases sequentially.

## Critical Rules for Any AI Agent

1. **Do NOT modify `custom_addons/claim_photo_vault/` source code unless fixing a verified environment issue** — the module is already complete and tested on Odoo 14.0 + PostgreSQL 14.
2. **Strict Odoo 14 XML syntax:** Never change `attrs="{'invisible': [...]}"` or `states="..."` to Odoo 16/17+ syntax.
3. **PostgreSQL `odoo` role requires `SUPERUSER` + `CREATEDB`:** `hooks.py` executes `sql/init_db.sql` (`CREATE EXTENSION IF NOT EXISTS pg_trgm;`) during module install.
4. **Always use Odoo's bundled Python for `Pillow` and `odoo-bin`:** On Windows, installing `Pillow` into system Python will NOT make it available to Odoo's bundled `python.exe`.
5. **Windows Privilege Check:** Installing PostgreSQL or Odoo 14, or starting Windows services (`Start-Service`), requires an **Administrator** shell. Check elevation before launching silent installers so you do not hang on a hidden UAC prompt.
6. **Windows `ODOO_RC` Environment Variable:** Before running `odoo-bin shell` on Windows, set `ODOO_RC=<REPO_ROOT>\odoo.conf` so `odoo.cli.command.main()` reads your configured `data_dir` instead of a locked `AppData\Local\OpenERP S.A\Odoo` directory.
7. **Storage Path Portability (`claim_vault.storage_root`):** `data/default_data.xml` defaults `claim_vault.storage_root` to `D:\ClaimVault_Storage`. If the target machine is Linux/macOS or has no `D:\` drive, create `<REPO_ROOT>/storage` and update `ir.config_parameter` (`claim_vault.storage_root`) immediately after installing the module.
8. **Stop Default Odoo Windows Service:** If Odoo 14's Windows installer registers `odoo-server-14.0` on port `8069`, stop it (`Stop-Service *odoo*`) before starting Odoo with `<REPO_ROOT>/odoo.conf`.
9. **Never stop at errors:** Every phase checkpoint must exit with code `0` (or verified HTTP `200`/`303`) before moving to the next step.

## Key Files

- `INSTALL_WITH_AI.md` — Step-by-step automated installation & verification playbook for AI agents
- `README.md` — Human-readable setup, usage guide, and benchmark summary
- `PRD.md` — Technical specification (3NF schema, triggers, security, controllers)
- `odoo.conf.example` — Template configuration file (copy to `odoo.conf`, never commit `odoo.conf`)
- `custom_addons/claim_photo_vault/scripts/seed_demo.py` — Seeds 5 clients, 6 vehicles, 4 claims, and 13 realistic photos from `data/demo_images/`
- `custom_addons/claim_photo_vault/scripts/benchmark_100k.sql` — 100k-row `pg_trgm` GIN benchmark + automatic cleanup
