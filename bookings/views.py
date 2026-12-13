from django.conf import settings
from django.contrib import messages
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import DetailView, ListView

from accounts.mixins import (ClientRequiredMixin, ManagerRequiredMixin, TrainerOrManagerMixin)
from accounts.models import Profile, get_role
from schedule.models import Session

from . import services
from .models import Booking, BookingStatusHistory
from django.contrib.auth.mixins import LoginRequiredMixin


class BookView(ClientRequiredMixin, View):
    def post(self, request, pk):
        session = get_object_or_404(Session, pk=pk)
        try:
            services.book_session(request.user, session)
            messages.success(request, 'Вы записаны на занятие.')
        except services.BookingError as e:
            messages.error(request, str(e))
        return redirect(session)


class CancelBookingView(LoginRequiredMixin, View):
    def post(self, request, pk):
        booking = get_object_or_404(Booking, pk=pk)
        try:
            services.cancel_booking(booking, request.user)
            messages.success(request, 'Запись отменена, занятие вернулось на абонемент.')
        except services.BookingError as e:
            messages.error(request, str(e))
        # next берём из формы, но только если он ведёт на наш же сайт (защита от открытого редиректа)
        nxt = request.POST.get('next')
        if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
            return redirect(nxt)
        return redirect('bookings:my')


class MyBookingsView(ClientRequiredMixin, ListView):
    template_name = 'bookings/my_bookings.html'
    context_object_name = 'bookings'
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        qs = (Booking.objects.filter(client=self.request.user)
              .select_related('session__workout_type', 'session__trainer__user', 'membership__plan', 'review'))
        st = self.request.GET.get('status')
        if st in dict(Booking.STATUS_CHOICES):
            qs = qs.filter(status=st)
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(session__workout_type__name__icontains=q)
        return qs.order_by('-session__start')


class BookingDetailView(LoginRequiredMixin, DetailView):
    template_name = 'bookings/booking_detail.html'
    context_object_name = 'booking'

    def get_queryset(self):
        qs = Booking.objects.select_related('session__workout_type', 'session__trainer__user', 'client',
                                            'membership__plan').prefetch_related('history__changed_by')
        user, role = self.request.user, get_role(self.request.user)
        if role == Profile.ROLE_CLIENT:
            return qs.filter(client=user)                       # чужие записи не видны
        if role == Profile.ROLE_TRAINER:
            return qs.filter(session__trainer__user=user)
        return qs


class AttendanceView(TrainerOrManagerMixin, View):
    """Тренер отмечает посещаемость на своём занятии."""
    template_name = 'bookings/attendance.html'

    def _session(self, request, pk):
        s = get_object_or_404(Session.objects.select_related('workout_type', 'trainer__user'), pk=pk)
        if get_role(request.user) == Profile.ROLE_TRAINER and s.trainer.user_id != request.user.id:
            raise Http404
        return s

    def get(self, request, pk):
        s = self._session(request, pk)
        bookings = s.bookings.exclude(status=Booking.CANCELLED).select_related('client')
        return render(request, self.template_name, {'session': s, 'bookings': bookings})

    def post(self, request, pk):
        s = self._session(request, pk)
        done = 0
        for b in s.bookings.exclude(status=Booking.CANCELLED):
            value = request.POST.get(f'b{b.pk}')
            if value in ('present', 'absent'):
                try:
                    services.mark_attendance(b, value == 'present', request.user)
                    done += 1
                except services.BookingError as e:
                    messages.error(request, str(e))
                    break
        else:
            messages.success(request, f'Посещаемость сохранена ({done}).')
        return redirect('bookings:attendance', pk=s.pk)


class HistoryListView(ManagerRequiredMixin, ListView):
    """Журнал всех изменений статусов записей."""
    template_name = 'bookings/history_list.html'
    context_object_name = 'items'
    paginate_by = 20

    def get_queryset(self):
        qs = BookingStatusHistory.objects.select_related('booking__client', 'booking__session__workout_type',
                                                         'changed_by')
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(Q(booking__client__last_name__icontains=q) | Q(booking__client__username__icontains=q)
                           | Q(booking__session__workout_type__name__icontains=q))
        st = self.request.GET.get('status')
        if st in dict(Booking.STATUS_CHOICES):
            qs = qs.filter(new_status=st)
        return qs
