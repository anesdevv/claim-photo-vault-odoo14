import datetime
import io
import os

from PIL import Image, ImageDraw, ImageFont
from odoo.modules.module import get_module_resource

DEMO_IMAGES_DIR = get_module_resource('claim_photo_vault', 'data', 'demo_images') or ''


def load_demo_image_bytes(fname, title, subtitle, category_label, color_rgb):
    """Load realistic demo image from data/demo_images, falling back to Pillow card if missing."""
    img_path = os.path.join(DEMO_IMAGES_DIR, fname)
    if os.path.isfile(img_path):
        with open(img_path, 'rb') as f:
            return f.read()
    return make_inspection_jpeg(title, subtitle, category_label, color_rgb)


def make_inspection_jpeg(title, subtitle, category_label, color_rgb):
    """Generate a real labeled JPEG car inspection image using Pillow."""
    img = Image.new('RGB', (1024, 768), color=color_rgb)
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()

    # Outer border and header bar
    draw.rectangle([(24, 24), (1000, 744)], outline=(255, 255, 255), width=4)
    draw.rectangle([(28, 28), (996, 140)], fill=(20, 32, 56))

    # Stylized vehicle inspection zone box
    draw.rectangle([(120, 210), (904, 590)], fill=(242, 245, 249), outline=(30, 50, 80), width=4)
    draw.rectangle([(210, 300), (814, 510)], fill=(215, 224, 236), outline=(40, 70, 110), width=3)
    draw.ellipse([(250, 480), (350, 580)], fill=(45, 45, 50), outline=(255, 255, 255), width=3)
    draw.ellipse([(674, 480), (774, 580)], fill=(45, 45, 50), outline=(255, 255, 255), width=3)

    # Labels
    draw.text((52, 52), f'CLAIM PHOTO VAULT - {title}', fill=(255, 255, 255), font=font)
    draw.text((52, 86), subtitle, fill=(200, 220, 255), font=font)
    draw.text((250, 360), f'ZONE INSPECTEE : {category_label}', fill=(15, 30, 60), font=font)
    draw.text((250, 405), 'INSPECTION AUTOMOBILE LOCALE (ALGERIE)', fill=(70, 90, 120), font=font)
    draw.text((52, 690), 'Archive locale securisee SHA-256 - Odoo 14 PFE', fill=(255, 255, 255), font=font)

    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=90)
    return buf.getvalue()


