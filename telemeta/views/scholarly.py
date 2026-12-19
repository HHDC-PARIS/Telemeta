# -*- coding: utf-8 -*-
"""Scholarly Ethnomusicology Wiki, Live Research Feed, Telemeta Guide, and Members-Only Access views."""

import re
import subprocess
import time
import xml.etree.ElementTree as ET
from html import unescape

from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.models import User
from django.shortcuts import redirect, render

from telemeta.data.ethnomusicology_history import HISTORY_CHAPTERS
from telemeta.data.ethnomusicology_wiki import (
    ACADEMIC_RESOURCES,
    GLOSSARY_TERMS,
    NEWSLETTERS_AND_GROUPS,
    RESEARCH_FIELDS,
    SCHOLARS_DIRECTORY,
    SYLLABUS_WEEKS,
)
from telemeta.middleware import get_access_policy, save_access_policy
from telemeta.models import Location, MediaCollection, MediaItem

_FEED_CACHE = {'ts': 0.0, 'items': []}
_FEED_TTL_SEC = 900  # 15 minutes

LIVE_RSS_SOURCES = [
    {
        'source': 'Society for Ethnomusicology (SEM)',
        'category': 'Academic Society',
        'url': 'https://www.ethnomusicology.org/resource/rss/news.rss',
    },
    {
        'source': 'UCLA Ethnomusicology Review',
        'category': 'Peer-Reviewed Journal',
        'url': 'https://ethnomusicologyreview.ucla.edu/rss.xml',
    },
    {
        'source': 'Library of Congress — Folklife Today',
        'category': 'Sound Archive Dispatch',
        'url': 'https://blogs.loc.gov/folklife/feed/',
    },
    {
        'source': 'Sounding Out! (Sound Studies)',
        'category': 'Research Essays',
        'url': 'https://soundstudiesblog.com/feed/',
    },
]

_TAG_RE = re.compile(r'<[^>]+>')


def _clean_text(raw, max_len=240):
    txt = unescape(_TAG_RE.sub(' ', raw or ''))
    txt = re.sub(r'\s+', ' ', txt).strip()
    if len(txt) > max_len:
        txt = txt[:max_len].rsplit(' ', 1)[0] + '…'
    return txt


def _fetch_live_feeds(force=False):
    now = time.time()
    if not force and _FEED_CACHE['items'] and (now - _FEED_CACHE['ts']) < _FEED_TTL_SEC:
        return _FEED_CACHE['items']

    UA = 'TelemetaArchiveBot/2.0 (https://github.com/HHDC-PARIS/Telemeta)'
    collected = []
    for src in LIVE_RSS_SOURCES:
        try:
            raw = subprocess.check_output(
                ['curl', '-4', '-sSL', '--max-time', '7', '-A', UA, src['url']],
                timeout=10,
            )
            root = ET.fromstring(raw)
            entries = root.findall('.//item')[:8]
            for el in entries:
                title = _clean_text(el.findtext('title', ''), 160)
                link = (el.findtext('link') or '').strip()
                pub = (el.findtext('pubDate') or '').strip()[:16].rstrip(' ,:')
                desc = _clean_text(el.findtext('description', ''), 220)
                if title and link:
                    collected.append({
                        'title': title,
                        'link': link,
                        'date': pub,
                        'summary': desc,
                        'source': src['source'],
                        'category': src['category'],
                    })
        except Exception:
            continue

    if collected:
        _FEED_CACHE['ts'] = now
        _FEED_CACHE['items'] = collected
    return _FEED_CACHE['items']


