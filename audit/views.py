from django.contrib.contenttypes.models import ContentType
from django.db.models import Q
from django.views.generic import DetailView, ListView

from accounts.mixins import ManagerRequiredMixin

from .models import ChangeLog

TRACKED = ('session', 'membershipplan', 'membership')


class ChangeLogListView(ManagerRequiredMixin, ListView):
    template_name = 'audit/changelog_list.html'
    context_object_name = 'items'
    paginate_by = 20

    def get_queryset(self):
        qs = ChangeLog.objects.select_related('content_type', 'changed_by')
        model = self.request.GET.get('model')
        if model in TRACKED:
            qs = qs.filter(content_type__model=model)
        action = self.request.GET.get('action')
        if action in dict(ChangeLog.ACTION_CHOICES):
            qs = qs.filter(action=action)
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(Q(summary__icontains=q) | Q(changed_by__username__icontains=q)
                           | Q(changed_by__last_name__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        params = self.request.GET.copy()
        params.pop('page', None)
        ctx['querystring'] = params.urlencode()
        ctx['models'] = [(c.model, str(c.model_class()._meta.verbose_name).capitalize())
                         for c in ContentType.objects.filter(model__in=TRACKED)]
        ctx['actions'] = ChangeLog.ACTION_CHOICES
        return ctx


class ChangeLogDetailView(ManagerRequiredMixin, DetailView):
    """Снимок состояния и сравнение с предыдущим состоянием объекта."""
    model = ChangeLog
    template_name = 'audit/changelog_detail.html'
    context_object_name = 'entry'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['diff'] = self.object.diff()
        ctx['timeline'] = ChangeLog.objects.filter(content_type_id=self.object.content_type_id,
                                                   object_id=self.object.object_id).select_related('changed_by')
        return ctx
