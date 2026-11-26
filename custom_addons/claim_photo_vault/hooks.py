import os

from odoo import SUPERUSER_ID, api


def post_init_hook(cr, registry):
    """Execute PostgreSQL DDL script and ensure local storage directory is configured."""
    module_dir = os.path.dirname(os.path.abspath(__file__))
    sql_path = os.path.join(module_dir, 'sql', 'init_db.sql')
    with open(sql_path, 'r', encoding='utf-8') as sql_file:
        sql_script = sql_file.read()
    cr.execute(sql_script)

    env = api.Environment(cr, SUPERUSER_ID, {})
    icp = env['ir.config_parameter'].sudo()
    current_root = icp.get_param('claim_vault.storage_root') or ''
    if not current_root or (
        current_root == r'D:\ClaimVault_Storage' and not os.path.isdir(current_root)
    ):
        repo_root = os.path.abspath(os.path.join(module_dir, '..', '..'))
        local_storage = os.path.join(repo_root, 'storage')
        os.makedirs(local_storage, exist_ok=True)
        icp.set_param('claim_vault.storage_root', local_storage)
    else:
        os.makedirs(current_root, exist_ok=True)
