# -*- coding: utf-8 -*-
"""Accent-insensitive, multi-faceted search views for Telemeta 2.0."""

import json
import re
from django import forms
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import render

from telemeta.models import (
    Instrument,
    Location,
    MediaCollection,
    MediaCorpus,
    MediaFonds,
    MediaItem,
)
from telemeta.util.search_engine import (
    search_collections,
    search_items,
    search_resources,
)


class HayAdvanceForm(forms.Form):
    q = forms.CharField(required=False, label='Query')
    title = forms.CharField(required=False, label='Title')
    code = forms.CharField(required=False, label='Code')
    location = forms.CharField(required=False, label='Location')
    instrument = forms.CharField(required=False, label='Instrument')
    collector = forms.CharField(required=False, label='Collector')
    year_from = forms.IntegerField(required=False, label='Year from')
    year_to = forms.IntegerField(required=False, label='Year to')
    digitized = forms.BooleanField(required=False, label='Playable sound only')


def _parse_int(val):
    try:
        return int(val) if val not in (None, '') else None
    except (TypeError, ValueError):
        return None


class HaystackSearch:
    """Faceted accent-insensitive search across Telemeta items, collections, corpus, and fonds."""

    search_key = 'quick'
    template = 'search/search.html'

    def __call__(self, request, type=None):
        query = request.GET.get('q', '').strip()
        location = request.GET.get('location', '').strip()
        instrument = request.GET.get('instrument', '').strip()
        collector = request.GET.get('collector', '').strip()
        year_from = _parse_int(request.GET.get('year_from'))
        year_to = _parse_int(request.GET.get('year_to'))
        digitized = request.GET.get('digitized') in ('1', 'true', 'on')

        try:
            per_page = int(request.GET.get('results_page', 20))
        except (TypeError, ValueError):
            per_page = 20

        items_list, facets = search_items(
            query=query,
            location=location,
            instrument=instrument,
            collector=collector,
            year_from=year_from,
            year_to=year_to,
            digitized=digitized,
        )
        collections_list = search_collections(query=query, collector=collector)
        corpus_list = search_resources(MediaCorpus, query=query)
        fonds_list = search_resources(MediaFonds, query=query)

        # Default to 'item' when item-specific facets are active, else 'item' if items matched or 'collection'
        if type:
            active_type = type
        elif location or instrument or digitized or year_from or year_to:
            active_type = 'item'
        else:
            active_type = 'collection' if collections_list else 'item'

        list_map = {
            'item': items_list,
            'collection': collections_list,
            'corpus': corpus_list,
            'fonds': fonds_list,
        }
        active_list = list_map.get(active_type, items_list)

        paginator = Paginator(active_list, per_page)
        page = paginator.get_page(request.GET.get('page', 1))

        active_filters = []
        for key, label, val in [
            ('location', 'Location', location),
            ('instrument', 'Instrument', instrument),
            ('collector', 'Collector', collector),
            ('year_from', 'From', year_from),
            ('year_to', 'To', year_to),
            ('digitized', 'Playable Audio', 'Yes' if digitized else ''),
        ]:
            if val:
                params = request.GET.copy()
                params.pop(key, None)
                params.pop('page', None)
                active_filters.append({'key': key, 'label': label, 'value': val, 'remove_qs': params.urlencode()})

        base_params = request.GET.copy()
        base_params.pop('page', None)

        context = {
            'query': query,
            'type': active_type,
            'page': page,
            'paginator': paginator,
            'object_list': page.object_list,
            'item_count': len(items_list),
            'collection_count': len(collections_list),
            'corpus_count': len(corpus_list),
            'fonds_count': len(fonds_list),
            'facets': facets,
            'active_filters': active_filters,
            'current_qs': base_params.urlencode(),
            'location': location,
            'instrument': instrument,
            'collector': collector,
            'year_from': year_from or '',
            'year_to': year_to or '',
            'digitized': digitized,
            'results_page': per_page,
        }
        return render(request, self.template, context)


class HaystackAdvanceSearch:
    """Advanced filtered ethnomusicological search."""

    def __init__(self, form_class=HayAdvanceForm, template='search/search_advanced.html'):
        self.form_class = form_class
        self.template = template

    def __call__(self, request, type=None):
        form = self.form_class(request.GET or None)
        query = request.GET.get('q', '').strip()
        title = request.GET.get('title', '').strip()
        code = request.GET.get('code', '').strip()
        location = request.GET.get('location', '').strip()
        instrument = request.GET.get('instrument', '').strip()
        collector = request.GET.get('collector', '').strip()
        year_from = _parse_int(request.GET.get('year_from'))
        year_to = _parse_int(request.GET.get('year_to'))
        digitized = request.GET.get('digitized') in ('1', 'true', 'on')

        combined_q = ' '.join(x for x in [query, title, code] if x)
        items_list, facets = search_items(
            query=combined_q,
            location=location,
            instrument=instrument,
            collector=collector,
            year_from=year_from,
            year_to=year_to,
            digitized=digitized,
        )
        collections_list = search_collections(query=combined_q, collector=collector)

        active_type = type or ('item' if (location or instrument or digitized or year_from or year_to) else 'collection')
        active_list = items_list if active_type == 'item' else collections_list

        try:
            per_page = int(request.GET.get('results_page', 20))
        except (TypeError, ValueError):
            per_page = 20

        paginator = Paginator(active_list, per_page)
        page = paginator.get_page(request.GET.get('page', 1))
        request_url = re.sub(r'&page=\d+', '&page=1', request.GET.urlencode())

        context = {
            'form': form,
            'query': query,
            'type': active_type,
            'page': page,
            'paginator': paginator,
            'object_list': page.object_list,
            'item_count': len(items_list),
            'collection_count': len(collections_list),
            'facets': facets,
            'request_url': request_url,
            'results_page': per_page,
        }
        return render(request, self.template, context)


def autocomplete(request):
    """JSON autocomplete endpoint for locations, instruments, and items."""
    q = request.GET.get('q', '').strip()
    suggestions = []
    if q:
        for loc in Location.objects.filter(name__icontains=q)[:8]:
            suggestions.append({'type': 'location', 'label': loc.name})
        for inst in Instrument.objects.filter(name__icontains=q)[:8]:
            suggestions.append({'type': 'instrument', 'label': inst.name})
        for item in MediaItem.objects.filter(title__icontains=q)[:6]:
            suggestions.append({'type': 'item', 'label': item.title, 'code': item.code})
    return HttpResponse(json.dumps({'results': suggestions}), content_type='application/json')
