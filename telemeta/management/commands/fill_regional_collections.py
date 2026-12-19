# -*- coding: utf-8 -*-
"""Fill the 'Americas' and 'European & Mediterranean' CREM collections with
open-licence field recordings from Wikimedia Commons (reproducible seed)."""

import datetime
import os
import time
import urllib.parse
import urllib.request

import soundfile as sf
from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand

from telemeta.models import Location, MediaCollection, MediaItem

UA = 'TelemetaBot/2.0 (research archive; admin@example.org)'

# (code, Commons file name, title, country, (lat, lon), year, licence, collection code)
RECORDINGS = [
    ('COMMONS_AM_THOMPSON', 'Dance Song of the Thompson River Indians.ogg', 'Dance Song of the Thompson River Indians',
     'Canada', (50.7, -121.3), 1915, 'Public domain', 'CNRSMH_CREM_AMERICAS'),
    ('COMMONS_AM_HOPI', 'Eagle Song of the Hopi Indians of AZ.ogg', 'Eagle Song of the Hopi Indians (Arizona)',
     'United States', (35.8, -110.6), 1920, 'Public domain', 'CNRSMH_CREM_AMERICAS'),
    ('COMMONS_AM_OMAHA', "Hon'hewachi Song - loc.afc.afcomaha.2031009c.ogg", "Hon'hewachi Song (Omaha, Library of Congress)",
     'United States', (41.8, -96.5), 1896, 'Public domain', 'CNRSMH_CREM_AMERICAS'),
    ('COMMONS_AM_QUECHUA1', 'Copla de Santa Veracruz en quechua.wav', 'Copla de Santa Veracruz en quechua (Cochabamba)',
     'Bolivia', (-17.4, -66.2), 2018, 'CC BY-SA 4.0', 'CNRSMH_CREM_AMERICAS'),
    ('COMMONS_AM_QUECHUA2', 'Coplas en quechua de Chaco Vinto.wav', 'Coplas en quechua de Chaco Vinto (Cochabamba)',
     'Bolivia', (-17.4, -66.2), 2018, 'CC BY-SA 4.0', 'CNRSMH_CREM_AMERICAS'),
    ('COMMONS_EU_CALAMATIANO', 'Calamatiano (1924).ogg', 'Kalamatianos (1924 historic recording)',
     'Greece', (37.0, 22.1), 1924, 'Public domain', 'CNRSMH_CREM_EUROPE_FOLK'),
    ('COMMONS_EU_FEVGO', 'Fevgo Kori.ogg', 'Fevgo Kori (Greek traditional song)',
     'Greece', (39.0, 22.0), 1930, 'Public domain', 'CNRSMH_CREM_EUROPE_FOLK'),
    ('COMMONS_EU_COLIND', 'Colind de casa (25.12.2017).ogg', 'Colind de casa (Romanian winter carol)',
     'Romania', (45.9, 25.0), 2017, 'CC BY-SA 4.0', 'CNRSMH_CREM_EUROPE_FOLK'),
    ('COMMONS_EU_VESNA', 'Vesna-Krasna.ogg', 'Vesna-Krasna (Ukrainian spring song)',
     'Ukraine', (49.0, 31.4), 2010, 'CC BY 4.0', 'CNRSMH_CREM_EUROPE_FOLK'),
    ('COMMONS_EU_MINKA', 'Schoene Minka RK01.ogg', 'Schoene Minka (German folk song)',
     'Germany', (51.0, 10.4), 2015, 'CC BY-SA 4.0', 'CNRSMH_CREM_EUROPE_FOLK'),
    ('COMMONS_EG_MEZMUM', 'Art-song Maqam Mezmum (1931).ogg', 'Art-song Maqam Mezmum (1931 Cairo Congress era)',
     'Egypt', (30.0, 31.2), 1931, 'Public domain', 'CNRSMH_CREM_EGYPT'),
    ('COMMONS_EG_RAST', 'Maqam Rast.oga', 'Maqam Rast — Classical Arabic Modal Study',
     'Egypt', (30.0, 31.2), 2012, 'CC BY-SA 3.0', 'CNRSMH_CREM_EGYPT'),
    ('COMMONS_EG_HIJAZ', 'Maqam Hijaz Kar Kurd.oga', 'Maqam Hijaz Kar Kurd — Modal Scale & Cadence',
     'Egypt', (30.0, 31.2), 2012, 'CC BY-SA 3.0', 'CNRSMH_CREM_EGYPT'),
]


class Command(BaseCommand):
    help = 'Download open-licence regional recordings into the empty Americas / European collections.'

    def handle(self, *args, **opts):
        ref = Location.objects.filter(name='Japan').first() or Location.objects.first()
        out_dir = os.path.join(settings.MEDIA_ROOT, 'items', 'commons')
        os.makedirs(out_dir, exist_ok=True)
        for code, fname, title, country, (lat, lon), year, lic, ccode in RECORDINGS:
            if MediaItem.objects.filter(code=code).exists():
                continue
            col = MediaCollection.objects.filter(code=ccode).first()
            if col is None:
                self.stderr.write(f'missing collection {ccode}')
                continue
            ext = os.path.splitext(fname)[1].lower()
            dest = os.path.join(out_dir, code + ext)
            if not os.path.exists(dest):
                url = 'https://commons.wikimedia.org/wiki/Special:FilePath/' + urllib.parse.quote(fname.replace(' ', '_'))
                try:
                    data = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=90).read()
                except Exception as exc:  # network/rate limit
                    self.stderr.write(f'{code}: download failed ({exc})')
                    continue
                with open(dest, 'wb') as fh:
                    fh.write(data)
                time.sleep(2)
            try:
                seconds = int(sf.info(dest).duration)
            except Exception:
                seconds = 0
            loc = Location.objects.filter(name=country).first()
            if loc is None:
                loc = Location.objects.create(name=country, type=ref.type, complete_type=ref.complete_type,
                                              is_authoritative=ref.is_authoritative, latitude=lat, longitude=lon)
            item = MediaItem(
                code=code, title=title, collection=col, location=loc,
                collector='Wikimedia Commons (%s)' % lic,
                recorded_from_date=datetime.date(year, 1, 1), public_access='full',
                comment='Open-licence recording from Wikimedia Commons (File:%s, %s).' % (fname, lic),
                approx_duration=datetime.timedelta(seconds=seconds),
                mimetype={'.ogg': 'audio/ogg', '.wav': 'audio/wav', '.mp3': 'audio/mpeg'}.get(ext, 'audio/ogg'),
            )
            with open(dest, 'rb') as fh:
                item.file.save('items/commons/%s%s' % (code, ext), File(fh), save=False)
            item.file.name = 'items/commons/%s%s' % (code, ext)
            item.save()
            self.stdout.write(f'added {code} ({seconds}s)')
