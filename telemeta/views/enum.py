from telemeta.views.core import *
import telemeta.models


class EnumView(object):
    enu = []

    def __init__(self):
        self.enu = []

    def __get_admin_context_vars(self):
        return {"enumerations": self.__get_enumerations_list()}

    def enumerations(self, request):
        return render(request, 'telemeta/enumerations.html', self.__get_admin_context_vars())

    def enumeration(self, request, enumeration_id):
        atr = ""

        enumeration = self.__get_enumeration(enumeration_id)
        if enumeration is None or getattr(enumeration, 'admin', None) == "True":
            raise Http404
        vars = self.__get_admin_context_vars()
        vars["enumeration_id"] = enumeration._meta.model_name
        vars["enumeration_name"] = enumeration._meta.verbose_name
        vars["enumeration_values"] = enumeration.objects.all()
        vars["enumeration_support"] = ""
        vars["enumeration_count"] = []
        f = [field.name for field in MediaCollection._meta.get_fields()]
        for field in f:
            if field in enumeration._meta.db_table.replace(" ", "_"):
                atr = field
        if enumeration._meta.db_table.replace(" ", "_") == "context_keywords":
            vars["enumeration_support"] = "Item"
            vars["enumeration_count"] = self.__getCountKeyWord(vars["enumeration_values"])
        else:
            if atr == "":
                vars["enumeration_support"] = "Item"
                vars["enumeration_count"] = self.__getCountItem(enumeration, vars["enumeration_values"])
            else:
                vars["enumeration_support"] = "Collection"
                vars["enumeration_count"] = self.__getCountColl(vars["enumeration_values"], atr)

        return render(request, 'telemeta/enumeration.html', vars)

    def __get_enumerations_list(self):
        from django.apps import apps
        app = apps.get_app_config('telemeta')
        models = app.get_models()
        enumerations = []
        for model in models:
            if issubclass(model, Enumeration):
                enumeration_property = EnumerationProperty.objects.filter(
                    enumeration_name=model._meta.model_name
                ).first()
                if enumeration_property is None or (
                    not enumeration_property.is_hidden and not enumeration_property.is_admin
                ):
                    enumerations.append({"name": str(model._meta.verbose_name),
                                         "id": model._meta.model_name})
        enumerations.sort(key=lambda obj: obj['name'].lower())
        return enumerations

    def __get_enumeration(self, id):
        from django.apps import apps
        app = apps.get_app_config('telemeta')
        for model in app.get_models():
            if model._meta.model_name == id:
                return model
        return None

    def __getCountColl(self, values, atr):
        c = []
        for enum in values:
            lookup = "%s__exact" % atr
            c.append(MediaCollection.objects.filter(**{lookup: enum.__getattribute__("id")}).count())
        c.reverse()
        return c

    def __getCountItem(self, enumeration, values):
        c = []
        atr = ""
        f = MediaItem._meta.get_all_field_names()
        for field in f:
            if field in enumeration._meta.db_table.replace(" ", "_"):
                atr = field;
        for enum in values:
            lookup = "%s__exact" % atr
            c.append(MediaItem.objects.filter(**{lookup: enum.__getattribute__("id")}).count())
        c.reverse()
        return c

    def __getCountKeyWord(self, values):
        c = []
        atr = "keyword_id"
        for enum in values:
            lookup = "%s__exact" % atr
            c.append(MediaItemKeyword.objects.filter(**{lookup: enum.__getattribute__("id")}).count())
        c.reverse()
        return c
