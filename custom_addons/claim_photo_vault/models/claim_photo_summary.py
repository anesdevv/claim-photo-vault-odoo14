from odoo import fields, models


class ClaimPhotoSummary(models.Model):
    _name = 'claim.photo.summary'
    _description = 'Synthèse des photos par sinistre et catégorie'
    _auto = False
    _table = 'v_claim_photo_summary'
    _order = 'claim_id, id'

    claim_id = fields.Many2one(
        'insurance.claim',
        string='Sinistre',
        readonly=True,
    )
    claim_number = fields.Char(string='N° Sinistre', readonly=True)
    category_id = fields.Many2one(
        'claim.photo.category',
        string='Catégorie',
        readonly=True,
    )
    category_name = fields.Char(string='Nom Catégorie', readonly=True)
    is_mandatory = fields.Boolean(string='Obligatoire', readonly=True)
    photo_count = fields.Integer(string='Nombre de photos', readonly=True)
