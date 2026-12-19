# -*- coding: utf-8 -*-
"""Seed super-admin profile for Sidy Ahmed Seye (Sidy Seye), full CV/resume,
academic platform citations, personal library entries, community posts/messages,
and Hornbostel–Sachs instrument taxonomy entries (idempotent)."""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from telemeta.models import (
    DirectMessage,
    FieldNote,
    Instrument,
    MediaItem,
    ResearcherProfile,
    ResearchPost,
    ResearchWorkspace,
    SavedRecording,
    WorkspaceTask,
)

SIDY_BIO = (
    "Sidy Ahmed Seye (known as Sidy Seye) is a French HipHopologist (HipHopologue), "
    "archivist, educator, and cultural entrepreneur based in Paris. Active in Hip Hop culture "
    "since the 1980s — initially through dance (breaking & standing styles) and later as a pioneer "
    "of street marketing and independent rap artist/label promotion with Agence 360 — he founded "
    "the HipHopedia archival project in 2005 to collect, digitize, and safeguard Hip Hop culture "
    "in all its forms for academic Hip Hop Studies.\n\n"
    "In September 2019, he founded and directed the Hip Hop Dance Center (HHDC-PARIS), one of "
    "the first dedicated Hip Hop schools in France uniting Breaking, Deejaying, and Knowledge "
    "alongside a year-round study and research program for university students and doctoral "
    "candidates. Affiliated with INALCO Paris (Department of Linguistics), his research spans "
    "ethnography, urban and cultural anthropology, linguistics, migration, and Afro-Latin rhythmic "
    "bridges (Groove Theory)."
)

SIDY_RESUME = """## Leadership & Archival Direction
- Founder & Director — Hip Hop Dance Center (HHDC-PARIS), Paris (Sept 2019 – Present): Launched one of the first institutions in France formally teaching three core elements of Hip Hop culture — Breaking, Deejaying, and Knowledge — 7 days a week across multiple studios (5 dance studios, 4 music studios, Technics MK2 / Vestax / Traktor & Serato setup), integrated with a continuous study and research program dedicated to university students and doctoral researchers.
- Creator & Archivist — HipHopedia Project (2005 – Present): Initiated the HipHopedia archival database to collect, digitize, preserve, and study Hip Hop culture in all its historical, geographical, and stylistic appropriations within Hip Hop Studies (catalogue documented at 289,700+ audio titles and 2,000+ instrumentals).
- Founder / Street Marketing Pioneer — Agence 360 (Paris): Pioneered street marketing strategies and grassroots promotion for independent rap artists and independent record labels in France.
- Hip Hop Practitioner, Choreographer & Educator (1980s – Present): Involved in Hip Hop since the 1980s beginning with dance; led training workshops and foundational transmission in standing Hip Hop styles (popping, locking, breaking) and Hip Hop history across France alongside fellow French pioneers.

## Academic Affiliation & Research Methodology
- Student & Researcher — INALCO (National Institute for Oriental Languages and Civilizations), Paris — Department of Linguistics: Academic profile documented on ResearchGate.
- Research Domains & Expertise (ResearchGate): Social and Cultural Anthropology, Ethnography, Culture, Sociology, Ethnicity, Cultural Sociology, Urban Anthropology, International Migration, Political Sociology, Research Methodology.
- Project Lead — Telemeta 2.0 / HHDC-PARIS Sound Archive: Spearheading modernization of the open-source ethnomusicological web audio platform for archival preservation, microtonal & rhythmic MIR analysis, and interdisciplinary sound research.

## Conferences, Lectures & Public Scholarship
- Speaker — International Colloquium « Pédagogie hip-hop / Hip-Hop Based Education », Université Paris Nanterre (EA 4414 HAR) & University of Arizona (College of Humanities), March 29–30, 2018: Presented « Projets Hip-Hop français : regards croisés sur la culture » with Aurel Fleureux (Calenda / OpenEdition, DOI: 10.58079/zql).
- Featured Guest — P The Builder Podcast #15, « Transmettre le mouvement Hip Hop », June 4, 2021 (1h28m26s): In-depth archival interview detailing his trajectory from 1980s dance and Agence 360 to HipHopedia and HHDC-PARIS.
- Lecturer & Workshop Host — Vinyl District, Mercato Bolivar & Mercato Beaubourg, Paris (Nov – Dec 2026): Talk #3 « Groove Theory: "Latin vs Afro, histoire de rythmes" » (exploring rhythmic bridges between Latin and African musics, jazz to R&B); Workshop #5 « Musixology: Coffee Cocktails & Vinyl DJ Set » (with Maestro T); Workshop #6 « Du bon son pour la maison: Les appareils hi-fi » (small-group hi-fi listening session); Opening & vinyl DJ sets (hip-hop, Afro-Cuban, Latin, reggae).

## Core Competencies & Archival Systems
- HipHopology (HipHopologie) & Hip Hop Studies curriculum design and public transmission.
- Long-term audio & vinyl archival curation, digitization workflows, and hi-fi playback calibration.
- Open-source digital humanities & MIR metadata standards (Dublin Core, OAI-PMH, ELAN annotations).
- Cross-cultural rhythmic analysis: West African, Afro-Cuban, Latin, Jazz, Funk, Soul, and Hip Hop lineages."""

