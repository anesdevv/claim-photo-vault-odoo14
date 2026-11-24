from odoo import fields, models


class ClaimPhotoTag(models.Model):
    _name = 'claim.photo.tag'
    _description = 'Tag Photo Sinistre'
    _order = 'name'

    name = fields.Char(string='Nom', required=True)
    color = fields.Integer(string='Couleur')

    _sql_constraints = [
        ('name_uniq', 'unique(name)', 'Ce tag existe déjà.'),
    ]
