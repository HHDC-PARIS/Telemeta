from django import template
from urllib.parse import quote as urlquote
from telemeta import models
from django.urls import reverse
import telemeta.models.dublincore as dc
from django.utils import html
from django import template
from django.utils.text import capfirst
from django.utils.translation import ngettext
from docutils.core import publish_parts
from django.utils.encoding import smart_str, force_str
from django.utils.safestring import mark_safe
from django import db
import re
import os
import ast
import datetime
from django.conf import settings
from django.template.defaultfilters import stringfilter
from django.template import NodeList
from telemeta.views.core import get_item_access

register = template.Library()

@register.filter
def tolist(dict):
    "Converts a simple dict into a list"
    list = []
    for k, v in dict.items():
        list.append({'name': k, 'value': v})
    return list

@register.filter
def mul(value, arg):
    "Multiply a numeric value"
    return value * arg

class TelemetaVersionNode(template.Node):
    def render(self, context):
        from telemeta import __version__
        return __version__

@register.tag
def telemeta_version(parser, token):
    "Get Telemeta version number"
    return TelemetaVersionNode()

class TelemetaUrlNode(template.Node):
    def render(self, context):
        from telemeta import __url__
        return __url__

@register.tag
def telemeta_url(parser, token):
    "Get Telemeta project homepage URL"
    return TelemetaUrlNode()

_js_escapes = (
    ('\\', '\\\\'),
    ('"', '\\"'),
    ("'", "\\'"),
    ('\n', '\\n'),
    ('\r', '\\r'),
    ('\b', '\\b'),
    ('\f', '\\f'),
    ('\t', '\\t'),
    ('\v', '\\v'),
    ('</', '<\\/'),
)
@register.filter
def escapejs(value):
    """Backslash-escapes characters for use in JavaScript strings."""
    for bad, good in _js_escapes:
        value = value.replace(bad, good)
    return value

@register.filter
def build_pattern_dict(query):
    return ast.literal_eval(query.rstrip())

@register.filter
def build_query_string(vars):
    """Build an HTTP query string out of a dict"""
    if type(vars) == dict:
      import urllib
      args = []
      for k, v in vars.items():
          if isinstance(v, db.models.Model):
              v = v.pk
          elif not isinstance(v, str):
              v = str(v)
          args.append(urlquote(k) + '=' + urlquote(v))
      return "&".join(args)
    return ''

@register.filter
def with_no_sound(vars):
    _vars = vars.copy()
    if type(_vars) == dict:
        if u'sound' in _vars:
            del _vars[u'sound']
    return _vars

@register.filter
def with_sound(vars):
    _vars = vars.copy()
    if type(_vars) == dict:
        if not 'sound' in _vars:
            _vars['sound'] = True
    return _vars


@register.filter
def code_or_id(resource):
    if resource.code:
        return resource.code
    else:
        return resource.id

@register.filter
def is_item(resource):
    return isinstance(resource, models.MediaItem)

@register.filter
def is_collection(resource):
    return isinstance(resource, models.MediaCollection)

@register.filter
def is_corpus(resource):
    return isinstance(resource, models.MediaCorpus)

@register.filter
def is_fonds(resource):
    return isinstance(resource, models.MediaFonds)

@register.filter
def is_resource(resource):
    return is_fonds(resource) or is_corpus(resource)

@register.filter
def to_dublincore(resource):
    if isinstance(resource, models.MediaItem):
        return dc.express_item(resource)
    elif isinstance(resource, models.MediaCollection):
        return dc.express_collection(resource)
    else:
        return dc.express_generic_resource(resource)

class DescriptionListFieldNode(template.Node):
    def __init__(self, model, attr, join_with = None, show_empty = False):
        self.model  = model
        self.member = attr
        self.join_with = join_with
        self.show_empty = show_empty

    def render(self, context):
        try:
            model = self.model.resolve(context)
            if isinstance(self.member, template.Variable):
                member = self.member.resolve(context)
            else:
                member = self.member
            label = html.escape(capfirst(str(model.field_label(member))))
            try:
                value = getattr(model, member)
            except AttributeError:
                value = '<ERROR: no such field>'
        except template.VariableDoesNotExist:
            label = str(self.model) + '.' + self.member
            value = '<ERROR: can\'t find variable>'

        try:
            value = value()
        except TypeError:
            pass
        if self.join_with:
            value = self.join_with.join([str(v) for v in value])
        if not value:
            value = ''
        if value or self.show_empty:
            value = html.escape(str(value))
            markup  = '<dt>%s</dt><dd>%s</dd>' % (label, value)
            return markup

        return ''

