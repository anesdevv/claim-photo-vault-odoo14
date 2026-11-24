import base64
import io
import os
import re
import zipfile

from odoo import fields, models
from odoo.exceptions import UserError


class IntegrityCheckWizard(models.TransientModel):
    _name = 'claim.photo.integrity.wizard'
    _description = "Contrôle d'intégrité disque et export ZIP"

    claim_id = fields.Many2one(
        'insurance.claim',
        string='Sinistre',
        help='Laissez vide pour vérifier toutes les photos actives du coffre.',
    )
    total_checked = fields.Integer(string='Photos vérifiées', readonly=True)
    missing_count = fields.Integer(string='Anomalies détectées', readonly=True)
    report_text = fields.Text(string="Rapport d'intégrité", readonly=True)
    zip_file = fields.Binary(string='Archive ZIP', readonly=True)
    zip_filename = fields.Char(string='Nom du fichier ZIP', readonly=True)

    def action_check_integrity(self):
        self.ensure_one()
        domain = [('active', '=', True)]
        if self.claim_id:
            domain.append(('claim_id', '=', self.claim_id.id))

        photos = self.env['claim.photo'].search(domain)
        storage_root = self.env['claim.photo'].get_storage_root()
        anomalies = []

        for photo in photos:
            for label, rel in (('Original', photo.relative_path), ('Miniature', photo.thumbnail_path)):
                norm_rel = (rel or '').replace('\\', '/')
                parts = [p for p in norm_rel.split('/') if p]
                if not parts or '..' in parts or os.path.isabs(rel or ''):
                    anomalies.append(
                        f'[{photo.claim_id.name}] Photo #{photo.id} ({photo.name}) : chemin {label} invalide ({rel})'
                    )
                    continue
                abs_path = os.path.abspath(os.path.join(storage_root, *parts))
                if os.path.commonpath([storage_root, abs_path]) != storage_root or not os.path.isfile(abs_path):
                    anomalies.append(
                        f'[{photo.claim_id.name}] Photo #{photo.id} ({photo.name}) : {label} manquant sur disque ({abs_path})'
                    )

        if anomalies:
            report = '\n'.join(anomalies)
        else:
            report = f'Aucune anomalie détectée sur {len(photos)} photo(s) active(s) dans {storage_root}.'

        self.write(
            {
                'total_checked': len(photos),
                'missing_count': len(anomalies),
                'report_text': report,
            }
        )
        return {
            'name': "Contrôle d'intégrité & Export ZIP",
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def action_export_zip(self):
        self.ensure_one()
        if not self.claim_id:
            raise UserError('Veuillez sélectionner un sinistre pour exporter son archive ZIP.')

        photos = self.env['claim.photo'].search(
            [('claim_id', '=', self.claim_id.id), ('active', '=', True)],
            order='category_id, id',
        )
        if not photos:
            raise UserError(f"Aucune photo active trouvée pour le sinistre {self.claim_id.name}.")

        storage_root = self.env['claim.photo'].get_storage_root()
        buf = io.BytesIO()
        used_names = set()
        added = 0

        with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
            for photo in photos:
                norm_rel = (photo.relative_path or '').replace('\\', '/')
                parts = [p for p in norm_rel.split('/') if p]
                if not parts or '..' in parts:
                    continue
                abs_path = os.path.abspath(os.path.join(storage_root, *parts))
                if os.path.commonpath([storage_root, abs_path]) != storage_root or not os.path.isfile(abs_path):
                    continue

                cat_folder = re.sub(
                    r'[\\/:*?"<>|]+',
                    '_',
                    f'{photo.category_id.code}_{photo.category_id.name}',
                ).strip('_')
                safe_name = re.sub(r'[\\/:*?"<>|]+', '_', photo.name or f'photo_{photo.id}.jpg')
                arc_name = f'{cat_folder}/{safe_name}'
                if arc_name in used_names:
                    stem, ext = os.path.splitext(safe_name)
                    arc_name = f'{cat_folder}/{stem}_{photo.id}{ext}'
                used_names.add(arc_name)

                with open(abs_path, 'rb') as f:
                    zf.writestr(arc_name, f.read())
                    added += 1

        if added == 0:
            raise UserError(
                "Aucun fichier physique n'a été trouvé sur disque pour les photos de ce sinistre."
            )

        claim_safe = re.sub(r'[^A-Za-z0-9_-]+', '_', self.claim_id.name).strip('_')
        zip_name = f'{claim_safe}_photos.zip'
        self.write(
            {
                'zip_file': base64.b64encode(buf.getvalue()),
                'zip_filename': zip_name,
            }
        )
        return {
            'type': 'ir.actions.act_url',
            'url': (
                f'/web/content/?model={self._name}&id={self.id}'
                f'&field=zip_file&filename_field=zip_filename&download=true'
            ),
            'target': 'self',
        }
