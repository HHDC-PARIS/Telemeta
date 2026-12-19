from django.db.models import Count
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

from django.views.generic.base import TemplateView

from telemeta.views.core import *
from telemeta.views.enum import *

class HomeIndexView(TemplateView):
    template_name = "telemeta/home.html"

    def get_context_data(self, **kwargs):
        N = 3   # max number of pub items

        sound_items = MediaItem.objects.sound_public()
        count = sound_items.count()

        if count == 0:
            sound_pub_item = None
            sound_pub_items = None

        elif count == 1:
            sound_pub_item = sound_items[0]
            sound_pub_items = [sound_items[0], sound_items[0]]

        elif count == 2:
            sound_pub_item = sound_items[0]
            sound_pub_items = [sound_items[0], sound_items[1]]

        elif count > 2:
            indexes = random.sample(range(count), N)
            sound_pub_item = sound_items[indexes[0]]
            sound_pub_items = [sound_items[indexes[i]] for i in range(1, N)]

        context = {'page_content': pages.get_page_content(self.request,
                                                          'home', ignore_slash_issue=True),
                   'sound_pub_items': sound_pub_items,
                   'sound_pub_item': sound_pub_item}

        return context


class HomeView(object):
    """Provide general web UI methods"""

    def home(self, request):
        """Render the index page"""

        template = loader.get_template('telemeta/home.html')

        N = 3   # max number of pub items

        sound_items = MediaItem.objects.sound_public()
        count = sound_items.count()

        if count == 0:
            sound_pub_item = None
            sound_pub_items = None

        elif count == 1:
            sound_pub_item = sound_items[0]
            sound_pub_items = [sound_items[0], sound_items[0]]

        elif count == 2:
            sound_pub_item = sound_items[0]
            sound_pub_items = [sound_items[0], sound_items[1]]

        elif count > 2:
            indexes = random.sample(range(count), N)
            sound_pub_item = sound_items[indexes[0]]
            sound_pub_items = [sound_items[indexes[i]] for i in range(1, N)]

        crem_qs = sound_items.filter(code__startswith='CNRSMH_').select_related('collection', 'location').order_by('-id')
        commons_qs = sound_items.exclude(code__startswith='CNRSMH_').select_related('collection', 'location').order_by('-id')
        crem_list = list(crem_qs[:12])
        commons_list = list(commons_qs[:10])

        spotlight_codes = [
            'CNRSMH_E_1932_006_008_006_02',  # Bali Gamelan Anklung (1925)
            'CNRSMH_E_1932_006_008_009_01',  # India Raga Bhairavi (1907)
            'CNRSMH_E_1932_006_063_001_01',  # Spain Flamenco Media Granadina (1927)
            'CNRSMH_E_1934_003_004_001',     # Damascus Muezzin (1928)
            'CNRSMH_E_1932_006_008_012_01',  # Tunisia Maqam Mezmum (1925)
            'CNRSMH_I_1968_012_008_08',      # Guinea Idiophone & Sonnailles (1951)
        ]
        by_code = {
            it.code: it
            for it in sound_items.filter(code__in=spotlight_codes).select_related('collection', 'location')
        }
        spotlight_items = [by_code[c] for c in spotlight_codes if c in by_code]
        if not spotlight_items:
            spotlight_items = (crem_list[:5] or commons_list[:5])
        spotlight = spotlight_items[0] if spotlight_items else None
        quick_tracks = list(sound_items.select_related('collection', 'location').order_by('-id')[:12])

        context = {
            'page_content': pages.get_page_content(request, 'home', ignore_slash_issue=True),
            'sound_pub_items': sound_pub_items,
            'sound_pub_item': sound_pub_item,
            'collections_count': MediaCollection.objects.count(),
            'items_count': MediaItem.objects.count(),
            'sound_items_count': count,
            'locations_count': Location.objects.count(),
            'spotlight_item': spotlight,
            'spotlight_items': spotlight_items,
            'crem_items': crem_list,
            'commons_items': commons_list,
            'recent_collections': list(MediaCollection.objects.annotate(n_items=Count('items')).filter(n_items__gt=0).order_by('-n_items')[:12]),
            'featured_items': crem_list[:6] or quick_tracks[:6],
            'quick_tracks': quick_tracks,
        }
        return HttpResponse(template.render(context, request))

    def lists(self, request, range_playlist):
        """Render the home page"""

        if request.user.is_authenticated:
            template = 'telemeta/lists.html'
            playlists = get_playlists(request)
            revisions = get_revisions(100)
            user_revisions = get_revisions(25, request.user)
            # if range_playlist is None:
            #    range_playlist = 0
            return render(request, template, {'playlists': playlists,
                                              'revisions': revisions, 'user_revisions': user_revisions, 'last_playlist': range_playlist})
        else:
            template = 'telemeta/messages.html'
            mess = gettext('Access not allowed')
            title = gettext('Lists') + ' : ' + mess
            description = gettext('Please login or contact the website administator to get a private access.')
            messages.error(request, title)
            return render(request, template, {'description': description})

    def handle_oai_request(self, request):
        host = request.get_host()
        datasource = TelemetaOAIDataSource()
        repository_name = settings.TELEMETA_ORGANIZATION
        url = 'http://' + host + request.path
        admin = settings.ADMINS[0][1]
        provider = oai.DataProvider(datasource, repository_name, url, admin)
        args = request.GET.copy()
        args.update(request.POST)
        return HttpResponse(provider.handle(args), content_type='text/xml')

    def render_flatpage(self, request, path):
        try:
            content = pages.get_page_content(request, path)
        except pages.MalformedPagePath:
            return redirect(request.path + '/')

        if isinstance(content, pages.PageAttachment):
            return HttpResponse(content, content.mimetype())
        else:
            return render(request, 'telemeta/flatpage.html', {'page_content': content})

    def logout(self, request):
        auth.logout(request)
        return redirect('telemeta-home')

    def complete_location(self, request, with_items=True):
        params = request.GET if request.GET else request.POST

        token = params.get('q', '')
        limit = int(params.get('limit', 20))
        if with_items:
            locations = MediaItem.objects.all().locations()
        else:
            locations = Location.objects.all()

        locations = locations.filter(name__istartswith=token).order_by('name')[:limit]
        data = [str(l) + " (%d items)" % l.items().count() for l in locations]

        return HttpResponse("\n".join(data))

    @method_decorator(login_required)
    def users(self, request):
        users = User.objects.all().order_by('last_name')
        return render(request, 'telemeta/users.html', {'users': users})