@register.tag
def dl_field(parser, token):
    cut = token.split_contents()
    join_with = None
    show_empty = False
    if len(cut) == 3:
        tag_name, model, attr = cut
    elif len(cut) == 4:
        tag_name, model, attr, arg3 = cut
        if arg3 == 'placeholder':
            show_empty = True
        else:
            raise ValueError()
    elif len(cut) >= 6:
        tag_name, model, attr, arg3, arg4, arg5  = cut[0:6]
        if arg3 == 'join' and arg4 == 'with'and arg5[0] == arg5[-1] and arg5[0] in ('"', "'"):
            join_with = arg5[1:-1]
        else:
            raise ValueError()
        if len(cut) > 6:
            if cut[6] == 'placeholder':
                show_empty = True
            else:
                raise ValueError();
    else:
        raise template.TemplateSyntaxError("%r tag: invalid arguments"
                                           % token.contents.split()[0])

    if attr[0] == attr[-1] and attr[0] in ('"', "'"):
        attr = attr[1:-1]
    else:
        attr = template.Variable(attr)
    model = template.Variable(model)
    return DescriptionListFieldNode(model, attr, join_with=join_with, show_empty=show_empty)

@register.filter
def prepend(value, prefix):
    if value:
        return str(prefix) + str(value)
    return ''

@register.simple_tag
def field_label(model, field=None):
    if isinstance(model, str):
        model = getattr(models, model)

    if not field:
        return capfirst(str(model._meta.verbose_name))

    return capfirst(str(model.field_label(field)))

@register.simple_tag
def field_value(object, member):
    value = getattr(object, member)
    try:
        value = value()
    except TypeError:
        pass
    return value

@register.filter
def is_none(value):
    return value is None

@register.filter
def resources_num(value):
    model = value.model
    count = value.count()
    label = str(count)
    if model == models.MediaItem:
        label = ngettext('%(count)d item', '%(count)d items', count) % {
            'count': count, }
    elif model == models.MediaCollection:
        label = ngettext('%(count)d collection', '%(count)d collections', count) % {
            'count': count, }

    return label

@register.filter
def split(value, sep=','):
    return value.split(sep)

@register.simple_tag
def variable_link(object, url_name, url_key):
    return reverse(url_name, args=[field_value(object, url_key)])

@register.filter
def equals(value1, value2):
    return value1 == value2

@register.filter
def render_flatpage(content):
    parsed = ""
    path = getattr(content, 'path', '')
    if isinstance(content, str):
        content = content.split("\n")

    for line in content:
        match = re.match(r'^(\.\. *(?:_[^:]*:|(?:\|\w+\|)? *image::) *)([^ ]+) *$', line)
        if match:
            directive, urlname = match.groups()
            line = directive
            try:
                i = urlname.index('telemeta-')
            except ValueError:
                i = -1
            if i == 0:
                line += reverse(urlname)
            elif urlname[:1] != '/' and urlname[:4] != 'http':
                line += reverse('telemeta-flatpage', args=[path + '/../' + urlname])
            else:
                line += urlname

        parsed += line + "\n"

    parts = publish_parts(source=smart_str(parsed), writer_name="html4css1", settings_overrides={})
    return mark_safe('<div class="rst-content">\n' + force_str(parts["html_body"]) + '</div>')

render_flatpage.is_safe = True

@register.simple_tag
def organization():
    return getattr(settings, 'TELEMETA_ORGANIZATION', 'Telemeta')

@register.simple_tag
def description():
    try:
        description = settings.TELEMETA_OAI_REPOSITORY_NAME
    except:
        description = settings.TELEMETA_DESCRIPTION
        pass
    return description

class SetVarNode(template.Node):

    def __init__(self, var_name, var_value):
        self.var_name = var_name
        self.var_value = var_value

    def render(self, context):
        try:
            value = template.Variable(self.var_value).resolve(context)
        except template.VariableDoesNotExist:
            value = ""
        context[self.var_name] = value
        return u""

@register.tag
def set_var(parser, token):
    """
        {% set <var_name>  = <var_value> %}
    """
    parts = token.split_contents()
    if len(parts) < 4:
        raise template.TemplateSyntaxError("'set' tag must be of the form:  {% set <var_name>  = <var_value> %}")
    return SetVarNode(parts[1], parts[3])

@register.simple_tag
def current_year():
    return datetime.datetime.now().strftime("%Y")

