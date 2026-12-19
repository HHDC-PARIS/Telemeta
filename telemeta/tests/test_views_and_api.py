# -*- coding: utf-8 -*-
"""Integration tests for modernized Telemeta 2.0 views and REST API."""

from django.test import TestCase

from telemeta.models import Location, LocationRelation, LocationType, MediaCollection, MediaItem


class TestModernViewsAndApi(TestCase):
    def setUp(self):
        t_cont = LocationType.objects.create(code='CONTINENT', name='Continent')
        t_ctry = LocationType.objects.create(code='COUNTRY', name='Country')
        self.europe = Location.objects.create(name='Europe', type=Location.CONTINENT, complete_type=t_cont)
        self.france = Location.objects.create(name='France', type=Location.COUNTRY, complete_type=t_ctry)
        LocationRelation.objects.create(location=self.france, ancestor_location=self.europe)

        self.collection = MediaCollection.objects.create(
            code='TEST_COL_01',
            title='Breton Archive Test',
            collector='M. Test',
            public_access='full',
            year_published=1972,
        )
        self.item = MediaItem.objects.create(
            code='TEST_ITEM_01',
            title='Gavotte Test Recording',
            collection=self.collection,
            location=self.france,
            collector='M. Test',
            public_access='full',
        )

    def test_home_renders(self):
        resp = self.client.get('/')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'Open Web Audio Archive', resp.content)

    def test_collections_list_and_detail(self):
        resp = self.client.get('/archives/collections/')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'Breton Archive Test', resp.content)

        resp = self.client.get(f'/archives/collections/{self.collection.code}/')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'Gavotte Test Recording', resp.content)

    def test_items_list_and_detail(self):
        resp = self.client.get('/archives/items/')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'Gavotte Test Recording', resp.content)

        resp = self.client.get(f'/archives/items/{self.item.code}/')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'Archival Metadata', resp.content)

    def test_search_and_advanced_search(self):
        resp = self.client.get('/search/?q=Breton')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'Breton Archive Test', resp.content)

        resp = self.client.get('/search/quick/item/?q=Gavotte')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'Gavotte Test Recording', resp.content)

        resp = self.client.get('/search/advance/?title=Breton')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'Breton Archive Test', resp.content)

    def test_geo_and_login_pages(self):
        self.assertEqual(self.client.get('/geo/').status_code, 200)
        self.assertEqual(self.client.get('/login/').status_code, 200)

    def test_rest_api_endpoints(self):
        root = self.client.get('/api/')
        self.assertEqual(root.status_code, 200)
        self.assertIn('items', root.json())

        items = self.client.get('/api/items/')
        self.assertEqual(items.status_code, 200)
        data = items.json()
        results = data['results'] if isinstance(data, dict) and 'results' in data else data
        self.assertTrue(any(i['code'] == 'TEST_ITEM_01' for i in results))

        item_detail = self.client.get('/api/items/TEST_ITEM_01/')
        self.assertEqual(item_detail.status_code, 200)
        self.assertEqual(item_detail.json()['title'], 'Gavotte Test Recording')

        search = self.client.get('/api/search/?q=Gavotte')
        self.assertEqual(search.status_code, 200)
        self.assertEqual(len(search.json()['items']), 1)

    def test_fonds_corpus_dc_xml_and_oai(self):
        self.assertEqual(self.client.get('/archives/fonds/').status_code, 200)
        self.assertEqual(self.client.get('/archives/corpus/').status_code, 200)
        dc_xml = self.client.get(f'/archives/items/{self.item.code}/dc/xml/')
        self.assertEqual(dc_xml.status_code, 200)
        self.assertIn(b'oai_dc:dc', dc_xml.content)
        oai = self.client.get('/oai/?verb=Identify')
        self.assertEqual(oai.status_code, 200)
        self.assertIn(b'Identify', oai.content)

    def test_marker_crud_and_elan_csv_export(self):
        # Create marker via API
        create_resp = self.client.post(
            f'/api/items/{self.item.code}/markers/',
            data={'time': 2.5, 'title': 'Vocal Entry', 'description': 'Solo melody begins'},
            content_type='application/json',
        )
        self.assertEqual(create_resp.status_code, 201)
        marker_id = create_resp.json()['public_id']

        # Export ELAN .eaf
        eaf = self.client.get(f'/api/items/{self.item.code}/markers/export/?format=eaf')
        self.assertEqual(eaf.status_code, 200)
        self.assertIn(b'ANNOTATION_DOCUMENT', eaf.content)
        self.assertIn(b'Vocal Entry', eaf.content)

        # Export CSV
        csv_resp = self.client.get(f'/api/items/{self.item.code}/markers/export/?format=csv')
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn(b'Vocal Entry', csv_resp.content)

        # Delete marker via API
        del_resp = self.client.delete(f'/api/items/{self.item.code}/markers/{marker_id}/')
        self.assertEqual(del_resp.status_code, 204)

    def test_dsp_analysis_and_workbench_forms(self):
        import os
        from django.conf import settings
        from telemeta.management.commands.telemeta_seed_demo import _synthesize_wav
        from telemeta.util.dsp import analyze_audio, render_grapher_png

        os.makedirs(settings.MEDIA_ROOT, exist_ok=True)
        rel_wav = 'test_dsp.wav'
        wav_path = os.path.join(settings.MEDIA_ROOT, rel_wav)
        try:
            _synthesize_wav(wav_path, [440.0, 523.25], duration_sec=2.0)
            result = analyze_audio(wav_path)
            self.assertAlmostEqual(result['duration'], 2.0, delta=0.1)
            self.assertEqual(result['samplerate'], 22050)
            self.assertGreater(result['spectral_centroid_hz'], 0)

            for gid in ('spectrogram_log', 'spectrogram_linear', 'waveform_centroid', 'waveform_simple', 'pitch_rms'):
                png = render_grapher_png(wav_path, grapher_id=gid, width=600, height=160)
                self.assertTrue(png.startswith(b'\x89PNG'), f'Invalid PNG for {gid}')

            # Attach file to item and test HTTP 206 Byte-Range streaming + grapher endpoint
            self.item.file.name = rel_wav
            self.item.save()
            range_resp = self.client.get(
                f'/archives/items/{self.item.code}/audio/',
                HTTP_RANGE='bytes=0-1023',
            )
            self.assertEqual(range_resp.status_code, 206)
            self.assertEqual(range_resp['Accept-Ranges'], 'bytes')
            self.assertTrue(range_resp['Content-Range'].startswith('bytes 0-1023/'))

            mp3_resp = self.client.get(
                f'/archives/items/{self.item.code}/audio/?format=mp3',
                HTTP_RANGE='bytes=0-1023',
            )
            self.assertEqual(mp3_resp.status_code, 206)
            self.assertEqual(mp3_resp['Content-Type'], 'audio/mpeg')
            self.assertEqual(mp3_resp['Accept-Ranges'], 'bytes')

            head_resp = self.client.head(f'/archives/items/{self.item.code}/audio/?format=mp3')
            self.assertEqual(head_resp.status_code, 200)
            self.assertEqual(head_resp['Content-Type'], 'audio/mpeg')
            self.assertEqual(head_resp['Accept-Ranges'], 'bytes')

            wav_resp = self.client.get(f'/archives/items/{self.item.code}/audio/?format=wav')
            self.assertEqual(wav_resp.status_code, 200)
            self.assertEqual(wav_resp['Content-Type'], 'audio/wav')

            api_blob_resp = self.client.get(f'/api/items/{self.item.code}/audio/?format=mp3&blob=1')
            self.assertEqual(api_blob_resp.status_code, 200)
            self.assertEqual(api_blob_resp['Content-Type'], 'application/octet-stream')
            self.assertGreater(len(api_blob_resp.content), 1000)

            spec_resp = self.client.get(f'/archives/items/{self.item.code}/grapher/spectrogram_log.png?w=600&h=160')
            self.assertEqual(spec_resp.status_code, 200)
            self.assertEqual(spec_resp['Content-Type'], 'image/png')
            self.assertTrue(spec_resp.content.startswith(b'\x89PNG'))
        finally:
            if os.path.exists(wav_path):
                os.remove(wav_path)

        self.assertEqual(self.client.get('/workbench/upload/').status_code, 200)
        self.assertEqual(self.client.get(f'/workbench/items/{self.item.code}/edit/').status_code, 200)
        self.assertEqual(self.client.get('/workbench/collections/new/').status_code, 200)

    def test_scholarly_wiki_guide_and_members_pages(self):
        wiki = self.client.get('/wiki/')
        self.assertEqual(wiki.status_code, 200)
        self.assertIn(b'Ethnomusicology Wiki', wiki.content)
        self.assertIn(b'Simha Arom', wiki.content)

        guide = self.client.get('/guide/')
        self.assertEqual(guide.status_code, 200)
        self.assertIn(b'Using Telemeta', guide.content)

        members = self.client.get('/members/')
        self.assertEqual(members.status_code, 200)
        self.assertIn(b'Members-Only', members.content)

    def test_newsletter_and_api_portal_html(self):
        nl = self.client.get('/newsletter/')
        self.assertEqual(nl.status_code, 200)
        self.assertIn(b'Telemeta Newsletter', nl.content)

        # Browser HTML request to /api/ renders integrated API Portal with sidebar navigation
        api_html = self.client.get('/api/', HTTP_ACCEPT='text/html,application/xhtml+xml')
        self.assertEqual(api_html.status_code, 200)
        self.assertIn(b'Telemeta 2.0 API', api_html.content)
        self.assertIn(b'tm-sidebar', api_html.content)

        # Explicit ?format=json returns pure JSON
        api_json = self.client.get('/api/?format=json', HTTP_ACCEPT='text/html')
        self.assertEqual(api_json.status_code, 200)
        self.assertIn('items', api_json.json())

    def test_academic_graphers_history_and_community_views(self):
        import os
        from django.conf import settings
        from django.contrib.auth.models import User
        from telemeta.management.commands.telemeta_seed_demo import _synthesize_wav
        from telemeta.util.dsp import render_grapher_png

        # 1. Verify new academic MIR graphers (Scale Histogram, Onset/Rhythm, LTAS)
        os.makedirs(settings.MEDIA_ROOT, exist_ok=True)
        wav_path = os.path.join(settings.MEDIA_ROOT, 'test_academic_mir.wav')
        try:
            _synthesize_wav(wav_path, [440.0, 554.37, 659.25], duration_sec=2.0)
            for gid in ('pitch_histogram', 'onset_rhythm', 'ltas_formant', 'spectrogram_log'):
                png = render_grapher_png(wav_path, grapher_id=gid, width=600, height=180, fmax=4000, db_range=60, window='blackman', a4_hz=432)
                self.assertTrue(png.startswith(b'\x89PNG'), f'Invalid PNG for {gid}')
        finally:
            if os.path.exists(wav_path):
                os.remove(wav_path)

        # 2. Verify full 9-chapter History of Ethnomusicology on /wiki/
        wiki = self.client.get('/wiki/')
        self.assertEqual(wiki.status_code, 200)
        self.assertIn(b'Complete History', wiki.content)
        self.assertIn(b'Alexander J. Ellis', wiki.content)
        self.assertIn(b'Vergleichende Musikwissenschaft', wiki.content)
        self.assertIn(b'Hungry Listening', wiki.content)

        # 3. Verify Research Network, Scholar Directory, Member Profile, Workspaces, Messaging
        u = User.objects.create_user(username='scholar_test', password='pw')
        self.assertEqual(self.client.get('/community/').status_code, 200)
        self.assertEqual(self.client.get('/members/directory/').status_code, 200)
        self.assertEqual(self.client.get(f'/members/profile/{u.username}/').status_code, 200)
        self.assertEqual(self.client.get('/workspaces/').status_code, 200)
        self.assertEqual(self.client.get('/messages/').status_code, 200)

        # 4. Verify Concept B rebuilt Instruments, Taxonomy, Collections, Corpus & Fonds pages
        self.assertEqual(self.client.get('/instruments/').status_code, 200)
        self.assertEqual(self.client.get('/taxonomy/').status_code, 200)
        self.assertEqual(self.client.get('/archives/collections/').status_code, 200)
        self.assertEqual(self.client.get('/archives/corpus/').status_code, 200)
        self.assertEqual(self.client.get('/archives/fonds/').status_code, 200)

        # 5. Verify direct member sign-in on /members/
        login_res = self.client.post('/members/', {
            'action': 'login_member',
            'username': 'scholar_test',
            'password': 'pw',
            'next': '/members/',
        })
        self.assertEqual(login_res.status_code, 302)
        self.assertIn('/members/profile/scholar_test/', login_res['Location'])