SIDY_LINKS = """ResearchGate — INALCO Paris (Department of Linguistics) | https://www.researchgate.net/profile/Sidy-Seye
Calenda / OpenEdition — Colloque Pédagogie hip-hop (Paris Nanterre, 2018, DOI 10.58079/zql) | https://calenda.org/435342
Not Only Hip Hop — Hip Hop Dance Center Paris Feature (2019) | https://www.notonlyhiphop.com/danse/hip-hop-dance-center-lune-des-rares-ecoles-hip-hop-sur-paris.html
P The Builder Podcast #15 — Transmettre le mouvement Hip Hop (2021) | https://www.listennotes.com/fr/podcasts/p-the-builder/transmettre-le-mouvement-hip-3F6y-cC5tgj/
Vinyl District / Shotgun — Groove Theory Talks & Workshops, Paris (2026) | https://shotgun.live/fr/events/vinyl-district-dj-set-talks-workshops-vinyl-market
Mercato Paris — Events & Vinyl District Archive (2026) | https://mercato.paris/pages/nos-evenements
GitHub — HHDC-PARIS | https://github.com/HHDC-PARIS
Instagram — Hip Hop Dance Center Paris (@hiphopdance_ctr) | https://www.instagram.com/hiphopdance_ctr/"""

TAXONOMY_INSTRUMENTS = [
    # 1 Idiophones (11 Struck, 12 Plucked, 13 Friction & rattles)
    ('Balafon', 'West African gourd-resonated wooden xylophone (Hornbostel-Sachs 111.212).'),
    ('Steel Gong (Ageng)', 'Suspended bronze knobbed gong used in Javanese and Balinese gamelan.'),
    ('Mbira (Sanza)', 'Plucked lamellophone idiophone of Southern and Central Africa (HS 122.1).'),
    ("Jew's Harp (Guimbarde)", 'Plucked idiophone using the mouth cavity as a resonator (HS 121.2).'),
    ('Maraca', 'Handheld vessel rattle idiophone common across Afro-Latin and Indigenous musics.'),
    ('Shekere (Rattle)', 'West African dried gourd rattle beaded with seeds or shells.'),
    # 2 Membranophones (21 Struck, 22 Friction, 23 Singing)
    ('Djembe', 'Goblet-shaped hand drum carved from hardwood and laced with goatskin.'),
    ('Tabla', 'Pair of tuned North Indian classical hand drums (dayan and bayan).'),
    ('Darbuka', 'Goblet drum central to Arabic, Maghrebi, and Turkish rhythmic traditions.'),
    ('Daf', 'Large frame drum with metal rings used in Persian and Kurdish music.'),
    ('Cuica (Friction Drum)', 'Friction drum prominent in Afro-Brazilian samba ensembles (HS 23).'),
    ('Mirliton (Kazoo)', 'Singing membrane idiophone/membranophone modifying vocal timbre (HS 24).'),
    # 3 Chordophones (31 Zithers, 32 Lutes, 33 Harps & bowed)
    ('Cimbalom', 'Concert hammered dulcimer / box zither of Central and Eastern Europe.'),
    ('Qanun', 'Plucked trapezoidal box zither central to Arabic and Turkish maqam.'),
    ('Guqin', 'Seven-string Chinese plucked zither with millenary literati repertory.'),
    ('Charango', 'Small ten-string Andean lute traditionally backed with an armadillo or wood shell.'),
    ('Setar', 'Four-string Persian long-necked plucked lute used in radif repertoire.'),
    ('Erhu', 'Two-string Chinese bowed spike fiddle.'),
    ('Rebab', 'Bowed spike lute used in Arab, North African, and Indonesian gamelan traditions.'),
    ('Kemenche', 'Three-string bowed lute of Anatolian and Black Sea traditions.'),
    # 4 Aerophones (41 Flutes, 42 Reed, 43 Trumpets & horns)
    ('Ney Flute', 'End-blown cane flute foundational to classical Arabic, Persian, and Turkish music.'),
    ('Shakuhachi', 'Japanese end-blown bamboo flute associated with honkyoku meditation music.'),
    ('Siku (Panpipe)', 'Andean double-row cane panpipe played in interlocking hocket style.'),
    ('Zurna', 'Double-reed conical woodwind used in Anatolian, Balkan, and Caucasian folk dances.'),
    ('Algaita', 'Double-reed wind instrument of West and Central African royal courts.'),
    ('Bagpipe (Biniou)', 'Breton mouth-blown bagpipe paired with the bombarde in fest-noz ensembles.'),
    ('Dungchen (Long Horn)', 'Tibetan telescopic metal trumpet used in monastic ritual chant.'),
    # 5 Electrophones (51 Electromechanical)
    ('Theremin', 'Early touchless electronic instrument controlled via radio-frequency antennas.'),
    ('Analog Synthesizer', 'Voltage-controlled electronic keyboard instrument shaping sound waves.'),
    ('Electric Guitar', 'Electromagnetic pickup string instrument central to modern urban musics.'),
]


