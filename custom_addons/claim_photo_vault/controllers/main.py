import os

from werkzeug.exceptions import Forbidden

from odoo import http
from odoo.exceptions import AccessError
from odoo.http import request


class ClaimPhotoVaultController(http.Controller):

    @http.route(
        '/claim_vault/image/<int:photo_id>/<string:variant>',
        type='http',
        auth='user',
    )
    def serve_claim_photo(self, photo_id, variant, **kwargs):
        if variant not in ('full', 'thumb'):
            return request.not_found()

        photo_model = request.env['claim.photo'].with_context(active_test=False)
        try:
            photo_model.check_access_rights('read')
            photo = photo_model.browse(photo_id)
            if not photo.exists():
                return request.not_found()
            photo.check_access_rule('read')
        except AccessError:
            raise Forbidden()

        rel_path = photo.thumbnail_path if variant == 'thumb' else photo.relative_path
        if not rel_path:
            return request.not_found()

        normalized_rel = rel_path.replace('\\', '/')
        parts = [p for p in normalized_rel.split('/') if p]
        if (
            os.path.isabs(rel_path)
            or normalized_rel.startswith('/')
            or '..' in parts
            or not parts
        ):
            raise Forbidden()

        storage_root = request.env['ir.config_parameter'].sudo().get_param(
            'claim_vault.storage_root',
            r'D:\ClaimVault_Storage',
        )
        abs_root = os.path.abspath(os.path.normpath(storage_root))
        abs_path = os.path.abspath(os.path.join(abs_root, *parts))

        try:
            common = os.path.commonpath([abs_root, abs_path])
        except ValueError:
            raise Forbidden()

        if common != abs_root or abs_path == abs_root:
            raise Forbidden()

        if not os.path.isfile(abs_path):
            return request.not_found()

        with open(abs_path, 'rb') as img_file:
            data = img_file.read()

        content_type = 'image/jpeg' if variant == 'thumb' else (photo.mime_type or 'image/jpeg')
        headers = [
            ('Content-Type', content_type),
            ('Content-Length', len(data)),
            ('Cache-Control', 'private, max-age=3600'),
        ]
        return request.make_response(data, headers=headers)
