# -*- coding: utf-8 -*-
# Copyright (C) 2007-2010 Samalyse SARL
# Copyright (C) 2010-2012 Parisson SARL

# This file is part of Telemeta.

# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.

# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

# Authors: Olivier Guilyardi <olivier@samalyse.com>
#          Guillaume Pellerin <yomguy@parisson.com>


from telemeta.views.core import *


class GeoView(object):
    """Provide Geo web UI methods"""

    def list_continents(self, request):
        import json
        continents = MediaItem.objects.all().countries(group_by_continent=True)

        # Known ethnomusicology country coordinates fallback when Location.latitude/longitude are 0
        default_coords = {
            'france': (46.603354, 1.888334),
            'mali': (17.570692, -3.996166),
            'guinea': (9.945587, -9.696645),
            'hungary': (47.162494, 19.503304),
            'japan': (36.204824, 138.252924),
            'china': (35.861660, 104.195397),
            'indonesia': (-8.409518, 115.188919),
            'iraq': (33.223191, 43.679291),
            'syria': (33.513807, 36.276528),
            'tunisia': (33.886917, 9.537499),
            'spain': (37.389092, -5.984459),
            'poland': (51.919438, 19.145136),
            'iran': (32.427908, 53.688046),
            'peru': (-13.531950, -71.967463),
            'egypt': (26.820553, 30.802498),
            'greece': (39.074208, 21.824312),
            'senegal': (14.497401, -14.452362),
            'morocco': (31.791702, -7.092620),
            'india': (20.593684, 78.962880),
            'brazil': (-14.235004, -51.925280),
            'mexico': (23.634501, -102.552784),
            'cameroon': (7.369722, 12.354722),
            'vietnam': (14.058324, 108.277199),
            'algeria': (28.033886, 1.659626),
            'turkey': (38.963745, 35.243322),
            'italy': (41.871940, 12.567380),
            'romania': (45.943161, 24.966760),
            'central african republic': (6.611111, 20.939444),
            'madagascar': (-18.766947, 46.869107),
            'niger': (17.607789, 8.081666),
            'chad': (15.454166, 18.732207),
            'gabon': (-0.803689, 11.609444),
            'congo': (-0.228021, 15.827659),
            'benin': (9.307690, 2.315834),
            'ethiopia': (9.145000, 40.489673),
            'nepal': (28.394857, 84.124008),
            'bolivia': (-16.290154, -63.588653),
            'canada': (56.130366, -106.346771),
            'united states': (37.090240, -95.712891),
            'ukraine': (48.379433, 31.165580),
            'germany': (51.165691, 10.451526),
        }

        from telemeta.templatetags.telemeta_tags import cover_image

        country_aliases = {
            'united states': ['United States of America', 'United States'],
            'democratic republic of the congo': ['Dem. Rep. Congo'],
            'central african republic': ['Central African Rep.'],
        }

        map_markers = []
        for group in continents:
            cont = group['continent']
            for country in group['countries']:
                lat = float(country.latitude) if country.latitude else 0.0
                lon = float(country.longitude) if country.longitude else 0.0
                if lat == 0.0 and lon == 0.0:
                    lat, lon = default_coords.get(country.name.lower(), (20.0, 10.0))
                sample_qs = MediaItem.objects.filter(location=country)
                items_count = sample_qs.count()
                sample_item = sample_qs.first()
                cover = cover_image(sample_item if sample_item else country)
                clamped_lat = max(-58.0, min(83.0, lat))
                svg_x = round((lon + 180.0) / 360.0 * 1200.0, 1)
                svg_y = round((83.0 - clamped_lat) / 141.0 * 560.0, 1)
                radius = min(10.5, max(4.5, 4.0 + (items_count ** 0.5) * 0.85))
                aliases = country_aliases.get(country.name.lower(), [country.name])
                map_markers.append({
                    'name': country.name,
                    'aliases': aliases,
                    'continent': cont.name,
                    'lat': round(lat, 3),
                    'lon': round(lon, 3),
                    'svg_x': svg_x,
                    'svg_y': svg_y,
                    'radius': round(radius, 1),
                    'items_count': items_count,
                    'cover': cover,
                    'url': f'/geo/items/{cont.flatname()}/{country.flatname()}/',
                    'search_url': f'/search/quick/item/?location={country.name}',
                })

        return render(request, 'telemeta/geo_continents.html', {
            'continents': continents,
            'map_markers': map_markers,
            'map_markers_json': json.dumps(map_markers),
            'total_countries': len(map_markers),
            'total_geo_items': MediaItem.objects.filter(location__isnull=False).count(),
            'gmap_key': getattr(settings, 'TELEMETA_GMAP_KEY', ''),
        })

    def country_info(self, request, id):
        country = Location.objects.get(pk=id)
        return render(request, 'telemeta/country_info.html', {
            'country': country, 'continent': country.continents()[0]})

    def list_countries(self, request, continent):
        continent = Location.objects.by_flatname(continent)[0]
        countries = MediaItem.objects.by_location(continent).countries()

        return render(request, 'telemeta/geo_countries.html', {
            'continent': continent,
            'countries': countries
        })

    def list_country_collections(self, request, continent, country):
        continent = Location.objects.by_flatname(continent)[0]
        country = Location.objects.by_flatname(country)[0]
        objects = MediaCollection.objects.enriched().by_location(country)
        return list_detail.object_list(request, objects,
            template_name='telemeta/geo_country_collections.html', paginate_by=20,
            extra_context={'country': country, 'continent': continent})

    def list_country_items(self, request, continent, country):
        continent = Location.objects.by_flatname(continent)[0]
        country = Location.objects.by_flatname(country)[0]
        objects = MediaItem.objects.enriched().by_location(country)
        return list_detail.object_list(request, objects,
            template_name='telemeta/geo_country_items.html', paginate_by=20,
            extra_context={'country': country, 'continent': continent})


class GeoCountryCollectionView(ListView):

    model = MediaCollection
    template_name = 'telemeta/geo_country_collections.html'
    paginate_by = 20

    def get_queryset(self):
        country = self.kwargs['country']
        continent = self.kwargs['continent']
        self.continent = Location.objects.by_flatname(continent)[0]
        self.country = Location.objects.by_flatname(country)[0]
        return MediaCollection.objects.enriched().by_location(self.country)

    def get_context_data(self, *args, **kwargs):
        context = super(GeoCountryCollectionView, self).get_context_data(*args, **kwargs)
        context['country'] = self.country
        context['continent'] =  self.continent
        context['count'] = self.object_list.count()
        return context


class GeoCountryItemView(ListView):

    model = MediaItem
    template_name = 'telemeta/geo_country_items.html'
    paginate_by = 20

    def get_queryset(self):
        country = self.kwargs['country']
        continent = self.kwargs['continent']
        self.continent = Location.objects.by_flatname(continent)[0]
        self.country = Location.objects.by_flatname(country)[0]
        return MediaItem.objects.enriched().by_location(self.country)

    def get_context_data(self, *args, **kwargs):
        context = super(GeoCountryItemView, self).get_context_data(*args, **kwargs)
        context['country'] = self.country
        context['continent'] =  self.continent
        context['count'] = self.object_list.count()
        return context