class Command(BaseCommand):
    help = 'Seed super-admin profile for Sidy Ahmed Seye, full CV, library items, community content, and taxonomy instruments.'

    def handle(self, *args, **options):
        User = get_user_model()

        # 1. Super-admin user for Sidy Ahmed Seye
        sidy, created = User.objects.get_or_create(
            username='sidy_seye',
            defaults={
                'first_name': 'Sidy Ahmed',
                'last_name': 'Seye',
                'email': 'sidy.seye@hhdc-paris.org',
                'is_staff': True,
                'is_superuser': True,
            },
        )
        sidy.first_name = 'Sidy Ahmed'
        sidy.last_name = 'Seye'
        sidy.email = 'sidy.seye@hhdc-paris.org'
        sidy.is_staff = True
        sidy.is_superuser = True
        sidy.set_password('TelemetaSidy2026!')
        sidy.save()

        # 2. Sidy's complete ResearcherProfile
        prof, _ = ResearcherProfile.objects.get_or_create(user=sidy)
        prof.display_name = 'Sidy Ahmed Seye (Sidy Seye)'
        prof.academic_title = 'HipHopologist (HipHopologue) · Founder & Director, HHDC-PARIS'
        prof.institution = 'Hip Hop Dance Center (HHDC-PARIS) · INALCO Paris'
        prof.department = 'Department of Linguistics · HipHopedia Archival Project'
        prof.location = 'Paris, France'
        prof.website = 'https://github.com/HHDC-PARIS'
        prof.avatar_url = '/static/telemeta/images/avatars/sidy_seye.jpg'
        prof.research_regions = 'France (Paris), Senegal & West Africa, Transatlantic Afro-Diaspora, Americas'
        prof.research_topics = (
            'HipHopology (HipHopologie), Hip Hop Studies, Breaking & Deejaying, '
            'Archival Preservation (HipHopedia), Urban & Cultural Anthropology, '
            'Ethnography, Linguistics, Groove Theory (Afro-Latin Rhythms)'
        )
        prof.bio = SIDY_BIO
        prof.resume = SIDY_RESUME
        prof.academic_links = SIDY_LINKS
        prof.is_verified = True
        prof.save()
        self.stdout.write(f'Super-admin ready: sidy_seye (created={created})')

        # Ensure all other scholar profiles exist & link followers
        scholars = list(ResearcherProfile.objects.exclude(user=sidy))
        for sp in scholars:
            prof.following.add(sp)
            sp.following.add(prof)

        # 3. Populate ALL Hornbostel–Sachs instrument taxonomy groups
        inst_added = 0
        for name, notes in TAXONOMY_INSTRUMENTS:
            _, was_created = Instrument.objects.get_or_create(name=name, defaults={'notes': notes})
            if was_created:
                inst_added += 1
        self.stdout.write(f'Instruments added: {inst_added} (total={Instrument.objects.count()})')

        # 4. Seed Sidy's Saved Recordings (6 diverse recordings)
        wanted_codes = [
            'CNRSMH_E_1932_006_008_006_02',  # Bali Gamelan Anklung
            'CNRSMH_E_1932_006_063_001_01',  # Spain Flamenco
            'CNRSMH_E_1934_003_004_001',     # Damascus Muezzin
            'CNRSMH_I_1968_012_008_08',      # Guinea Idiophone & Sonnailles
            'COMMONS_AM_QUECHUA1',           # Bolivia Quechua
            'COMMONS_EG_MEZMUM',             # Egypt Maqam Mezmum 1931
        ]
        items_by_code = {it.code: it for it in MediaItem.objects.filter(code__in=wanted_codes)}
        fallback_items = list(MediaItem.objects.exclude(code__in=wanted_codes).order_by('id')[:6])
        chosen = [items_by_code[c] for c in wanted_codes if c in items_by_code]
        while len(chosen) < 6 and fallback_items:
            chosen.append(fallback_items.pop(0))

        saved_added = 0
        for it in chosen:
            _, was_created = SavedRecording.objects.get_or_create(user=sidy, item=it)
            if was_created:
                saved_added += 1
        self.stdout.write(f'Saved recordings added: {saved_added}')

        # 5. Seed Sidy's Field Notes & Transcription Logs
        note_specs = [
            (FieldNote.KIND_NOTE, 'Interlocking rhythmic cycles & breakbeat parallels', '00:42',
             'Compare the interlocking cyclical structure in this Balinese Gamelan Anklung excerpt '
             'with break-section phrasing in early Bronx DJing. Both rely on tension between a '
             'fixed metric anchor and rotating accent patterns that invite collective kinesthetic response.',
             chosen[0] if len(chosen) > 0 else None),
            (FieldNote.KIND_NOTE, 'Call-and-response pedagogy in Guinea polyphony', '01:15',
             'Strong antiphonal vocal entry against layered idiophone and bell (sonnailles) ostinato. '
             'Useful primary reference for the HHDC-PARIS Groove Theory seminar linking West African '
             'cypher dynamics to contemporary breaking battles.',
             chosen[3] if len(chosen) > 3 else None),
            (FieldNote.KIND_NOTE, 'Afro-Latin & Andalusian rhythmic bridges (1927)', '00:58',
             'Notice how the compás accents cross between ternary and binary feel — a direct historical '
             'thread for the "Latin vs Afro, histoire de rythmes" talk series.',
             chosen[1] if len(chosen) > 1 else None),
            (FieldNote.KIND_TRANSCRIPTION, 'Cue sheet & phrase segmentation — Maqam Mezmum (1931)', '00:18',
             '[00:00–00:18] Instrumental opening establishing tonic drone and mode.\n'
             '[00:18–00:54] First vocal entry; microtonal inflection on the third degree.\n'
             '[00:54–01:32] Rhythmic modulation and ensemble response phrase.',
             chosen[5] if len(chosen) > 5 else None),
            (FieldNote.KIND_TRANSCRIPTION, 'Copla stanza & bilingual cadence notes (Quechua)', '00:26',
             '[00:00–00:26] Call stanza in Quechua over repeating harmonic-rhythmic bed.\n'
             '[00:26–01:05] Alternating chorus reply; note vocal timbre shift during cadence.',
             chosen[4] if len(chosen) > 4 else None),
        ]
        notes_added = 0
        for kind, title, tc, body, it in note_specs:
            _, was_created = FieldNote.objects.get_or_create(
                user=sidy,
                kind=kind,
                title=title,
                defaults={'body': body, 'timecode': tc, 'item': it},
            )
            if was_created:
                notes_added += 1
        self.stdout.write(f'Field notes & transcription logs added: {notes_added}')

        # 6. Seed Research Posts (2 by Sidy + 3 by fellow scholars)
        claire = User.objects.filter(username='dr_claire_laurent').first()
        tariq = User.objects.filter(username='prof_tariq_mansour').first()
        ayumi = User.objects.filter(username='dr_ayumi_takahashi').first()

        post_specs = [
            (sidy, 'archive', 'Bridging HipHopedia (2005) & Telemeta 2.0 Archival Standards',
             'Integrating ethnomusicological metadata standards (Dublin Core, OAI-PMH, ELAN timecoded tiers) '
             'into Hip Hop Studies lets us treat vinyl breaks, DJ sets, and oral histories with the same '
             'archival rigor long applied to CREM-CNRS field recordings.',
             chosen[0] if len(chosen) > 0 else None),
            (sidy, 'fieldwork', 'Groove Theory Notes: Latin vs Afro Rhythmic Passages',
             'Prepared comparative listening excerpts connecting West African bell patterns, Afro-Cuban clave, '
             'and classic funk/hip-hop breakbeats for the Paris Vinyl District talk series. Check the Guinea '
             'idiophone recording alongside early 20th-century Andalusian and Quechua holdings.',
             chosen[3] if len(chosen) > 3 else None),
            (claire, 'acoustic', 'Micro-timing variance in 1968 Guinea idiophone ensembles',
             'Using the Onsets/IOI MIR grapher on CNRSMH_I_1968_012_008_08 confirms consistent expressive '
             'push ahead of the beat in the bell line (~18 ms), characteristic of participatory groove.',
             chosen[3] if len(chosen) > 3 else None),
            (tariq, 'transcription', 'Comparing 1925 Tunisia & 1931 Cairo Maqam Mezmum',
             'Added both historic Maqam Mezmum recordings to our cross-regional maqam corpus. The LTAS/Formant '
             'view highlights the brighter acoustic horn resonance of the 1931 commercial disc.',
             chosen[5] if len(chosen) > 5 else None),
            (ayumi, 'archive', 'Complete East Asia & Flores holdings now indexed',
             'All 47 Flores/Manggarai recordings and the Vietnam Cham ceremony track are now assigned to their '
             'accurate geographic locations and verified audio streams inside Telemeta 2.0.',
             None),
        ]
        posts_added = 0
        for author, cat, title, body, it in post_specs:
            if not author:
                continue
            _, was_created = ResearchPost.objects.get_or_create(
                author=author,
                title=title,
                defaults={'category': cat, 'body': body, 'linked_item': it},
            )
            if was_created:
                posts_added += 1
        self.stdout.write(f'Research posts added: {posts_added} (total={ResearchPost.objects.count()})')

        # 7. Seed Collaborative Workspace owned by Sidy + add Sidy to existing workspaces
        ws, ws_created = ResearchWorkspace.objects.get_or_create(
            title='HipHopedia & Transatlantic Rhythm Archives',
            defaults={
                'region': 'Paris / West Africa / Afro-Diaspora',
                'discipline': 'HipHopology & Comparative Ethnomusicology',
                'description': (
                    'Collaborative workspace linking HipHopedia archival methodology with Telemeta 2.0 '
                    'field recordings: breakbeat lineage, Afro-Latin Groove Theory, oral history preservation, '
                    'and university seminar curricula.'
                ),
                'shared_notes': (
                    '## Research Objectives\n'
                    '- Map rhythmic correspondences across West African polyphony, Afro-Latin dance forms, and Hip Hop breaks.\n'
                    '- Standardize vinyl & cassette digitization metadata alongside Dublin Core and OAI-PMH.\n'
                    '- Curate listening playlists for HHDC-PARIS doctoral & student seminars.'
                ),
                'owner': sidy,
                'is_public': True,
            },
        )
        ws.members.add(sidy)
        for u in (claire, tariq, ayumi):
            if u:
                ws.members.add(u)
        if ws_created:
            WorkspaceTask.objects.get_or_create(
                workspace=ws,
                title='Align HipHopedia genre & discipline taxonomy with Hornbostel–Sachs',
                defaults={'assigned_to': sidy, 'status': 'in_progress'},
            )
            WorkspaceTask.objects.get_or_create(
                workspace=ws,
                title='Annotate Guinea 1968 idiophone cycle with ELAN .eaf markers',
                defaults={'assigned_to': claire, 'status': 'todo'},
            )
            WorkspaceTask.objects.get_or_create(
                workspace=ws,
                title='Compile 1925–1931 Maqam & Andalusian comparative listening queue',
                defaults={'assigned_to': tariq, 'status': 'done'},
            )
        for existing_ws in ResearchWorkspace.objects.all():
            existing_ws.members.add(sidy)

        # 8. Seed Direct Messages for Sidy's Inbox & Sent box
        dm_specs = [
            (claire, sidy, 'Welcome to Telemeta 2.0 — Guinea 1968 polyrhythm markers',
             'Hello Sidy, thank you for launching the HipHopedia & Transatlantic Rhythm workspace. '
             'I attached the 1968 Guinea idiophone recording so we can compare its bell cycle in your Groove Theory seminar.',
             chosen[3] if len(chosen) > 3 else None),
            (tariq, sidy, '1931 Cairo Maqam Mezmum comparison ready',
             'Salam Sidy, the new Cairo & Nile collection is now populated with the 1931 Maqam Mezmum disc. '
             'Let me know if you want to feature it in the next archival newsletter.',
             chosen[5] if len(chosen) > 5 else None),
            (sidy, claire, 'Re: Groove Theory seminar listening queue',
             'Thanks Claire! I saved the Guinea excerpt to my library and added timestamped field notes. '
             'Let us review the ELAN export during next week’s HHDC-PARIS study session.',
             chosen[3] if len(chosen) > 3 else None),
        ]
        dm_added = 0
        for sender, recipient, subject, body, it in dm_specs:
            if not sender or not recipient:
                continue
            _, was_created = DirectMessage.objects.get_or_create(
                sender=sender,
                recipient=recipient,
                subject=subject,
                defaults={'body': body, 'linked_item': it},
            )
            if was_created:
                dm_added += 1
        self.stdout.write(f'Direct messages added: {dm_added}')
