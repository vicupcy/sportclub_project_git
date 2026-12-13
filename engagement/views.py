from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import CreateView, ListView

from accounts.mixins import ClientRequiredMixin
from bookings.models import Booking
from bookings.services import BookingError
from schedule.models import Trainer

from . import services
from .forms import ReviewForm
from .models import Favorite, Notification


class FavoriteToggleView(ClientRequiredMixin, View):
    def post(self, request, pk):
        trainer = get_object_or_404(Trainer, pk=pk)
        added = services.toggle_favorite(request.user, trainer)
        messages.success(request, f'{trainer} добавлен в избранное.' if added else f'{trainer} убран из избранного.')
        nxt = request.POST.get('next')
        if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
            return redirect(nxt)
        return redirect(trainer)


class FavoriteListView(ClientRequiredMixin, ListView):
    template_name = 'engagement/favorites.html'
    context_object_name = 'favorites'
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        return (Favorite.objects.filter(user=self.request.user)
                .select_related('trainer__user').prefetch_related('trainer__workout_types'))


class ReviewCreateView(ClientRequiredMixin, CreateView):
    form_class = ReviewForm
    template_name = 'form.html'

    def dispatch(self, request, *args, **kwargs):
        # booking ищем только среди записей текущего клиента — чужую открыть нельзя (404)
        self.booking = get_object_or_404(Booking.objects.select_related('session__trainer__user', 'session__workout_type'),
                                         pk=kwargs['pk'], client=request.user) if request.user.is_authenticated else None
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title=f'Отзыв: {self.booking.session.workout_type}, {self.booking.session.trainer}',
                   submit='Отправить отзыв')
        return ctx

    def form_valid(self, form):
        try:
            services.leave_review(self.booking, self.request.user, form.cleaned_data['rating'],
                                  form.cleaned_data['comment'])
        except BookingError as e:
            messages.error(self.request, str(e))
            return redirect('bookings:my')
        messages.success(self.request, 'Спасибо за отзыв!')
        return redirect(self.booking.session.trainer)


class NotificationListView(LoginRequiredMixin, ListView):
    template_name = 'engagement/notifications.html'
    context_object_name = 'items'
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)  # только свои уведомления


class NotificationReadView(LoginRequiredMixin, View):
    """POST: пометить прочитанными все уведомления (или одно, если передан pk)."""
    def post(self, request, pk=None):
        qs = Notification.objects.filter(user=request.user, is_read=False)
        if pk:
            qs = qs.filter(pk=pk)
        qs.update(is_read=True)
        return redirect('engagement:notifications')
