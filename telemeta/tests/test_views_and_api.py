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
