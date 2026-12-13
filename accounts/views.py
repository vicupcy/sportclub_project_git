from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.conf import settings
from django.db.models import Count, Q
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, ListView, UpdateView

from bookings.models import Booking
from memberships.models import Membership
from schedule.models import Session

from .forms import ProfileForm, RegisterForm
from .mixins import ManagerRequiredMixin
from .models import Profile, get_role


class RegisterView(CreateView):
    form_class = RegisterForm
    template_name = 'accounts/register.html'
    success_url = reverse_lazy('accounts:dashboard')

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect('accounts:dashboard')
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        user = form.save()
        login(self.request, user)
        messages.success(self.request, 'Добро пожаловать в клуб! Профиль создан.')
        return redirect(self.success_url)


@login_required
def dashboard(request):
    """Личный кабинет: содержимое зависит от роли."""
    role = get_role(request.user)
    now = timezone.now()
    ctx = {'role': role}
    if role == Profile.ROLE_CLIENT:
        ctx['memberships'] = (Membership.objects.filter(client=request.user)
                              .select_related('plan').order_by('-purchased_at')[:5])
        ctx['active_membership'] = Membership.active_for(request.user).first()
        ctx['upcoming'] = (Booking.objects.filter(client=request.user, status=Booking.BOOKED,
                                                  session__start__gte=now)
                           .select_related('session__workout_type', 'session__trainer__user')
                           .order_by('session__start')[:5])
        stats = Booking.objects.filter(client=request.user).aggregate(
            attended=Count('id', filter=Q(status=Booking.ATTENDED)),
            missed=Count('id', filter=Q(status=Booking.MISSED)),
        )
        ctx['stats'] = stats
    elif role == Profile.ROLE_TRAINER:
        sessions = (Session.objects.filter(trainer__user=request.user, is_cancelled=False)
                    .select_related('workout_type').with_load())
        ctx['upcoming_sessions'] = sessions.filter(start__gte=now).order_by('start')[:8]
        ctx['past_sessions'] = sessions.filter(start__lt=now).order_by('-start')[:5]
    else:
        ctx['clients_count'] = Profile.objects.filter(role=Profile.ROLE_CLIENT).count()
        ctx['active_memberships'] = Membership.objects.filter(status=Membership.ACTIVE).count()
        ctx['today_sessions'] = (Session.objects.filter(start__date=timezone.localdate(), is_cancelled=False)
                                 .select_related('workout_type', 'trainer__user').with_load().order_by('start'))
    return render(request, 'accounts/dashboard.html', ctx)


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    form_class = ProfileForm
    template_name = 'form.html'
    success_url = reverse_lazy('accounts:dashboard')
    extra_context = {'title': 'Мой профиль', 'submit': 'Сохранить', 'multipart': True}

    def get_object(self, queryset=None):
        get_role(self.request.user)  # гарантируем наличие профиля
        return self.request.user.profile

    def form_valid(self, form):
        messages.success(self.request, 'Профиль обновлён.')
        return super().form_valid(form)


class ClientListView(ManagerRequiredMixin, ListView):
    template_name = 'accounts/clients.html'
    context_object_name = 'clients'
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        qs = (Profile.objects.filter(role=Profile.ROLE_CLIENT).select_related('user')
              .annotate(visits=Count('user__bookings', filter=Q(user__bookings__status=Booking.ATTENDED)),
                        misses=Count('user__bookings', filter=Q(user__bookings__status=Booking.MISSED)))
              .order_by('user__last_name', 'user__first_name'))
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(Q(user__first_name__icontains=q) | Q(user__last_name__icontains=q)
                           | Q(user__username__icontains=q) | Q(phone__icontains=q))
        return qs
