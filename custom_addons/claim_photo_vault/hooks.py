import os


def post_init_hook(cr, registry):
    """Execute PostgreSQL extensions, constraints, indexes, view, and triggers."""
    module_dir = os.path.dirname(os.path.abspath(__file__))
    sql_path = os.path.join(module_dir, 'sql', 'init_db.sql')
    with open(sql_path, 'r', encoding='utf-8') as sql_file:
        sql_script = sql_file.read()
    cr.execute(sql_script)
