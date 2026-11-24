from odoo import fields, models


class ClaimPhotoCategory(models.Model):
    _name = 'claim.photo.category'
    _description = 'Catégorie de Photo Sinistre'
    _order = 'sequence, id'

    name = fields.Char(string='Nom', required=True)
    code = fields.Char(string='Code', required=True)
    is_mandatory = fields.Boolean(string='Obligatoire', default=False)
    sequence = fields.Integer(string='Séquence', default=10)

    _sql_constraints = [
        ('name_uniq', 'unique(name)', 'Le nom de catégorie doit être unique.'),
        ('code_uniq', 'unique(code)', 'Le code de catégorie doit être unique.'),
    ]