def wiki_view(request):
    """Full Ethnomusicology Wiki: Complete History, Fields, Glossary, 12-Week Syllabus, Scholars & Academic Resources."""
    q = (request.GET.get('q') or '').strip().lower()

    history_chapters = HISTORY_CHAPTERS
    fields = RESEARCH_FIELDS
    glossary = GLOSSARY_TERMS
    scholars = SCHOLARS_DIRECTORY
    syllabus = SYLLABUS_WEEKS

    if q:
        history_chapters = [
            ch for ch in history_chapters
            if q in (
                ch['era'] + ' ' + ch['title'] + ' ' + ch['subtitle'] + ' '
                + ' '.join(ch['key_figures']) + ' ' + ' '.join(ch['landmark_works']) + ' '
                + ' '.join(ch['paragraphs'])
            ).lower()
        ]
        fields = [f for f in fields if q in (f['title'] + ' ' + f['summary'] + ' ' + ' '.join(f['key_topics'])).lower()]
        glossary = [g for g in glossary if q in (g[0] + ' ' + g[1] + ' ' + g[2]).lower()]
        scholars = [s for s in scholars if q in (s['name'] + ' ' + s['affiliation'] + ' ' + s['focus'] + ' ' + s['work']).lower()]
        syllabus = [w for w in syllabus if q in (w['title'] + ' ' + w['readings'] + ' ' + w['archive_label']).lower()]

    _COVERS = [
        '/static/telemeta/images/covers/fonds.jpg',
        '/static/telemeta/images/covers/bali.jpg',
        '/static/telemeta/images/covers/kora.jpg',
        '/static/telemeta/images/covers/maqam.jpg',
        '/static/telemeta/images/covers/india.jpg',
        '/static/telemeta/images/covers/koto.jpg',
        '/static/telemeta/images/covers/spain.jpg',
        '/static/telemeta/images/covers/china.jpg',
        '/static/telemeta/images/covers/flores.jpg',
        '/static/telemeta/images/covers/guinea.jpg',
        '/static/telemeta/images/covers/damascus.jpg',
        '/static/telemeta/images/covers/andes.jpg',
        '/static/telemeta/images/covers/breton.jpg',
        '/static/telemeta/images/covers/vietnam.jpg',
        '/static/telemeta/images/covers/europe_folk.jpg',
        '/static/telemeta/images/covers/nativeamerica.jpg',
        '/static/telemeta/images/covers/tunisia.jpg',
        '/static/telemeta/images/covers/cameroon.jpg',
        '/static/telemeta/images/covers/hungary.jpg',
        '/static/telemeta/images/covers/oiwake.jpg',
    ]

    history_with_img = []
    for idx, ch in enumerate(history_chapters):
        c = dict(ch)
        c['image'] = ch.get('image') or _COVERS[idx % len(_COVERS)]
        history_with_img.append(c)

    fields_with_img = []
    for idx, f in enumerate(fields):
        fc = dict(f)
        fc['image'] = f.get('image') or _COVERS[(idx + 2) % len(_COVERS)]
        fields_with_img.append(fc)

    return render(request, 'telemeta/wiki.html', {
        'wiki_query': request.GET.get('q', ''),
        'history_chapters': history_with_img,
        'research_fields': fields_with_img,
        'glossary_terms': glossary,
        'syllabus_weeks': syllabus,
        'scholars': scholars,
        'resources': ACADEMIC_RESOURCES,
        'total_glossary': len(GLOSSARY_TERMS),
        'total_scholars': len(SCHOLARS_DIRECTORY),
    })


def research_feed_view(request):
    """Live Ethnomusicology Research Feed, Field Reports & Academic Newsletters/Groups."""
    force = request.GET.get('refresh') == '1'
    selected_cat = (request.GET.get('category') or '').strip()
    entries = _fetch_live_feeds(force=force)
    categories = sorted(list({e['category'] for e in entries}))
    if selected_cat:
        filtered = [e for e in entries if e['category'] == selected_cat]
    else:
        filtered = entries

    _FEED_COVERS = [
        '/static/telemeta/images/covers/kora.jpg',
        '/static/telemeta/images/covers/bali.jpg',
        '/static/telemeta/images/covers/maqam.jpg',
        '/static/telemeta/images/covers/flores.jpg',
        '/static/telemeta/images/covers/india.jpg',
        '/static/telemeta/images/covers/vietnam.jpg',
        '/static/telemeta/images/covers/spain.jpg',
        '/static/telemeta/images/covers/nativeamerica.jpg',
        '/static/telemeta/images/covers/cameroon.jpg',
        '/static/telemeta/images/covers/koto.jpg',
        '/static/telemeta/images/covers/andes.jpg',
        '/static/telemeta/images/covers/europe_folk.jpg',
    ]
    _KW_IMG = [
        (('africa', 'mali', 'senegal', 'kora', 'ghana', 'nigeria'), '/static/telemeta/images/covers/kora.jpg'),
        (('bali', 'indonesia', 'java', 'gamelan', 'flores'), '/static/telemeta/images/covers/bali.jpg'),
        (('arab', 'maqam', 'oud', 'middle east', 'syria', 'egypt', 'iraq'), '/static/telemeta/images/covers/maqam.jpg'),
        (('india', 'raga', 'sitar', 'south asia'), '/static/telemeta/images/covers/india.jpg'),
        (('japan', 'koto', 'shamisen', 'tokyo'), '/static/telemeta/images/covers/koto.jpg'),
        (('china', 'chinese', 'pipa', 'erhu', 'east asia'), '/static/telemeta/images/covers/china.jpg'),
        (('latin', 'ande', 'peru', 'bolivia', 'mexico', 'brazil'), '/static/telemeta/images/covers/andes.jpg'),
        (('indigenous', 'native', 'first nations', 'hopi', 'folklife'), '/static/telemeta/images/covers/nativeamerica.jpg'),
        (('europe', 'france', 'folk', 'spain', 'flamenco', 'balkan'), '/static/telemeta/images/covers/europe_folk.jpg'),
        (('archive', 'digit', 'cylinder', 'recording', 'sound'), '/static/telemeta/images/covers/fonds.jpg'),
    ]
    enriched_entries = []
    for idx, e in enumerate(filtered):
        ec = dict(e)
        txt = (e.get('title', '') + ' ' + e.get('summary', '') + ' ' + e.get('source', '')).lower()
        img = None
        for kws, url in _KW_IMG:
            if any(k in txt for k in kws):
                img = url
                break
        ec['image'] = img or _FEED_COVERS[idx % len(_FEED_COVERS)]
        enriched_entries.append(ec)

    return render(request, 'telemeta/research_feed.html', {
        'entries': enriched_entries,
        'total_entries': len(entries),
        'categories': categories,
        'selected_cat': selected_cat,
        'sources': LIVE_RSS_SOURCES,
        'newsletters': NEWSLETTERS_AND_GROUPS,
        'archive_stats': {
            'items': MediaItem.objects.count(),
            'collections': MediaCollection.objects.count(),
            'countries': Location.objects.filter(type=Location.COUNTRY).count(),
        },
    })