@register.filter
def html_line_break(text):
    return text.replace('\n', '<br />')

@register.simple_tag
def profile(user):
    return user.get_profile()

@register.filter
def to_string(list):
    if len(list) != 0:
        return list[0].encode('utf-8')
    else:
        return ''

@register.filter
def get_filename(object):
    if isinstance(object, unicode):
       return object.split('/')[-1]
    elif hasattr(object, 'path'):
        return object.path.split(os.sep)[-1]
    else:
        return ''

@register.filter
def get_youtube(link):
    link = link.split('&')
    if "=" in link[0]:
        ref = link[0].split('=')[1]
    else:
        ref = link[0].split('/')[-1]
    return 'http://www.youtube.com/embed/'+ref

@register.filter
def to_utf8(word):
    return word.encode('utf-8')

@register.filter
@stringfilter
def capitalize(value):
    return value.capitalize()

@register.filter
@stringfilter
def mime_to_ext(mime_type):
    return mime_type.split('/')[1]

@register.filter
@stringfilter
def mime_to_media_type(mime_type):
    if 'video' in mime_type:
        return 'Video'
    else:
        return 'Audio'

@register.simple_tag
def is_installed(app):
    return app in settings.INSTALLED_APPS

def do_ifloaded(parser, token):
    bits = token.split_contents()[1:]
    var = bits[0]
    nodelist_true = parser.parse(('else', 'endifloaded'))
    token = parser.next_token()
    if token.contents == 'else':
        nodelist_false = parser.parse(('endifloaded',))
        parser.delete_first_token()
    else:
        nodelist_false = NodeList()
    return IfLoadedNode(var, nodelist_true, nodelist_false)
register.tag('ifloaded', do_ifloaded)


class IfLoadedNode(template.Node):
    def __init__(self, var, nodelist_true, nodelist_false=None):
        self.nodelist_true, self.nodelist_false = nodelist_true, nodelist_false
        self.var = var

    def __repr__(self):
        return '<IfLoaded node>'

    def __iter__(self):
        for node in self.nodelist_true:
            yield node
        for node in self.nodelist_false:
            yield node

    def get_nodes_by_type(self, nodetype):
        nodes = []
        if isinstance(self, nodetype):
            nodes.append(self)
        nodes.extend(self.nodelist_true.get_nodes_by_type(nodetype))
        nodes.extend(self.nodelist_false.get_nodes_by_type(nodetype))
        return nodes

    def render(self, context):
        for app in settings.INSTALLED_APPS:
            if str(app) == str(self.var):
                return self.nodelist_true.render(context)
        return self.nodelist_false.render(context)


@register.filter
def has_access(user, item):
    return get_item_access(item, user)

@register.filter
def get_attr(obj, val):
    return getattr(obj, val)

@register.simple_tag
def logo_url():
    static_url = getattr(settings, 'STATIC_URL', '/static/')
    return getattr(settings, 'TELEMETA_LOGO', static_url + '/telemeta/images/logo_telemeta_2.png')

@register.simple_tag
def settings_value(name):
    return getattr(settings, name, "")


def _pick_cover(pool, obj, base, v):
    key = str(getattr(obj, 'code', '') or getattr(obj, 'public_id', '') or getattr(obj, 'pk', '') or getattr(obj, 'title', '') or '')
    idx = sum((i + 1) * ord(ch) for i, ch in enumerate(key)) % len(pool)
    return base + pool[idx] + v


