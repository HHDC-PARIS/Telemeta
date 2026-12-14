# -*- coding: utf-8 -*-
"""Drop-in compatibility shim replacing legacy sorl.thumbnail templatetag."""

from django import template

register = template.Library()


class SimpleThumbnailNode(template.Node):
    def __init__(self, file_var, as_var, nodelist):
        self.file_var = template.Variable(file_var)
        self.as_var = as_var
        self.nodelist = nodelist

    def render(self, context):
        try:
            file_obj = self.file_var.resolve(context)
        except template.VariableDoesNotExist:
            return ''
        if not file_obj:
            return ''
        with context.push(**{self.as_var: file_obj}):
            return self.nodelist.render(context)


@register.tag
def thumbnail(parser, token):
    bits = token.split_contents()
    file_var = bits[1]
    as_var = bits[-1] if len(bits) >= 4 and bits[-2] == 'as' else 'im'
    nodelist = parser.parse(('endthumbnail',))
    parser.delete_first_token()
    return SimpleThumbnailNode(file_var, as_var, nodelist)
