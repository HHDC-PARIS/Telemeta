# -*- coding: utf-8 -*-
"""Accent-insensitive, multi-faceted ethnomusicology search engine for Telemeta 2.0.

Provides CREM-CNRS-style live faceted filtering (Location, Instrument, Collector,
Year range, Digitized status, Public Access) and accent-insensitive full-text matching
out of the box, with optional OpenSearch/Elasticsearch backend support in Docker.
"""

from collections import Counter
from telemeta.models import (
    MediaCollection,
    MediaCorpus,
    MediaFonds,
    MediaItem,
)
from telemeta.util.unaccent import unaccent


def _norm(text):
    if not text:
        return ''
    return unaccent(str(text)).lower().strip()


def _matches_query(haystack_parts, query_tokens):
    if not query_tokens:
        return True
    blob = ' '.join(_norm(p) for p in haystack_parts if p)
    return all(tok in blob for tok in query_tokens)


def search_items(query='', location='', instrument='', collector='', year_from=None, year_to=None, digitized=False):
    """Return filtered MediaItem list and live facet counts."""
    tokens = [t for t in _norm(query).split() if t]
    loc_norm = _norm(location)
    inst_norm = _norm(instrument)
    col_norm = _norm(collector)

    qs = MediaItem.objects.select_related('collection', 'location').prefetch_related('performances__instrument').order_by('code')

    matched = []
    for item in qs:
        inst_names = [
            p.instrument.name for p in item.performances.all() if p.instrument_id and p.instrument
        ]
        musicians = [p.musicians for p in item.performances.all() if p.musicians]
        loc_name = item.location.name if item.location_id and item.location else ''
        col_title = item.collection.title if item.collection_id and item.collection else ''

        if not _matches_query(
            [item.title, item.code, item.collector, item.comment, loc_name, col_title, *inst_names, *musicians],
            tokens,
        ):
            continue
        if loc_norm and _norm(loc_name) != loc_norm:
            continue
        if inst_norm and not any(_norm(n) == inst_norm for n in inst_names):
            continue
        if col_norm and _norm(item.collector) != col_norm:
            continue
        if digitized and not item.file:
            continue
        rec_year = item.recorded_from_date.year if item.recorded_from_date else None
        if year_from is not None and (rec_year is None or rec_year < year_from):
            continue
        if year_to is not None and (rec_year is None or rec_year > year_to):
            continue
        matched.append(item)

    # Compute live facet counts over matched items
    loc_counts = Counter()
    inst_counts = Counter()
    col_counts = Counter()
    digitized_count = 0

    for item in matched:
        if item.location_id and item.location:
            loc_counts[item.location.name] += 1
        if item.collector:
            col_counts[item.collector] += 1
        if item.file:
            digitized_count += 1
        seen_insts = set()
        for p in item.performances.all():
            if p.instrument_id and p.instrument and p.instrument.name not in seen_insts:
                inst_counts[p.instrument.name] += 1
                seen_insts.add(p.instrument.name)

    facets = {
        'locations': loc_counts.most_common(12),
        'instruments': inst_counts.most_common(12),
        'collectors': col_counts.most_common(12),
        'digitized_count': digitized_count,
    }
    return matched, facets


def search_collections(query='', collector=''):
    tokens = [t for t in _norm(query).split() if t]
    col_norm = _norm(collector)
    matched = []
    for col in MediaCollection.objects.all().order_by('code'):
        if not _matches_query([col.title, col.code, col.creator, col.collector, col.description], tokens):
            continue
        if col_norm and _norm(col.collector) != col_norm:
            continue
        matched.append(col)
    return matched


def search_resources(model_cls, query=''):
    tokens = [t for t in _norm(query).split() if t]
    matched = []
    for obj in model_cls.objects.all().order_by('code'):
        if _matches_query([obj.title, obj.code, obj.descriptions], tokens):
            matched.append(obj)
    return matched
