# -*- coding: utf-8 -*-
"""Native Django ORM search views for Telemeta (replaces legacy Haystack/Elasticsearch)."""

import json
import re
from django import forms
from django.core.paginator import Paginator
from django.db.models import Q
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


class HayAdvanceForm(forms.Form):
    q = forms.CharField(required=False, label='Query')
    title = forms.CharField(required=False, label='Title')
    code = forms.CharField(required=False, label='Code')
    location = forms.CharField(required=False, label='Location')
    collector = forms.CharField(required=False, label='Collector')
    recorded_from_date = forms.IntegerField(required=False, label='Recorded from year')
    recorded_to_date = forms.IntegerField(required=False, label='Recorded to year')
    viewable = forms.BooleanField(required=False, label='Sound available')


def _filter_queryset(model_cls, query):
    qs = model_cls.objects.all()
    if not query:
        return qs
    q = query.strip()
    if not q:
        return qs
    if model_cls is MediaItem:
        return qs.filter(
            Q(title__icontains=q)
            | Q(code__icontains=q)
            | Q(collector__icontains=q)
            | Q(comment__icontains=q)
            | Q(location__name__icontains=q)
        ).distinct()
    if model_cls is MediaCollection:
        return qs.filter(
            Q(title__icontains=q)
            | Q(code__icontains=q)
            | Q(creator__icontains=q)
            | Q(collector__icontains=q)
            | Q(description__icontains=q)
        ).distinct()
    return qs.filter(
        Q(title__icontains=q) | Q(code__icontains=q) | Q(descriptions__icontains=q)
    ).distinct()


class HaystackSearch:
    """Quick search across Telemeta items, collections, corpus, and fonds using Django ORM."""

    search_key = 'quick'
    template = 'search/search.html'

    def __call__(self, request, type=None):
        query = request.GET.get('q', '').strip()
        try:
            per_page = int(request.GET.get('results_page', 20))
        except (TypeError, ValueError):
            per_page = 20

        items_qs = _filter_queryset(MediaItem, query)
        collections_qs = _filter_queryset(MediaCollection, query)
        corpus_qs = _filter_queryset(MediaCorpus, query)
        fonds_qs = _filter_queryset(MediaFonds, query)

        active_type = type or 'collection'
        qs_map = {
            'item': items_qs,
            'collection': collections_qs,
            'corpus': corpus_qs,
            'fonds': fonds_qs,
        }
        active_qs = qs_map.get(active_type, collections_qs)

        paginator = Paginator(active_qs, per_page)
        page = paginator.get_page(request.GET.get('page', 1))

        context = {
            'query': query,
            'type': active_type,
            'page': page,
            'paginator': paginator,
            'object_list': page.object_list,
            'item_count': items_qs.count(),
            'collection_count': collections_qs.count(),
            'corpus_count': corpus_qs.count(),
            'fonds_count': fonds_qs.count(),
            'results_page': per_page,
            'selected_facets': [],
        }
        return render(request, self.template, context)


class HaystackAdvanceSearch:
    """Advanced filtered search across Telemeta resources using Django ORM."""

    def __init__(self, form_class=HayAdvanceForm, template='search/search_advanced.html'):
        self.form_class = form_class
        self.template = template

    def __call__(self, request, type=None):
        form = self.form_class(request.GET or None)
        query = request.GET.get('q', '').strip()
        title = request.GET.get('title', '').strip()
        code = request.GET.get('code', '').strip()
        location = request.GET.get('location', '').strip()
        collector = request.GET.get('collector', '').strip()

        items_qs = _filter_queryset(MediaItem, query)
        collections_qs = _filter_queryset(MediaCollection, query)
        corpus_qs = _filter_queryset(MediaCorpus, query)
        fonds_qs = _filter_queryset(MediaFonds, query)

        if title:
            items_qs = items_qs.filter(title__icontains=title)
            collections_qs = collections_qs.filter(title__icontains=title)
            corpus_qs = corpus_qs.filter(title__icontains=title)
            fonds_qs = fonds_qs.filter(title__icontains=title)
        if code:
            items_qs = items_qs.filter(code__icontains=code)
            collections_qs = collections_qs.filter(code__icontains=code)
            corpus_qs = corpus_qs.filter(code__icontains=code)
            fonds_qs = fonds_qs.filter(code__icontains=code)
        if location:
            items_qs = items_qs.filter(location__name__icontains=location)
        if collector:
            items_qs = items_qs.filter(collector__icontains=collector)
            collections_qs = collections_qs.filter(collector__icontains=collector)

        active_type = type or 'collection'
        qs_map = {
            'item': items_qs,
            'collection': collections_qs,
            'corpus': corpus_qs,
            'fonds': fonds_qs,
        }
        active_qs = qs_map.get(active_type, collections_qs)

        try:
            per_page = int(request.GET.get('results_page', 20))
        except (TypeError, ValueError):
            per_page = 20

        paginator = Paginator(active_qs, per_page)
        page = paginator.get_page(request.GET.get('page', 1))
        request_url = re.sub(r'&page=\d+', '&page=1', request.GET.urlencode())

        context = {
            'form': form,
            'query': query,
            'type': active_type,
            'page': page,
            'paginator': paginator,
            'object_list': page.object_list,
            'item_count': items_qs.count(),
            'collection_count': collections_qs.count(),
            'corpus_count': corpus_qs.count(),
            'fonds_count': fonds_qs.count(),
            'request_url': request_url,
            'results_page': per_page,
        }
        return render(request, self.template, context)


def autocomplete(request):
    """JSON autocomplete endpoint for locations and instruments."""
    q = request.GET.get('q', '').strip()
    suggestions = []
    if q:
        for loc in Location.objects.filter(name__istartswith=q)[:10]:
            suggestions.append(loc.name)
        for inst in Instrument.objects.filter(name__istartswith=q)[:10]:
            suggestions.append(inst.name)
    return HttpResponse(json.dumps({'results': suggestions}), content_type='application/json')