def run_seed(env):
    Partner = env['res.partner']
    Vehicle = env['insurance.vehicle']
    Claim = env['insurance.claim']
    Category = env['claim.photo.category']
    Tag = env['claim.photo.tag']
    Photo = env['claim.photo']

    partners_data = [
        {'name': 'Karim Benali', 'phone': '+213 550 12 34 56', 'city': 'Tlemcen'},
        {'name': 'Yasmine Khelifi', 'phone': '+213 661 45 78 90', 'city': 'Alger'},
        {'name': 'Mohamed Amine Boudiaf', 'phone': '+213 770 23 45 67', 'city': 'Oran'},
        {'name': 'Nadia Mansouri', 'phone': '+213 552 89 01 23', 'city': 'Constantine'},
        {'name': 'Sofiane Zerrouki', 'phone': '+213 663 77 88 99', 'city': 'Blida'},
    ]
    partners = []
    for pdata in partners_data:
        partner = Partner.search([('name', '=', pdata['name'])], limit=1)
        if not partner:
            partner = Partner.create(pdata)
        partners.append(partner)

    vehicles_data = [
        ('14523-116-13', 'VF1RFD00112233441', 'Renault', 'Clio 4', 2016, partners[0]),
        ('09841-119-16', 'VF3LCYHZ002233442', 'Peugeot', '208', 2019, partners[1]),
        ('22310-115-31', 'WVWZZZ6RZ03344553', 'Volkswagen', 'Polo', 2015, partners[2]),
        ('31045-120-13', 'UU1B5220X04455664', 'Dacia', 'Sandero Stepway', 2020, partners[0]),
        ('18762-118-09', 'KL1TF48E905566775', 'Hyundai', 'i10 Grand', 2018, partners[3]),
        ('40112-121-25', 'ZFA31200006677886', 'Fiat', 'Tipo', 2021, partners[4]),
    ]
    vehicles = []
    for matricule, chassis, brand, model_name, year, partner in vehicles_data:
        veh = Vehicle.search([('matricule', '=', matricule)], limit=1)
        if not veh:
            veh = Vehicle.create({
                'matricule': matricule,
                'chassis_no': chassis,
                'brand': brand,
                'model': model_name,
                'year': year,
                'partner_id': partner.id,
            })
        vehicles.append(veh)

    cats = {c.code: c for c in Category.search([])}
    tags = {t.name: t for t in Tag.search([])}

    today = datetime.date.today()
    claims_spec = [
        {
            'vehicle': vehicles[0],
            'accident_date': today - datetime.timedelta(days=2),
            'driver_name': 'Karim Benali',
            'notes': 'Accrochage urbain léger à Tlemcen (dossier brouillon).',
            'target_state': 'draft',
            'photos': [
                ('AVANT', 'clio_avant.jpg', (44, 82, 130), ['Choc frontal']),
            ],
        },
        {
            'vehicle': vehicles[1],
            'accident_date': today - datetime.timedelta(days=5),
            'driver_name': 'Yasmine Khelifi',
            'notes': 'Choc parking à Alger Centre, en attente photo châssis.',
            'target_state': 'in_progress',
            'photos': [
                ('AVANT', 'p208_avant.jpg', (56, 102, 65), ['Rayure']),
                ('ARRIERE', 'p208_arriere.jpg', (86, 112, 65), ['Choc arrière']),
            ],
        },
        {
            'vehicle': vehicles[2],
            'accident_date': today - datetime.timedelta(days=10),
            'driver_name': 'Mohamed Amine Boudiaf',
            'notes': 'Sinistre complet vérifié par expert à Oran.',
            'target_state': 'expert_report_received',
            'photos': [
                ('AVANT', 'polo_avant.jpg', (120, 62, 54), ['Choc frontal', 'Pare-brise']),
                ('ARRIERE', 'polo_arriere.jpg', (130, 75, 65), []),
                ('CHASSIS', 'polo_chassis_vin.jpg', (60, 70, 90), ['Plaque VIN']),
                ('GAUCHE', 'polo_cote_gauche.jpg', (75, 95, 115), ['Rayure']),
                ('DOCS', 'polo_constat.jpg', (90, 90, 95), []),
            ],
        },
        {
            'vehicle': vehicles[3],
            'accident_date': today - datetime.timedelta(days=14),
            'driver_name': 'Karim Benali',
            'notes': 'Expertise reçue avec devis de réparation.',
            'target_state': 'expert_report_received',
            'photos': [
                ('AVANT', 'sandero_avant.jpg', (50, 95, 115), ['Choc frontal']),
                ('ARRIERE', 'sandero_arriere.jpg', (65, 105, 125), ['Choc arrière']),
                ('CHASSIS', 'sandero_chassis.jpg', (45, 65, 85), ['Plaque VIN']),
                ('DROITE', 'sandero_cote_droit.jpg', (80, 110, 95), []),
                ('DEVIS', 'sandero_devis.jpg', (100, 85, 60), []),
            ],
        },
    ]

    for spec in claims_spec:
        veh = spec['vehicle']
        claim = Claim.search([('vehicle_id', '=', veh.id)], limit=1)
        if not claim:
            claim = Claim.create({
                'vehicle_id': veh.id,
                'accident_date': spec['accident_date'],
                'driver_name': spec['driver_name'],
                'notes': spec['notes'],
            })

        for cat_code, fname, color, tag_names in spec['photos']:
            cat = cats[cat_code]
            tag_ids = [tags[tn].id for tn in tag_names if tn in tags]
            raw_bytes = load_demo_image_bytes(
                fname,
                claim.name,
                f'{veh.matricule} | {veh.brand} {veh.model} | {veh.partner_id.name}',
                cat.name,
                color,
            )
            Photo.store_and_create_photo(claim, cat, raw_bytes, fname, tag_ids=tag_ids)

        if spec['target_state'] == 'in_progress' and claim.state == 'draft':
            claim.action_set_in_progress()
        elif spec['target_state'] == 'expert_report_received':
            if claim.state == 'draft':
                claim.action_set_in_progress()
            if claim.state == 'in_progress':
                claim.action_set_expert_received()

    env.cr.commit()
    print(
        f"SEED_OK: partners={Partner.search_count([('phone', 'like', '+213%')])}, "
        f"vehicles={Vehicle.search_count([])}, claims={Claim.search_count([])}, "
        f"photos={Photo.search_count([])}"
    )


run_seed(env)
