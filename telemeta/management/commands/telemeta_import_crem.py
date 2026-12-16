import datetime
import os
import subprocess
import xml.etree.ElementTree as ET

from django.conf import settings
from django.core.management.base import BaseCommand

from telemeta.models import (
    Location,
    MediaCollection,
    MediaCorpus,
    MediaFonds,
    MediaItem,
    MediaItemMarker,
    MediaItemPerformance,
    Instrument,
)

DEFAULT_CREM_ITEMS = [
    {
        'code': 'CNRSMH_I_1968_012_008_08',
        'country': 'Guinea',
        'instrument': 'Idiophone & Sonnailles',
        'markers': [
            (1.5, 'Choeur d\'homme — Entrée', 'Appel vocal masculin accompagné de sonnailles (Guinée, 1951).'),
            (18.0, 'Séquence rythmique idiophone', 'Ostinato percussif et réponses chorales.'),
        ],
    },
    {
        'code': 'CNRSMH_I_1964_013_001_09',
        'country': 'Hungary',
        'instrument': 'Traditional Voice',
        'markers': [
            (2.0, 'Solo vocal masculin', 'Exposition mélodique solo (collecte Csenki & Vig, Hongrie, 1958).'),
            (24.0, 'Entrée du choeur', 'Réponse chorale traditionnelle.'),
        ],
    },
    {
        'code': 'CNRSMH_E_1932_006_008_001_01',
        'country': 'Japan',
        'instrument': 'Shamisen & Voice (Nagauta)',
        'markers': [
            (3.0, 'Urashima — Nagauta intro', 'Introduction shamisen et chant nagauta (édition Parlophon, 1925).'),
            (42.0, 'Développement vocal', 'Section narrative principale.'),
        ],
    },
    {
        'code': 'CNRSMH_E_1932_006_008_001_02',
        'country': 'Japan',
        'instrument': 'Shamisen & Voice (Hauta)',
        'markers': [
            (2.5, 'Umenimo haru — Hauta', 'Chant lyrique court ha-uta avec accompagnement shamisen (1925).'),
            (38.0, 'Cadence finale', 'Phrase mélodique conclusive.'),
        ],
    },
]

USER_AGENT = 'TelemetaArchiveBot/2.0 (https://github.com/HHDC-PARIS/Telemeta)'


def _curl_bytes(url):
    return subprocess.check_output(
        ['curl', '-4', '-sSL', '--max-time', '40', '-A', USER_AGENT, url],
        timeout=45,
    )


def _parse_oai_dc(pid):
    oai_url = (
        'https://archives.crem-cnrs.fr/oai/'
        f'?verb=GetRecord&metadataPrefix=oai_dc&identifier=oai:archives.crem-cnrs.fr:items:{pid}'
    )
    xml_bytes = _curl_bytes(oai_url)
    root = ET.fromstring(xml_bytes)
    ns = {'dc': 'http://purl.org/dc/elements/1.1/'}

    def first(tag):
        el = root.find(f'.//dc:{tag}', ns)
        return el.text.strip() if el is not None and el.text else ''

    all_cov = [e.text.strip() for e in root.findall('.//dc:coverage', ns) if e.text and e.text.strip()]
    all_desc = [e.text.strip() for e in root.findall('.//dc:description', ns) if e.text and e.text.strip()]
    raw_date = first('date')
    year = None
    if len(raw_date) >= 4 and raw_date[:4].isdigit():
        year = int(raw_date[:4])

    return {
        'title': first('title') or pid,
        'creator': first('creator') or 'CREM-CNRS',
        'year': year,
        'coverage': ', '.join(all_cov),
        'description': ' '.join(all_desc),
        'source_url': f'https://archives.crem-cnrs.fr/archives/items/{pid}/',
    }


