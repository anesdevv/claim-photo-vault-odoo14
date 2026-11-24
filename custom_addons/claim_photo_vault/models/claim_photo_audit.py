from odoo import fields, models


class ClaimPhotoAudit(models.Model):
    _name = 'claim.photo.audit'
    _description = "Journal d'audit des photos sinistres"
    _order = 'created_at desc, id desc'

    photo_id = fields.Many2one(
        'claim.photo',
        string='Photo',
        ondelete='set null',
    )
    claim_number = fields.Char(string='N° Sinistre', required=True)
    photo_filename = fields.Char(string='Fichier', required=True)
    action = fields.Selection(
        [
            ('ARCHIVE', 'Archivage'),
            ('RESTORE', 'Restauration'),
            ('RECATEGORIZE', 'Recatégorisation'),
        ],
        string='Action',
        required=True,
    )
    old_value = fields.Text(string='Ancienne valeur')
    new_value = fields.Text(string='Nouvelle valeur')
    user_id = fields.Many2one(
        'res.users',
        string='Utilisateur',
        ondelete='set null',
    )
    created_at = fields.Datetime(
        string='Date',
        default=fields.Datetime.now,
    )
