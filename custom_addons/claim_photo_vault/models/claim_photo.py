import hashlib
import io
import os
import re
import uuid

from PIL import Image

from odoo import api, fields, models
from odoo.exceptions import ValidationError

MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024
ALLOWED_FORMATS = {
    'JPEG': ('.jpg', 'image/jpeg'),
    'PNG': ('.png', 'image/png'),
    'WEBP': ('.webp', 'image/webp'),
    'BMP': ('.bmp', 'image/bmp'),
}


class ClaimPhoto(models.Model):
    _name = 'claim.photo'
    _description = 'Photo Sinistre'
    _order = 'create_date desc, id desc'

    name = fields.Char(string='Nom du fichier', required=True)
    claim_id = fields.Many2one(
        'insurance.claim',
        string='Sinistre',
        required=True,
        ondelete='cascade',
        index=True,
    )
    category_id = fields.Many2one(
        'claim.photo.category',
        string='Catégorie',
        required=True,
        ondelete='restrict',
        index=True,
    )
    relative_path = fields.Char(string='Chemin relatif', required=True)
    thumbnail_path = fields.Char(string='Chemin miniature', required=True)
    file_size_bytes = fields.Integer(string='Taille (octets)', required=True)
    mime_type = fields.Char(string='Type MIME', required=True, default='image/jpeg')
    checksum = fields.Char(
        string='Empreinte SHA-256',
        size=64,
        required=True,
        index=True,
    )
    active = fields.Boolean(string='Actif', default=True, index=True)
    tag_ids = fields.Many2many(
        'claim.photo.tag',
        'claim_photo_tag_rel',
        'photo_id',
        'tag_id',
        string='Tags',
    )
    thumbnail_url = fields.Char(
        string='URL Miniature',
        compute='_compute_urls',
    )
    image_url = fields.Char(
        string='URL Image',
        compute='_compute_urls',
    )
    vehicle_matricule = fields.Char(
        string='Matricule',
        related='claim_id.vehicle_id.matricule',
        readonly=True,
    )
    partner_name = fields.Char(
        string='Assuré',
        related='claim_id.vehicle_id.partner_id.name',
        readonly=True,
    )
    fuzzy_query = fields.Char(
        string='Recherche floue (Matricule / Assuré)',
        store=False,
        search='_search_fuzzy_query',
    )

    _sql_constraints = [
        (
            'relative_path_uniq',
            'unique(relative_path)',
            'Le chemin relatif de la photo doit être unique.',
        ),
    ]

    def write(self, vals):
        res = super().write(vals)
        if 'active' in vals or 'category_id' in vals:
            self.flush()
        return res

    def _compute_urls(self):
        for rec in self:
            if rec.id:
                rec.thumbnail_url = '/claim_vault/image/%d/thumb' % rec.id
                rec.image_url = '/claim_vault/image/%d/full' % rec.id
            else:
                rec.thumbnail_url = ''
                rec.image_url = ''

    @api.model
    def _fuzzy_match_ids(self, term, limit=200):
        clean = (term or '').strip()
        if not clean:
            return []
        like_term = f'%{clean}%'
        self.env.cr.execute(
            """
            SELECT p.id
            FROM claim_photo p
            JOIN insurance_claim c ON c.id = p.claim_id
            JOIN insurance_vehicle v ON v.id = c.vehicle_id
            JOIN res_partner rp ON rp.id = v.partner_id
            WHERE (v.matricule %% %s OR rp.name %% %s OR v.matricule ILIKE %s OR rp.name ILIKE %s)
            ORDER BY GREATEST(similarity(v.matricule, %s), similarity(rp.name, %s)) DESC, p.id DESC
            LIMIT %s
            """,
            (clean, clean, like_term, like_term, clean, clean, limit),
        )
        return [row[0] for row in self.env.cr.fetchall()]

    @api.model
    def _search_fuzzy_query(self, operator, value):
        if not value or not isinstance(value, str):
            return []
        ids = self._fuzzy_match_ids(value, limit=200)
        return [('id', 'in', ids)]

    @api.model
    def search_fuzzy(self, query_text, limit=50):
        """Public helper returning photos matching fuzzy pg_trgm search on matricule or partner name."""
        ids = self._fuzzy_match_ids(query_text, limit=limit)
        if not ids:
            return self.browse()
        records = self.browse(ids)
        order_map = {rec_id: idx for idx, rec_id in enumerate(ids)}
        return records.sorted(key=lambda r: order_map.get(r.id, 999999))

    @api.model
    def get_storage_root(self):
        root = self.env['ir.config_parameter'].sudo().get_param(
            'claim_vault.storage_root',
            r'D:\ClaimVault_Storage',
        )
        return os.path.abspath(os.path.normpath(root))

    @api.model
    def store_and_create_photo(self, claim, category, raw_bytes, filename, tag_ids=None):
        """
        Validate image bytes, deduplicate by SHA-256 per active claim, write original and
        256x256 JPEG thumbnail to local storage, and create claim.photo with disk rollback.
        Returns (photo_record_or_None, was_duplicate_bool).
        """
        if not raw_bytes:
            raise ValidationError(f"Le fichier '{filename}' est vide.")
        file_size = len(raw_bytes)
        if file_size > MAX_FILE_SIZE_BYTES:
            raise ValidationError(
                f"Le fichier '{filename}' dépasse la limite autorisée de 15 Mo."
            )

        try:
            with Image.open(io.BytesIO(raw_bytes)) as img_probe:
                img_format = (img_probe.format or '').upper()
                img_probe.verify()
        except (OSError, ValueError, SyntaxError) as exc:
            raise ValidationError(
                f"Le fichier '{filename}' n'est pas une image valide."
            ) from exc

        if img_format not in ALLOWED_FORMATS:
            raise ValidationError(
                f"Format d'image non supporté ({img_format or 'inconnu'}) pour '{filename}'."
            )

        ext, mime_type = ALLOWED_FORMATS[img_format]
        checksum = hashlib.sha256(raw_bytes).hexdigest()

        existing = self.search(
            [
                ('claim_id', '=', claim.id),
                ('checksum', '=', checksum),
                ('active', '=', True),
            ],
            limit=1,
        )
        if existing:
            return (self.browse(), True)

        storage_root = self.get_storage_root()
        year_str = str((claim.accident_date or fields.Date.context_today(self)).year)
        claim_safe = re.sub(r'[^A-Za-z0-9_-]+', '-', claim.name or f'CLM-{claim.id}').strip('-')
        cat_code = re.sub(r'[^A-Za-z0-9_-]+', '_', category.code or 'PHOTO').upper()
        uid8 = uuid.uuid4().hex[:8]

        rel_dir = f'{year_str}/{claim_safe}'
        rel_path = f'{rel_dir}/{cat_code}_{uid8}{ext}'
        thumb_rel_path = f'{rel_dir}/thumbs/{cat_code}_{uid8}_thumb.jpg'

        abs_orig = os.path.abspath(os.path.join(storage_root, *rel_path.split('/')))
        abs_thumb = os.path.abspath(os.path.join(storage_root, *thumb_rel_path.split('/')))

        if (
            os.path.commonpath([storage_root, abs_orig]) != storage_root
            or os.path.commonpath([storage_root, abs_thumb]) != storage_root
        ):
            raise ValidationError('Chemin de stockage invalide.')

        os.makedirs(os.path.dirname(abs_orig), exist_ok=True)
        os.makedirs(os.path.dirname(abs_thumb), exist_ok=True)

        try:
            with open(abs_orig, 'wb') as orig_f:
                orig_f.write(raw_bytes)

            with Image.open(io.BytesIO(raw_bytes)) as img:
                rgb_img = img.convert('RGB')
                rgb_img.thumbnail((256, 256), Image.LANCZOS)
                rgb_img.save(abs_thumb, format='JPEG', quality=80)

            vals = {
                'name': filename or f'{cat_code}_{uid8}{ext}',
                'claim_id': claim.id,
                'category_id': category.id,
                'relative_path': rel_path.replace('\\', '/'),
                'thumbnail_path': thumb_rel_path.replace('\\', '/'),
                'file_size_bytes': file_size,
                'mime_type': mime_type,
                'checksum': checksum,
                'active': True,
            }
            if tag_ids:
                vals['tag_ids'] = [(6, 0, list(tag_ids))]

            with self.env.cr.savepoint():
                photo = self.create(vals)
            return (photo, False)
        except Exception:
            for path in (abs_orig, abs_thumb):
                if os.path.exists(path):
                    try:
                        os.remove(path)
                    except OSError:
                        pass
            raise
