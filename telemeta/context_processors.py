# -*- coding: utf-8 -*-
"""Template context processors for Telemeta 2.0."""

import random


def menu(request):
    keywords = []
    try:
        from telemeta.models import Instrument, Location, MediaItem

        pool = []
        for loc in Location.objects.filter(type=Location.COUNTRY).values_list('name', flat=True)[:20]:
            if loc and len(loc) <= 18:
                pool.append(loc)
        for inst in Instrument.objects.values_list('name', flat=True)[:20]:
            if inst:
                short = inst.split('&')[0].split('(')[0].strip()
                if 2 < len(short) <= 18:
                    pool.append(short)
        for dt in MediaItem.objects.exclude(recorded_from_date__isnull=True).values_list('recorded_from_date', flat=True)[:20]:
            if dt:
                pool.append(str(dt.year))

        unique_pool = list(dict.fromkeys(pool))
        if unique_pool:
            keywords = random.sample(unique_pool, min(5, len(unique_pool)))
    except Exception:
        keywords = []

    if not keywords:
        keywords = ['Gamelan', 'Raga', 'Maqam', 'Flamenco', 'Kora']

    return {
        'menu': [],
        'quick_search_keywords': keywords,
    }
