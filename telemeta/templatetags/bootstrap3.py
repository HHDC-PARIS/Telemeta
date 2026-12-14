# -*- coding: utf-8 -*-
"""Drop-in compatibility shim replacing legacy django-bootstrap3 templatetags."""

from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag
def bootstrap_css():
    return ''


@register.simple_tag
def bootstrap_javascript(**kwargs):
    return ''


@register.simple_tag
def bootstrap_icon(icon, **kwargs):
    return format_html('<span class="tm-icon" aria-hidden="true"></span>')


@register.simple_tag
def bootstrap_field(field, **kwargs):
    if field is None:
        return ''
    return format_html(
        '<div class="tm-field"><label for="{}">{}</label>{}{}</div>',
        field.id_for_label,
        field.label,
        field,
        format_html('<div class="tm-field-error">{}</div>', field.errors) if field.errors else '',
    )


@register.simple_tag
def bootstrap_form(form, **kwargs):
    if form is None:
        return ''
    return mark_safe(form.as_p())


@register.simple_tag
def bootstrap_button(content, button_type='submit', button_class='tm-btn tm-btn-primary', **kwargs):
    return format_html(
        '<button type="{}" class="{}">{}</button>',
        button_type,
        button_class,
        content,
    )


@register.simple_tag(takes_context=True)
def bootstrap_messages(context, *args, **kwargs):
    messages = context.get('messages')
    if not messages:
        return ''
    parts = []
    for msg in messages:
        parts.append(format_html('<div class="tm-alert tm-alert-{}">{}</div>', msg.tags or 'info', msg))
    return mark_safe(''.join(parts))
