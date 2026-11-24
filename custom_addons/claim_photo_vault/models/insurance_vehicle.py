from odoo import api, fields, models


class InsuranceVehicle(models.Model):
    _name = 'insurance.vehicle'
    _description = 'Véhicule Assuré'
    _rec_name = 'matricule'
    _order = 'id desc'

    matricule = fields.Char(string='Matricule', required=True, index=True)
    chassis_no = fields.Char(string='N° de Châssis (VIN)', required=True)
    brand = fields.Char(string='Marque', required=True)
    model = fields.Char(string='Modèle', required=True)
    year = fields.Integer(string='Année')
    partner_id = fields.Many2one(
        'res.partner',
        string='Propriétaire',
        required=True,
        ondelete='restrict',
    )
    claim_ids = fields.One2many(
        'insurance.claim',
        'vehicle_id',
        string='Sinistres',
    )
    claim_count = fields.Integer(
        string='Sinistres',
        compute='_compute_claim_count',
    )
    fuzzy_query = fields.Char(
        string='Recherche floue (Matricule / Propriétaire)',
        store=False,
        search='_search_fuzzy_query',
    )

    _sql_constraints = [
        (
            'matricule_uniq',
            'unique(matricule)',
            'Ce numéro de matricule existe déjà.',
        ),
        (
            'chassis_no_uniq',
            'unique(chassis_no)',
            'Ce numéro de châssis existe déjà.',
        ),
    ]

    @api.depends('claim_ids')
    def _compute_claim_count(self):
        for rec in self:
            rec.claim_count = len(rec.claim_ids)

    @api.model
    def _fuzzy_match_ids(self, term, limit=50):
        """Return vehicle IDs ranked by pg_trgm similarity on matricule and owner name."""
        clean = (term or '').strip()
        if not clean:
            return []
        like_term = f'%{clean}%'
        self.env.cr.execute(
            """
            SELECT v.id
            FROM insurance_vehicle v
            JOIN res_partner p ON p.id = v.partner_id
            WHERE (v.matricule %% %s OR p.name %% %s OR v.matricule ILIKE %s OR p.name ILIKE %s)
            ORDER BY GREATEST(similarity(v.matricule, %s), similarity(p.name, %s)) DESC, v.id DESC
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
        """Public helper returning vehicles matching fuzzy pg_trgm search."""
        ids = self._fuzzy_match_ids(query_text, limit=limit)
        if not ids:
            return self.browse()
        records = self.browse(ids)
        order_map = {rec_id: idx for idx, rec_id in enumerate(ids)}
        return records.sorted(key=lambda r: order_map.get(r.id, 999999))

    @api.model
    def _name_search(self, name='', args=None, operator='ilike', limit=100, name_get_uid=None):
        res = super()._name_search(
            name=name,
            args=args,
            operator=operator,
            limit=limit,
            name_get_uid=name_get_uid,
        )
        if not res and name and operator in ('ilike', 'like', '=ilike', '=like'):
            fuzzy_ids = self._fuzzy_match_ids(name, limit=limit or 20)
            if fuzzy_ids:
                domain = list(args or []) + [('id', 'in', fuzzy_ids)]
                return self._search(domain, limit=limit, access_rights_uid=name_get_uid)
        return res

    def action_view_claims(self):
        self.ensure_one()
        return {
            'name': f'Sinistres - {self.matricule}',
            'type': 'ir.actions.act_window',
            'res_model': 'insurance.claim',
            'view_mode': 'tree,form',
            'domain': [('vehicle_id', '=', self.id)],
            'context': {'default_vehicle_id': self.id},
        }
