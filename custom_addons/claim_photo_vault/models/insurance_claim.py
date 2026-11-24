import psycopg2

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class InsuranceClaim(models.Model):
    _name = 'insurance.claim'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Sinistre Automobile'
    _order = 'accident_date desc, id desc'

    name = fields.Char(
        string='N° Sinistre',
        required=True,
        copy=False,
        readonly=True,
        default='Nouveau',
    )
    accident_date = fields.Date(
        string="Date de l'accident",
        required=True,
        default=fields.Date.context_today,
        tracking=True,
    )
    state = fields.Selection(
        [
            ('draft', 'Brouillon'),
            ('in_progress', 'En cours'),
            ('expert_report_received', "Rapport d'expertise reçu"),
            ('closed', 'Clôturé'),
        ],
        string='État',
        default='draft',
        required=True,
        tracking=True,
    )
    vehicle_id = fields.Many2one(
        'insurance.vehicle',
        string='Véhicule',
        required=True,
        ondelete='restrict',
        tracking=True,
    )
    partner_id = fields.Many2one(
        'res.partner',
        string='Assuré',
        related='vehicle_id.partner_id',
        store=False,
        readonly=True,
    )
    driver_name = fields.Char(string='Conducteur déclaré')
    notes = fields.Text(string='Circonstances / Observations')
    photo_ids = fields.One2many(
        'claim.photo',
        'claim_id',
        string='Photos',
    )
    photo_count = fields.Integer(
        string='Nb Photos',
        compute='_compute_photo_stats',
    )
    missing_mandatory_info = fields.Char(
        string='Catégories obligatoires manquantes',
        compute='_compute_photo_stats',
    )
    summary_ids = fields.One2many(
        'claim.photo.summary',
        'claim_id',
        string='Synthèse par catégorie',
        readonly=True,
    )

    @api.depends('photo_ids', 'photo_ids.active', 'photo_ids.category_id')
    def _compute_photo_stats(self):
        mandatory_cats = self.env['claim.photo.category'].search(
            [('is_mandatory', '=', True)],
            order='sequence, id',
        )
        for rec in self:
            active_photos = rec.photo_ids.filtered(lambda p: p.active)
            rec.photo_count = len(active_photos)
            present_cat_ids = set(active_photos.mapped('category_id').ids)
            missing = [cat.name for cat in mandatory_cats if cat.id not in present_cat_ids]
            if missing:
                rec.missing_mandatory_info = (
                    'Catégories obligatoires manquantes : ' + ', '.join(missing)
                )
            else:
                rec.missing_mandatory_info = False

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env['ir.sequence']
        for vals in vals_list:
            if vals.get('name', 'Nouveau') == 'Nouveau':
                vals['name'] = seq.next_by_code('insurance.claim') or 'Nouveau'
        return super().create(vals_list)

    def write(self, vals):
        try:
            res = super().write(vals)
            if 'state' in vals:
                self.env['claim.photo'].flush()
                self.flush()
            return res
        except psycopg2.Error as exc:
            diag = getattr(exc, 'diag', None)
            primary = getattr(diag, 'message_primary', None) if diag else None
            raw_msg = primary or getattr(exc, 'pgerror', None) or str(exc)
            if 'VALIDATION_COMPLETUDE' in raw_msg:
                clean_msg = raw_msg.split('VALIDATION_COMPLETUDE:', 1)[-1].strip()
                clean_msg = clean_msg.splitlines()[0].strip()
                raise ValidationError(clean_msg or raw_msg) from exc
            raise

    def action_set_in_progress(self):
        self.write({'state': 'in_progress'})

    def action_set_expert_received(self):
        self.write({'state': 'expert_report_received'})

    def action_close(self):
        self.write({'state': 'closed'})

    def action_view_photos(self):
        self.ensure_one()
        return {
            'name': f'Photos - {self.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'claim.photo',
            'view_mode': 'kanban,tree,form',
            'domain': [('claim_id', '=', self.id)],
            'context': {'default_claim_id': self.id},
        }

    def action_open_import_wizard(self):
        self.ensure_one()
        return {
            'name': 'Importer des photos',
            'type': 'ir.actions.act_window',
            'res_model': 'claim.photo.import.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_claim_id': self.id},
        }

    def action_export_zip(self):
        self.ensure_one()
        wizard = self.env['claim.photo.integrity.wizard'].create({'claim_id': self.id})
        return wizard.action_export_zip()