class Command(BaseCommand):
    help = 'Import public-access ethnomusicology recordings and OAI-PMH metadata from https://archives.crem-cnrs.fr/'

    def handle(self, *args, **options):
        media_dir = os.path.join(settings.MEDIA_ROOT, 'items', 'crem')
        os.makedirs(media_dir, exist_ok=True)

        col, _ = MediaCollection.objects.get_or_create(
            code='CNRSMH_CREM_PUBLIC_COL',
            defaults={
                'title': 'CREM-CNRS — Musée de l\'Homme (Public Sound Archives)',
                'creator': 'Centre de Recherche en Ethnomusicologie (CREM-CNRS)',
                'collector': 'CNRS — Musée de l\'Homme',
                'description': (
                    'Authentic public-access field and historical recordings harvested via OAI-PMH 2.0 '
                    'from the CNRS — Musée de l\'Homme Sound Archives (https://archives.crem-cnrs.fr/).'
                ),
                'year_published': 1958,
                'public_access': 'full',
            },
        )

        # Link to existing Corpus if present
        corpus = MediaCorpus.objects.filter(code='CNRSMH_CORPUS_DEMO').first()
        if corpus:
            corpus.children.add(col)

        from telemeta.models import LocationRelation, LocationType
        country_type, _ = LocationType.objects.get_or_create(code='country', defaults={'name': 'Country'})
        continent_type, _ = LocationType.objects.get_or_create(code='continent', defaults={'name': 'Continent'})
        continent_map = {'Guinea': 'Africa', 'Hungary': 'Europe', 'Japan': 'Asia'}

        imported = 0
        for spec in DEFAULT_CREM_ITEMS:
            pid = spec['code']
            self.stdout.write(f'Fetching CREM-CNRS OAI-PMH & audio for {pid}...')
            meta = _parse_oai_dc(pid)

            rel_path = f'items/crem/{pid}.mp3'
            abs_path = os.path.join(settings.MEDIA_ROOT, rel_path)
            if not os.path.exists(abs_path) or os.path.getsize(abs_path) < 10000:
                mp3_url = f'https://archives.crem-cnrs.fr/archives/items/download/{pid}.mp3'
                mp3_bytes = _curl_bytes(mp3_url)
                with open(abs_path, 'wb') as f:
                    f.write(mp3_bytes)

            loc, _ = Location.objects.get_or_create(
                name=spec['country'],
                defaults={'type': Location.COUNTRY, 'complete_type': country_type},
            )
            cont_name = continent_map.get(spec['country'])
            if cont_name:
                cont, _ = Location.objects.get_or_create(
                    name=cont_name,
                    defaults={'type': Location.CONTINENT, 'complete_type': continent_type},
                )
                LocationRelation.objects.get_or_create(location=loc, ancestor_location=cont)
            inst, _ = Instrument.objects.get_or_create(name=spec['instrument'])

            rec_date = datetime.date(meta['year'], 1, 1) if meta['year'] else None
            comment_parts = [
                f"Source: CREM-CNRS — Musée de l'Homme ({meta['source_url']}).",
            ]
            if meta['coverage']:
                comment_parts.append(f"Geographic coverage: {meta['coverage']}.")
            if meta['description']:
                comment_parts.append(meta['description'])

            item, _ = MediaItem.objects.update_or_create(
                code=pid,
                defaults={
                    'collection': col,
                    'title': meta['title'],
                    'collector': meta['creator'],
                    'location': loc,
                    'recorded_from_date': rec_date,
                    'comment': ' '.join(comment_parts),
                    'public_access': 'full',
                    'mimetype': 'audio/mpeg',
                    'file': rel_path,
                },
            )

            MediaItemPerformance.objects.get_or_create(
                media_item=item,
                instrument=inst,
                defaults={'musicians': meta['creator']},
            )

            for idx, (t_sec, m_title, m_desc) in enumerate(spec['markers'], start=1):
                MediaItemMarker.objects.get_or_create(
                    item=item,
                    public_id=f'{pid}_M{idx}',
                    defaults={
                        'time': t_sec,
                        'title': m_title,
                        'description': m_desc,
                    },
                )

            imported += 1
            self.stdout.write(
                self.style.SUCCESS(
                    f'  Imported {pid}: "{meta["title"]}" ({os.path.getsize(abs_path)//1024} KB MP3)'
                )
            )

        self.stdout.write(self.style.SUCCESS(f'Done — imported {imported} CREM-CNRS public items.'))