def guide_view(request):
    """Using Telemeta: Methodology, CREM-CNRS Vision, Acoustic Workbench Manual & API Guide."""
    return render(request, 'telemeta/guide.html', {
        'policy': get_access_policy(),
        'items_count': MediaItem.objects.count(),
        'collections_count': MediaCollection.objects.count(),
    })


def members_access_view(request):
    """Members-Only Access Portal: Member Sign In, Register Account & Toggle Members-Only Gate."""
    policy = get_access_policy()
    next_url = request.GET.get('next') or request.POST.get('next') or '/'

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'login_member':
            username = (request.POST.get('username') or '').strip()
            password = request.POST.get('password') or ''
            user = authenticate(request, username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f'Welcome back, {user.get_full_name() or user.username}!')
                dest = next_url if next_url and next_url not in ('/members/', '/members') else f'/members/profile/{user.username}/'
                return redirect(dest)
            messages.error(request, 'Invalid username or password. Please try again.')

        elif action == 'toggle_policy':
            new_state = request.POST.get('members_only') == '1'
            notice = request.POST.get('notice')
            if new_state and not (request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser)):
                messages.error(request, 'Please sign in as an administrator (e.g. sidy_seye) before enabling Members-Only Mode.')
                return redirect('telemeta-members')
            policy = save_access_policy(new_state, notice=notice)
            state_txt = 'Members-Only (Private Archive)' if policy['members_only'] else 'Open Public Access'
            messages.success(request, f'Archive access policy updated to: {state_txt}.')
            return redirect('telemeta-members')

        elif action == 'register_member':
            username = (request.POST.get('username') or '').strip()
            email = (request.POST.get('email') or '').strip()
            password = (request.POST.get('password') or '').strip()
            if not username or len(password) < 6:
                messages.error(request, 'Please provide a username and a password of at least 6 characters.')
            elif User.objects.filter(username=username).exists():
                messages.error(request, f'Username "{username}" is already taken.')
            else:
                user = User.objects.create_user(username=username, email=email, password=password)
                login(request, user)
                messages.success(request, f'Welcome, {username}! Your Telemeta researcher membership is active.')
                return redirect(next_url)

    member_count = User.objects.count()
    return render(request, 'telemeta/members.html', {
        'policy': policy,
        'next_url': next_url,
        'member_count': member_count,
        'recent_members': User.objects.order_by('-date_joined')[:8],
    })


def _newsletter_path():
    import os
    from django.conf import settings
    return os.path.join(getattr(settings, 'BASE_DIR', '.'), 'data', 'newsletter_subscriptions.json')


def _load_newsletter_subs():
    import json, os
    path = _newsletter_path()
    try:
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def _save_newsletter_subs(subs):
    import json, os
    path = _newsletter_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(subs, f, indent=2)


def _newsletter_template_path():
    import os
    from django.conf import settings
    return os.path.join(getattr(settings, 'BASE_DIR', '.'), 'data', 'newsletter_template.json')


