# -*- coding: utf-8 -*-
"""Drop-in modern pagination templatetag replacing legacy django-bootstrap-pagination."""

from django import template
from django.utils.html import format_html, format_html_join

register = template.Library()


@register.simple_tag(takes_context=True)
def bootstrap_paginate(context, page_obj, **kwargs):
    if not page_obj or not hasattr(page_obj, 'paginator'):
        return ''
    paginator = page_obj.paginator
    if paginator.num_pages <= 1:
        return ''

    request = context.get('request')
    params = request.GET.copy() if request else {}

    def page_url(num):
        if hasattr(params, 'copy'):
            p = params.copy()
            p['page'] = num
            return '?' + p.urlencode()
        return f'?page={num}'

    items = []
    if page_obj.has_previous():
        items.append(format_html(
            '<a class="tm-page-btn" href="{}">&larr; Prev</a>',
            page_url(page_obj.previous_page_number()),
        ))

    start = max(1, page_obj.number - 3)
    end = min(paginator.num_pages, page_obj.number + 3)
    for num in range(start, end + 1):
        if num == page_obj.number:
            items.append(format_html('<span class="tm-page-btn tm-page-active">{}</span>', num))
        else:
            items.append(format_html('<a class="tm-page-btn" href="{}">{}</a>', page_url(num), num))

    if page_obj.has_next():
        items.append(format_html(
            '<a class="tm-page-btn" href="{}">Next &rarr;</a>',
            page_url(page_obj.next_page_number()),
        ))

    return format_html(
        '<nav class="tm-pagination" aria-label="Pagination">{}</nav>',
        format_html_join('', '{}', ((i,) for i in items)),
    )