@register.filter
def cover_image(obj):
    """Return a diverse, region-authentic archival photograph URL for any Fonds, Corpus, Collection, Item, or Instrument."""
    static_url = getattr(settings, 'STATIC_URL', '/static/')
    base = static_url.rstrip('/') + '/telemeta/images/covers/'
    v = '?v=16'
    if obj is None:
        return base + 'fonds.jpg' + v

    # Check if the object has an attached image in related media
    try:
        for rel in getattr(obj, 'related', []).all():
            if rel.file and any(str(rel.file.name).lower().endswith(ext) for ext in ('.jpg', '.jpeg', '.png', '.webp')):
                return rel.file.url
    except Exception:
        pass

    cls_name = obj.__class__.__name__.lower()
    text = ' '.join([
        str(getattr(obj, 'code', '') or ''),
        str(getattr(obj, 'title', '') or ''),
        str(getattr(obj, 'name', '') or ''),
        str(getattr(obj, 'location', '') or ''),
    ]).lower()

    # Exact regional / tradition pools (all verified on disk in telemeta/static/telemeta/images/covers/)
    if any(k in text for k in ('hopi',)):
        return _pick_cover(['hopi_arizona.jpg', 'nativeamerica.jpg'], obj, base, v)
    if any(k in text for k in ('omaha', 'hon\'hewachi')):
        return _pick_cover(['omaha_plains.jpg', 'nativeamerica.jpg'], obj, base, v)
    if any(k in text for k in ('thompson', 'canada')):
        return _pick_cover(['canada_indigenous.jpg', 'nativeamerica.jpg'], obj, base, v)
    if any(k in text for k in ('united states', 'americas', 'indian')):
        return _pick_cover(['hopi_arizona.jpg', 'omaha_plains.jpg', 'canada_indigenous.jpg', 'nativeamerica.jpg'], obj, base, v)
    if any(k in text for k in ('greece', 'greek', 'kalamatianos', 'fevgo')):
        return _pick_cover(['greece_folk.jpg', 'europe_folk.jpg'], obj, base, v)
    if any(k in text for k in ('romania', 'colind')):
        return _pick_cover(['romania_folk.jpg', 'europe_folk.jpg'], obj, base, v)
    if any(k in text for k in ('ukrain', 'vesna')):
        return _pick_cover(['ukraine_folk.jpg', 'europe_folk.jpg'], obj, base, v)
    if any(k in text for k in ('germany', 'minka')):
        return _pick_cover(['germany_folk.jpg', 'europe_folk.jpg'], obj, base, v)
    if any(k in text for k in ('poland', 'horachmim', '1909')):
        return _pick_cover(['poland_folk.jpg', 'chant.jpg'], obj, base, v)
    if any(k in text for k in ('egypt', 'cairo', 'nile', 'common_eg', 'commons_eg')):
        return _pick_cover(['egypt_cairo.jpg', 'egypt_oud.jpg', 'egypt_qanun.jpg'], obj, base, v)
    if any(k in text for k in ('damas', 'syria', 'syrie', 'muezzin')):
        return _pick_cover(['damascus.jpg', 'syria_oud.jpg'], obj, base, v)
    if any(k in text for k in ('tunisi', 'mezm', 'derwisch', 'maghreb')):
        return _pick_cover(['tunisia.jpg', 'tunisia_malouf.jpg', 'egypt_oud.jpg'], obj, base, v)
    if any(k in text for k in ('maqam', 'iraq', 'oud', 'arab', 'sika', 'baghdad', 'middle', 'mena')):
        return _pick_cover(['maqam.jpg', 'egypt_oud.jpg', 'egypt_qanun.jpg', 'syria_oud.jpg'], obj, base, v)
    if any(k in text for k in ('china', 'chine', 'kun ch', 'hsi-pi', 'pang-ts', 'pipa', 'guqin', '1934_006')):
        return _pick_cover(['china.jpg', 'china_opera.jpg', 'china_beijing_opera.jpg', 'china_guqin.jpg', 'china_pipa.jpg'], obj, base, v)
    if any(k in text for k in ('oiwake', 'hokkaido', 'matsumae', 'shamisen', 'nag-uta', 'ha-uta', 'urashima', 'umenimo', 'shinnai')):
        return _pick_cover(['oiwake.jpg', 'japan_shamisen.jpg', 'japan_kabuki.jpg', 'japan_shakuhachi.jpg', 'japan_gagaku.jpg'], obj, base, v)
    if any(k in text for k in ('koto', 'japan', 'japon', 'jp', 'kyoto', 'sakura', 'hauta')):
        return _pick_cover(['koto.jpg', 'japan_shamisen.jpg', 'japan_shakuhachi.jpg', 'japan_gagaku.jpg', 'japan_kabuki.jpg'], obj, base, v)
    if any(k in text for k in ('tana', 'manggarai', 'ngada', 'flores', '2000_008')):
        return _pick_cover(['flores.jpg', 'flores_village.jpg', 'flores_landscape.jpg', 'indonesia_angklung.jpg', 'indonesia_wayang.jpg'], obj, base, v)
    if any(k in text for k in ('bali', 'djang', 'legong', 'kebiar', 'anklung', 'pengètjèt', 'seléndero')):
        return _pick_cover(['bali.jpg', 'bali_dance.jpg', 'indonesia_bali_2.jpg', 'indonesia_angklung.jpg', 'indonesia_wayang.jpg', 'java_gamelan.jpg'], obj, base, v)
    if any(k in text for k in ('java', 'jogjakarta', 'kraton', 'slendro', 'pelog', 'sundanes', 'gamelan', 'indonesia', '1932_006_008')):
        return _pick_cover(['java_gamelan.jpg', 'java_kraton.jpg', 'indonesia_gamelan_2.jpg', 'indonesia_lombok.jpg', 'indonesia_wayang.jpg', 'indonesia_angklung.jpg', 'bali.jpg', 'bali_dance.jpg'], obj, base, v)
    if any(k in text for k in ('vietnam', 'viet nam', 'cham', 'pô', '2001_008', 'orsht')):
        return _pick_cover(['vietnam.jpg', 'vietnam_danbau.jpg'], obj, base, v)
    if any(k in text for k in ('flûte', 'flute')) and any(k in text for k in ('cameroon', 'cameroun', '1946_001')):
        return _pick_cover(['cameroon_flute.jpg', 'cameroon_landscape.jpg'], obj, base, v)
    if any(k in text for k in ('cameroon', 'cameroun', 'yaake', '2000_005', '1946_001')):
        return _pick_cover(['cameroon.jpg', 'cameroon_drums.jpg', 'cameroon_flute.jpg', 'cameroon_landscape.jpg', 'africa_balafon.jpg', 'africa_djembe.jpg', 'africa_mbira.jpg'], obj, base, v)
    if any(k in text for k in ('india', 'inde', 'raga', 'rāga', 'ragā', 'sitar', 'bhairav', 'bilāval', 'south_asia', 'south asia')):
        return _pick_cover(['india.jpg', 'india_sitar.jpg', 'india_tabla.jpg', 'india_vina.jpg'], obj, base, v)
    if any(k in text for k in ('spain', 'espagne', 'flamenco', 'granadina', 'fandanguillo', 'guajira', 'andalus')):
        return _pick_cover(['spain.jpg', 'spain_flamenco.jpg', 'spain_seville.jpg', 'spain_cordoba.jpg'], obj, base, v)
    if any(k in text for k in ('iran', 'persian', 'setar', 'santur')):
        return _pick_cover(['iran.jpg', 'iran_santur.jpg'], obj, base, v)
    if any(k in text for k in ('bolivia', 'quechua', 'cochabamba')):
        return _pick_cover(['bolivia_quechua.jpg', 'andes.jpg'], obj, base, v)
    if any(k in text for k in ('peru', 'ande', 'charango', 'quena', 'americas', 'brazil', 'mexico')):
        return _pick_cover(['peru_panpipe.jpg', 'andes.jpg', 'bolivia_quechua.jpg'], obj, base, v)
    if any(k in text for k in ('guinea', 'guinée', 'idiophone', 'sonnailles', '1968_012', 'fieldwork')):
        return _pick_cover(['guinea.jpg', 'africa_balafon.jpg', 'africa_djembe.jpg'], obj, base, v)
    if any(k in text for k in ('hungary', 'hongrie', 'csenki', '1964_013')):
        return _pick_cover(['hungary.jpg', 'europe_folk.jpg'], obj, base, v)
    if any(k in text for k in ('breton', 'gavotte', 'finistere', 'finistère', 'fest-noz', 'france', 'fr_')):
        return _pick_cover(['breton.jpg'], obj, base, v)
    if any(k in text for k in ('chant', 'liturgical', 'europe')):
        return _pick_cover(['chant.jpg', 'europe_folk.jpg', 'poland_folk.jpg'], obj, base, v)
    if any(k in text for k in ('griot', 'segou', 'mali_002')):
        return _pick_cover(['griot.jpg', 'mali_niger.jpg', 'africa_balafon.jpg'], obj, base, v)
    if any(k in text for k in ('mali', 'kora', 'africa', 'bamako', 'duga')):
        return _pick_cover(['kora.jpg', 'mali_niger.jpg', 'africa_balafon.jpg', 'africa_djembe.jpg'], obj, base, v)
    if 'world' in text:
        return _pick_cover(['india_vina.jpg', 'indonesia_angklung.jpg', 'africa_mbira.jpg'], obj, base, v)
    if 'fonds' in cls_name or 'crem' in text:
        return _pick_cover(['fonds.jpg', 'java_kraton.jpg', 'spain_cordoba.jpg'], obj, base, v)
    return base + 'corpus.jpg' + v


@register.filter
def saved_by(item, user):
    """True when *user* bookmarked *item* in Saved Recordings."""
    if not getattr(user, 'is_authenticated', False) or item is None:
        return False
    from telemeta.models import SavedRecording
    return SavedRecording.objects.filter(user=user, item=item).exists()