def _load_newsletter_template():
    import json, os
    default = {
        'issue_number': 'Issue #04 · December 2026',
        'subject': 'Telemeta 2.0 Dispatch: Archival Polyphonies, Groove Theory & New Recordings',
        'subtitle': 'Curated by HHDC-PARIS & CREM-CNRS Sound Archive Network',
        'banner_cover': '/static/telemeta/images/covers/bali.jpg',
        'editorial_intro': (
            'Welcome to this edition of the Telemeta Ethnomusicology Newsletter. '
            'This month we highlight newly indexed Flores/Manggarai vocal duos, historic 1931 '
            'Cairo Congress Maqam recordings, and expanded Hornbostel–Sachs instrument documentation.'
        ),
        'spotlight_note': (
            'Compare the interlocking rhythmic cycles of Balinese Gamelan Anklung with 1968 Guinea '
            'idiophone polyphony inside the Acoustic Workbench using the new Onsets/IOI and Scale (cents) graphers.'
        ),
        'closing_note': (
            'Reply directly via the Telemeta Research Network or join a collaborative Workspace to '
            'share ELAN (.eaf) timecoded annotations with fellow archivists and scholars.'
        ),
    }
    path = _newsletter_template_path()
    try:
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, dict):
                    default.update(data)
    except Exception:
        pass
    return default


def _save_newsletter_template(tpl):
    import json, os
    path = _newsletter_template_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(tpl, f, indent=2)


def newsletter_view(request):
    """Members-only Telemeta Newsletter subscription management & editable dispatch model."""
    subs = _load_newsletter_subs()
    nl_template = _load_newsletter_template()
    cover_choices = [
        ('/static/telemeta/images/covers/bali.jpg', 'Bali Gamelan'),
        ('/static/telemeta/images/covers/kora.jpg', 'Mali Kora'),
        ('/static/telemeta/images/covers/maqam.jpg', 'Arabic Oud / Maqam'),
        ('/static/telemeta/images/covers/damascus.jpg', 'Damascus Umayyad Courtyard'),
        ('/static/telemeta/images/covers/flores.jpg', 'Flores Manggarai Dance'),
        ('/static/telemeta/images/covers/vietnam.jpg', 'Vietnam Cham Ceremony'),
        ('/static/telemeta/images/covers/spain.jpg', 'Andalusian Flamenco'),
        ('/static/telemeta/images/covers/india.jpg', 'India Sitar & Raga'),
        ('/static/telemeta/images/covers/fonds.jpg', 'Archival Tape & Field Kit'),
    ]
    user_sub = {'email': '', 'weekly': True, 'monthly': True, 'new_content': True}
    if request.user.is_authenticated:
        saved = subs.get(request.user.username)
        if saved:
            user_sub = saved
        else:
            user_sub['email'] = request.user.email or f'{request.user.username}@telemeta.local'

        if request.method == 'POST':
            action = request.POST.get('action', 'save')
            if action == 'save_template':
                nl_template = {
                    'issue_number': (request.POST.get('issue_number') or nl_template['issue_number']).strip(),
                    'subject': (request.POST.get('subject') or nl_template['subject']).strip(),
                    'subtitle': (request.POST.get('subtitle') or nl_template['subtitle']).strip(),
                    'banner_cover': (request.POST.get('banner_cover') or nl_template['banner_cover']).strip(),
                    'editorial_intro': (request.POST.get('editorial_intro') or '').strip(),
                    'spotlight_note': (request.POST.get('spotlight_note') or '').strip(),
                    'closing_note': (request.POST.get('closing_note') or '').strip(),
                }
                _save_newsletter_template(nl_template)
                messages.success(request, 'Newsletter model updated and saved to live preview.')
                return redirect('telemeta-newsletter')
            elif action == 'unsubscribe_all':
                user_sub = {
                    'email': (request.POST.get('email') or user_sub['email']).strip(),
                    'weekly': False,
                    'monthly': False,
                    'new_content': False,
                }
                subs[request.user.username] = user_sub
                _save_newsletter_subs(subs)
                messages.success(request, 'You have been unsubscribed from all Telemeta newsletters.')
                return redirect('telemeta-newsletter')
            else:
                user_sub = {
                    'email': (request.POST.get('email') or user_sub['email']).strip(),
                    'weekly': request.POST.get('weekly') == '1',
                    'monthly': request.POST.get('monthly') == '1',
                    'new_content': request.POST.get('new_content') == '1',
                }
                subs[request.user.username] = user_sub
                _save_newsletter_subs(subs)
                messages.success(request, 'Your Telemeta newsletter preferences have been saved.')
                return redirect('telemeta-newsletter')

    active_subscribers = sum(
        1 for v in subs.values() if v.get('weekly') or v.get('monthly') or v.get('new_content')
    )
    return render(request, 'telemeta/newsletter.html', {
        'sub': user_sub,
        'nl_template': nl_template,
        'cover_choices': cover_choices,
        'subscriber_count': active_subscribers,
        'items_count': MediaItem.objects.count(),
        'latest_items': MediaItem.objects.sound_public().select_related('location').order_by('-id')[:6],
    })

