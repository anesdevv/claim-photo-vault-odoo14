import base64

from odoo import fields, models
from odoo.exceptions import UserError


class PhotoImportWizard(models.TransientModel):
    _name = 'claim.photo.import.wizard'
    _description = "Assistant d'importation de photos sinistre"

    claim_id = fields.Many2one(
        'insurance.claim',
        string='Sinistre',
        required=True,
    )
    category_id = fields.Many2one(
        'claim.photo.category',
        string='Catégorie',
        required=True,
    )
    tag_ids = fields.Many2many(
        'claim.photo.tag',
        string='Tags',
    )
    attachment_ids = fields.Many2many(
        'ir.attachment',
        'claim_photo_import_att_rel',
        'wizard_id',
        'attachment_id',
        string='Photos',
    )

    def action_import_photos(self):
        self.ensure_one()
        if not self.attachment_ids:
            raise UserError('Veuillez sélectionner au moins une image à importer.')

        photo_model = self.env['claim.photo']
        imported_count = 0
        skipped_count = 0
        tag_ids = self.tag_ids.ids

        attachments = self.attachment_ids
        for att in attachments:
            raw_bytes = base64.b64decode(att.datas or b'')
            filename = att.name or 'photo.jpg'
            photo, is_dup = photo_model.store_and_create_photo(
                self.claim_id,
                self.category_id,
                raw_bytes,
                filename,
                tag_ids=tag_ids,
            )
            if is_dup:
                skipped_count += 1
            elif photo:
                imported_count += 1

        self.write({'attachment_ids': [(5, 0, 0)]})
        attachments.sudo().unlink()

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Importation terminée',
                'message': f'{imported_count} photo(s) importée(s), {skipped_count} doublon(s) ignoré(s).',
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
