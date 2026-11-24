{
    'name': 'Claim Photo Vault',
    'version': '14.0.1.0.0',
    'summary': 'Local-first storage and 3NF relational vault for motor insurance claim photos',
    'description': """
        Module Odoo 14 de gestion et d'archivage local des photos de sinistres automobiles :
        - Modèle relationnel normalisé 3NF
        - Stockage local sur disque + miniatures Pillow 256x256
        - Déduplication SHA-256 et contrôle d'intégrité / export ZIP
        - Contraintes CHECK, index GIN trigrammes (pg_trgm), vue SQL et triggers PL/pgSQL
    """,
    'author': 'ClaimPhotoVault PFE',
    'category': 'Operations/Insurance',
    'depends': ['base', 'mail'],
    'data': [
        'security/security_groups.xml',
        'security/ir.model.access.csv',
        'data/default_data.xml',
        'views/vehicle_views.xml',
        'views/photo_views.xml',
        'views/category_tag_audit_views.xml',
        'views/wizard_views.xml',
        'views/claim_views.xml',
        'views/menus.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': True,
    'auto_install': False,
}
