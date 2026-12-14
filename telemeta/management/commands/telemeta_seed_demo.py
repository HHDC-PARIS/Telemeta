# -*- coding: utf-8 -*-
"""Management command to seed a playable Telemeta 2.0 demo sound archive."""

import datetime
import math
import os
import struct
import wave

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from telemeta.models import (
    Instrument,
    Location,
    LocationRelation,
    LocationType,
    MediaCollection,
    MediaCorpus,
    MediaFonds,
    MediaItem,
    MediaItemMarker,
    MediaItemPerformance,
)


def _synthesize_wav(filepath, notes_hz, duration_sec=8.0, sample_rate=22050):
    """Generate a pleasant plucked-harmonic .wav recording with expressive dynamics."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    n_samples = int(duration_sec * sample_rate)
    note_dur = duration_sec / max(1, len(notes_hz))

    with wave.open(filepath, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)

        frames = bytearray()
        for i in range(n_samples):
            t = i / sample_rate
            note_idx = min(len(notes_hz) - 1, int(t / note_dur))
            local_t = t - note_idx * note_dur
            freq = notes_hz[note_idx]

            # Plucked acoustic envelope + warm harmonics
            env = math.exp(-3.2 * local_t) * min(1.0, local_t * 60.0)
            drone = 0.14 * math.sin(2.0 * math.pi * (notes_hz[0] / 2.0) * t)
            melody = (
                0.55 * math.sin(2.0 * math.pi * freq * t)
                + 0.25 * math.sin(2.0 * math.pi * (freq * 2.0) * t)
                + 0.12 * math.sin(2.0 * math.pi * (freq * 3.0) * t)
            ) * env
            sample = max(-0.95, min(0.95, melody + drone))
            frames.extend(struct.pack('<h', int(sample * 32767)))
        wf.writeframes(bytes(frames))


class Command(BaseCommand):
    help = 'Seed Telemeta with realistic demo collections, items, markers, and playable WAV files.'

    def handle(self, *args, **options):
        User = get_user_model()
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={'email': 'admin@telemeta.local', 'is_staff': True, 'is_superuser': True},
        )
        if created:
            admin_user.set_password('telemeta-demo')
            admin_user.save()

        # Locations
        type_continent, _ = LocationType.objects.get_or_create(code='CONTINENT', defaults={'name': 'Continent'})
        type_country, _ = LocationType.objects.get_or_create(code='COUNTRY', defaults={'name': 'Country'})

        europe, _ = Location.objects.get_or_create(name='Europe', defaults={'type': Location.CONTINENT, 'complete_type': type_continent})
        africa, _ = Location.objects.get_or_create(name='West Africa', defaults={'type': Location.CONTINENT, 'complete_type': type_continent})
        asia, _ = Location.objects.get_or_create(name='East Asia', defaults={'type': Location.CONTINENT, 'complete_type': type_continent})

        france, _ = Location.objects.get_or_create(name='France', defaults={'type': Location.COUNTRY, 'complete_type': type_country})
        mali, _ = Location.objects.get_or_create(name='Mali', defaults={'type': Location.COUNTRY, 'complete_type': type_country})
        japan, _ = Location.objects.get_or_create(name='Japan', defaults={'type': Location.COUNTRY, 'complete_type': type_country})

        LocationRelation.objects.get_or_create(location=france, ancestor_location=europe)
        LocationRelation.objects.get_or_create(location=mali, ancestor_location=africa)
        LocationRelation.objects.get_or_create(location=japan, ancestor_location=asia)

        # Instruments
        kora, _ = Instrument.objects.get_or_create(name='Kora')
        koto, _ = Instrument.objects.get_or_create(name='Koto')
        biniou, _ = Instrument.objects.get_or_create(name='Biniou & Bombarde')

        # Collections
        col_mali, _ = MediaCollection.objects.get_or_create(
            code='CNRSMH_DEMO_MALI_01',
            defaults={
                'title': 'Mandé Kora Traditions of Bamako',
                'creator': 'CREM / CNRS',
                'collector': 'Dr. A. Diallo',
                'year_published': 1974,
                'public_access': 'full',
                'description': 'Field recordings of 21-string kora repertoires and griot praise songs captured along the Niger River.',
            },
        )
        col_japan, _ = MediaCollection.objects.get_or_create(
            code='CNRSMH_DEMO_JP_02',
            defaults={
                'title': 'Kyoto Temple & Koto Chamber Recordings',
                'creator': 'HHDC Paris Archive',
                'collector': 'Prof. K. Takahashi',
                'year_published': 1982,
                'public_access': 'full',
                'description': 'Acoustic documentation of classical Hirajoshi pentatonic koto pieces and evening temple bells.',
            },
        )
        col_france, _ = MediaCollection.objects.get_or_create(
            code='CNRSMH_DEMO_FR_03',
            defaults={
                'title': 'Breton Fest-Noz & Modal Airs',
                'creator': 'Ethnomusicology Lab Paris',
                'collector': 'M. Le Gall',
                'year_published': 1968,
                'public_access': 'full',
                'description': 'Traditional Breton dance melodies and slow gwerz ballads recorded in Finistère.',
            },
        )

        demo_items = [
            {
                'code': 'DEMO_MALI_001',
                'title': 'Duga — Kora Improvisation in F Major',
                'collection': col_mali,
                'location': mali,
                'collector': 'Dr. A. Diallo',
                'date': datetime.date(1974, 5, 12),
                'comment': 'Solo kora performance opening with a cascading rhythmic ostinato.',
                'instrument': kora,
                'musicians': 'T. Kouyaté',
                'notes': [349.23, 392.00, 440.00, 523.25, 440.00, 392.00, 349.23, 293.66],
                'markers': [
                    (0.5, 'Opening Kumbengo', 'Primary rhythmic ostinato established on bass strings.'),
                    (3.8, 'Birimintingo Run', 'Rapid descending melodic flourish.'),
                    (6.4, 'Cadential Resolution', 'Return to tonic drone.'),
                ],
            },
            {
                'code': 'DEMO_MALI_002',
                'title': 'Evening Griot Recitation at Segou',
                'collection': col_mali,
                'location': mali,
                'collector': 'Dr. A. Diallo',
                'date': datetime.date(1974, 5, 19),
                'comment': 'Contemplative plucked accompaniment in pentatonic tuning.',
                'instrument': kora,
                'musicians': 'S. Cissoko',
                'notes': [293.66, 329.63, 392.00, 440.00, 523.25, 440.00, 392.00, 329.63],
                'markers': [
                    (1.0, 'Invocation Phrase', 'Introductory arpeggio.'),
                    (4.5, 'Mid-section Variation', 'Shift to upper register.'),
                ],
            },
            {
                'code': 'DEMO_JP_001',
                'title': 'Sakura Variations — Hirajoshi Tuning',
                'collection': col_japan,
                'location': japan,
                'collector': 'Prof. K. Takahashi',
                'date': datetime.date(1982, 10, 4),
                'comment': 'Recorded in a wooden chamber using stereo ribbon microphones.',
                'instrument': koto,
                'musicians': 'H. Sato',
                'notes': [293.66, 329.63, 349.23, 440.00, 466.16, 440.00, 349.23, 293.66],
                'markers': [
                    (0.8, 'Theme Statement', 'Hirajoshi scale motif.'),
                    (4.2, 'Upper Octave Echo', 'Delicate plucked variation.'),
                ],
            },
            {
                'code': 'DEMO_FR_001',
                'title': 'Gavotte des Montagnes — Finistère Field Tape',
                'collection': col_france,
                'location': france,
                'collector': 'M. Le Gall',
                'date': datetime.date(1968, 7, 21),
                'comment': 'Dorian modal dance tune recorded outdoors during a summer gathering.',
                'instrument': biniou,
                'musicians': 'Y. Morvan & P. Kervern',
                'notes': [293.66, 329.63, 349.23, 392.00, 440.00, 392.00, 349.23, 293.66],
                'markers': [
                    (1.2, 'Tamm Kreiz Transition', 'Shift in rhythmic phrasing.'),
                    (5.0, 'Final Reprise', 'Full ensemble cadence.'),
                ],
            },
        ]

        for spec in demo_items:
            rel_path = os.path.join('items', 'demo', f"{spec['code']}.wav")
            abs_path = os.path.join(settings.MEDIA_ROOT, rel_path)
            _synthesize_wav(abs_path, spec['notes'], duration_sec=8.0)

            item, _ = MediaItem.objects.update_or_create(
                code=spec['code'],
                defaults={
                    'title': spec['title'],
                    'collection': spec['collection'],
                    'location': spec['location'],
                    'collector': spec['collector'],
                    'recorded_from_date': spec['date'],
                    'public_access': 'full',
                    'comment': spec['comment'],
                    'file': rel_path,
                    'mimetype': 'audio/wav',
                },
            )
            MediaItemPerformance.objects.get_or_create(
                media_item=item,
                instrument=spec['instrument'],
                defaults={'musicians': spec['musicians']},
            )
            for idx, (sec, title, desc) in enumerate(spec['markers'], start=1):
                MediaItemMarker.objects.update_or_create(
                    public_id=f"{spec['code']}_M{idx}",
                    defaults={
                        'item': item,
                        'author': admin_user,
                        'time': sec,
                        'title': title,
                        'description': desc,
                    },
                )

        corpus, _ = MediaCorpus.objects.get_or_create(
            code='CNRSMH_CORPUS_DEMO',
            defaults={
                'title': 'World Traditional Music Fieldwork Corpus',
                'descriptions': 'Comparative ethnomusicology corpus spanning West African kora, Japanese koto, and Breton modal traditions.',
                'public_access': 'full',
            },
        )
        corpus.children.set([col_mali, col_japan, col_france])

        fonds, _ = MediaFonds.objects.get_or_create(
            code='CNRSMH_FONDS_DEMO',
            defaults={
                'title': 'HHDC Paris — Sound Archives Fonds',
                'descriptions': 'Top-level archival fonds grouping comparative ethnomusicology corpora and field collections.',
                'public_access': 'full',
            },
        )
        fonds.children.set([corpus])

        self.stdout.write(self.style.SUCCESS(
            f'Seeded {MediaFonds.objects.count()} fonds, {MediaCorpus.objects.count()} corpus, '
            f'{MediaCollection.objects.count()} collections, and {MediaItem.objects.count()} playable items.'
        ))
