# -*- coding: utf-8 -*-
"""Members-Only access gate middleware for Telemeta 2.0."""

import json
import os
from django.conf import settings
from django.shortcuts import redirect

ACCESS_CONFIG_PATH = os.path.join(
    getattr(settings, 'BASE_DIR', os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    'data',
    'access_policy.json',
)

EXEMPT_PREFIXES = (
    '/login',
    '/logout',
    '/members',
    '/guide',
    '/static/',
    '/admin/',
    '/favicon.ico',
)


def get_access_policy():
    """Return dict {'members_only': bool, 'notice': str}."""
    default = {
        'members_only': False,
        'notice': 'This Telemeta research archive is restricted to registered members and academic researchers.',
    }
    try:
        if os.path.exists(ACCESS_CONFIG_PATH):
            with open(ACCESS_CONFIG_PATH, 'r', encoding='utf-8') as f:
                data = json.load(f)
                default.update(data)
    except Exception:
        pass
    return default


def save_access_policy(members_only, notice=None):
    os.makedirs(os.path.dirname(ACCESS_CONFIG_PATH), exist_ok=True)
    policy = get_access_policy()
    policy['members_only'] = bool(members_only)
    if notice is not None:
        policy['notice'] = str(notice).strip() or policy['notice']
    with open(ACCESS_CONFIG_PATH, 'w', encoding='utf-8') as f:
        json.dump(policy, f, indent=2)
    return policy


class MembersOnlyMiddleware:
    """When Members-Only mode is enabled, require authentication for archive & workbench routes."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        policy = get_access_policy()
        if policy.get('members_only') and not request.user.is_authenticated:
            path = request.path or '/'
            if not any(path.startswith(prefix) for prefix in EXEMPT_PREFIXES):
                return redirect(f'/members/?next={path}')
        return self.get_response(request)
