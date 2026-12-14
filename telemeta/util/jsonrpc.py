# -*- coding: utf-8 -*-
"""Lightweight native JSON-RPC dispatcher for Telemeta (replaces django-json-rpc)."""

import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt


class JsonRpcSite:
    def __init__(self):
        self.methods = {}

    def register(self, name, func):
        self.methods[name] = func

    @csrf_exempt
    def dispatch(self, request):
        if request.method != 'POST':
            return JsonResponse({'error': 'Method not allowed'}, status=405)
        try:
            payload = json.loads(request.body.decode('utf-8'))
        except Exception as exc:
            return JsonResponse({'id': None, 'result': None, 'error': str(exc)}, status=400)

        req_id = payload.get('id')
        method_name = payload.get('method')
        params = payload.get('params', [])

        func = self.methods.get(method_name)
        if func is None:
            return JsonResponse(
                {'id': req_id, 'result': None, 'error': f'Unknown method: {method_name}'},
                status=404,
            )

        try:
            if isinstance(params, dict):
                result = func(request, **params)
            elif isinstance(params, list):
                result = func(request, *params)
            else:
                result = func(request, params)
            return JsonResponse({'id': req_id, 'result': result, 'error': None})
        except Exception as exc:
            return JsonResponse({'id': req_id, 'result': None, 'error': str(exc)}, status=500)


jsonrpc_site = JsonRpcSite()


def jsonrpc_method(name, **kwargs):
    """Decorator registering a view/function as a JSON-RPC method."""
    def decorator(func):
        jsonrpc_site.register(name, func)
        return func
    return decorator
