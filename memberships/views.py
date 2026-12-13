from django.conf import settings
from django.contrib import messages
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from accounts.mixins import ClientRequiredMixin, ManagerRequiredMixin
from accounts.models import Profile, get_role
from bookings.services import BookingError
from schedule.views import ProtectedDeleteMixin

from .forms import MembershipFilterForm, PlanForm
from .models import Membership, MembershipPlan
from .services import expire_memberships, purchase_membership

from audit.models import ChangeLog
from audit.services import record


class PlanListView(ListView):
    template_name = 'memberships/plan_list.html'
    context_object_name = 'plans'
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        qs = MembershipPlan.objects.prefetch_related('workout_types')
        if get_role(self.request.user) != Profile.ROLE_MANAGER:
            qs = qs.filter(is_active=True)
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q))
        max_price = self.request.GET.get('max_price', '')
        if max_price.isdigit():
            qs = qs.filter(price__lte=max_price)
        return qs.order_by(self.request.GET.get('sort') if self.request.GET.get('sort') in
                           ('price', '-price', 'visits_limit', 'duration_days') else 'price')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['role'] = get_role(self.request.user)
        return ctx


class PlanCreateView(ManagerRequiredMixin, CreateView):
    model = MembershipPlan
    form_class = PlanForm
    template_name = 'form.html'
    success_url = reverse_lazy('memberships:plan_list')
    extra_context = {'title': 'Новый тариф', 'submit': 'Создать тариф'}

    def form_valid(self, form):
        response = super().form_valid(form)
        record(self.object, ChangeLog.CREATED, self.request.user, f'Создан тариф «{self.object}»')
        return response


class PlanUpdateView(ManagerRequiredMixin, UpdateView):
    model = MembershipPlan
    form_class = PlanForm
    template_name = 'form.html'
    success_url = reverse_lazy('memberships:plan_list')
    extra_context = {'title': 'Редактирование тарифа', 'submit': 'Сохранить'}

    def form_valid(self, form):
        response = super().form_valid(form)
        record(self.object, ChangeLog.UPDATED, self.request.user,
               f'Изменён тариф «{self.object}»: ' + ', '.join(form.changed_data))
        return response


class PlanDeleteView(ManagerRequiredMixin, ProtectedDeleteMixin, DeleteView):
    model = MembershipPlan
    success_url = reverse_lazy('memberships:plan_list')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['title'] = f'Удалить тариф «{self.object}»?'
        ctx['hint'] = 'Если тариф уже покупали, удалить его нельзя — снимите галочку «Доступен для покупки».'
        return ctx


class PurchaseView(ClientRequiredMixin, View):
    def post(self, request, pk):
        plan = get_object_or_404(MembershipPlan, pk=pk)
        try:
            m = purchase_membership(request.user, plan)
        except BookingError as e:
            messages.error(request, str(e))
            return redirect('memberships:plan_list')
        messages.success(request, f'Абонемент «{plan}» оформлен до {m.end_date:%d.%m.%Y}.')
        return redirect('memberships:my')


class MyMembershipsView(ClientRequiredMixin, ListView):
    template_name = 'memberships/my_memberships.html'
    context_object_name = 'memberships'
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        expire_memberships()
        qs = Membership.objects.filter(client=self.request.user).select_related('plan')
        st = self.request.GET.get('status')
        return qs.filter(status=st) if st in dict(Membership.STATUS_CHOICES) else qs


class MembershipListView(ManagerRequiredMixin, ListView):
    template_name = 'memberships/membership_list.html'
    context_object_name = 'memberships'
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        expire_memberships()
        self.form = MembershipFilterForm(self.request.GET or None)
        qs = Membership.objects.select_related('plan', 'client')
        if self.form.is_valid():
            d = self.form.cleaned_data
            if d.get('q'):
                qs = qs.filter(Q(client__last_name__icontains=d['q']) | Q(client__first_name__icontains=d['q'])
                               | Q(client__username__icontains=d['q']))
            if d.get('status'):
                qs = qs.filter(status=d['status'])
            if d.get('plan'):
                qs = qs.filter(plan=d['plan'])
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['filter_form'] = self.form
        params = self.request.GET.copy()
        params.pop('page', None)
        ctx['querystring'] = params.urlencode()
        return ctx


class MembershipCancelView(ManagerRequiredMixin, View):
    def post(self, request, pk):
        m = get_object_or_404(Membership, pk=pk)
        if m.status == Membership.ACTIVE:
            m.status = Membership.CANCELLED
            m.save(update_fields=['status'])
            record(m, ChangeLog.STATUS, request.user, 'Абонемент аннулирован менеджером')
            messages.success(request, 'Абонемент аннулирован.')
        return redirect('memberships:all')
