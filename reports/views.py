from datetime import timedelta

from django.db.models import Avg, Count, ExpressionWrapper, F, FloatField, Q, Sum
from django.db.models.functions import TruncMonth
from django.http import Http404
from django.utils import timezone
from django.views.generic import RedirectView, TemplateView

from accounts.mixins import ManagerRequiredMixin
from accounts.models import Profile
from bookings.models import Booking
from memberships.models import Membership
from schedule.models import Session, Trainer, WorkoutType

from .forms import PeriodForm


class ReportView(ManagerRequiredMixin, TemplateView):
    template_name = 'reports/dashboard.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        today = timezone.localdate()
        form = PeriodForm(self.request.GET or None)
        if form.is_valid():
            d_from, d_to = form.cleaned_data['date_from'], form.cleaned_data['date_to']
        else:
            d_from, d_to = today - timedelta(days=90), today
            form = PeriodForm()
        ctx['form'] = form
        ctx['d_from'], ctx['d_to'] = d_from, d_to

        memberships = Membership.objects.filter(purchased_at__date__range=(d_from, d_to))
        ctx['totals'] = memberships.aggregate(revenue=Sum('price_paid'), sold=Count('id'),
                                              avg_check=Avg('price_paid'))
        ctx['clients_count'] = Profile.objects.filter(role=Profile.ROLE_CLIENT).count()

        revenue = list(memberships.annotate(month=TruncMonth('purchased_at'))
                       .values('month').annotate(total=Sum('price_paid'), n=Count('id')).order_by('month'))
        mx = max((r['total'] for r in revenue), default=0) or 1
        for r in revenue:
            r['pct'] = int(r['total'] * 100 / mx)
        ctx['revenue_by_month'] = revenue

        plans = list(memberships.values('plan__name').annotate(n=Count('id'), total=Sum('price_paid'))
                     .order_by('-total'))
        ctx['plans_sales'] = plans

        in_period = Q(sessions__start__date__range=(d_from, d_to), sessions__is_cancelled=False)
        ctx['popular_types'] = (WorkoutType.objects
                                .annotate(bookings_n=Count('sessions__bookings',
                                                           filter=in_period & ~Q(sessions__bookings__status='cancelled')))
                                .filter(bookings_n__gt=0).order_by('-bookings_n')[:8])

        sessions_period = Session.objects.filter(start__date__range=(d_from, d_to), is_cancelled=False)
        ctx['trainer_load'] = (Trainer.objects.select_related('user')
                               .annotate(sessions_n=Count('sessions', filter=Q(sessions__in=sessions_period),
                                                          distinct=True),
                                         visits=Count('sessions__bookings',
                                                      filter=Q(sessions__in=sessions_period,
                                                               sessions__bookings__status='attended')))
                               .order_by('-visits'))

        ctx['fill_rate'] = (sessions_period.with_load().filter(start__lt=timezone.now())
                            .aggregate(avg=Avg(ExpressionWrapper(F('booked') * 100.0 / F('capacity'),
                                                                 output_field=FloatField()))))['avg']

        ctx['status_counts'] = {row['status']: row['n'] for row in
                                Membership.objects.values('status').annotate(n=Count('id'))}
        ctx['expiring'] = (Membership.objects.filter(status=Membership.ACTIVE,
                                                     end_date__range=(today, today + timedelta(days=7)))
                           .select_related('client', 'plan').order_by('end_date'))

        ctx['top_clients'] = (Profile.objects.filter(role=Profile.ROLE_CLIENT)
                              .select_related('user')
                              .annotate(total=Count('user__bookings',
                                                    filter=Q(user__bookings__session__start__date__range=(d_from, d_to))
                                                    & ~Q(user__bookings__status='cancelled')),
                                        visits=Count('user__bookings',
                                                     filter=Q(user__bookings__session__start__date__range=(d_from, d_to),
                                                              user__bookings__status='attended')))
                              .filter(total__gt=0).order_by('-visits')[:10])
        ctx['top_clients'] = list(ctx['top_clients'])
        for c in ctx['top_clients']:
            c.rate = round(c.visits * 100 / c.total) if c.total else 0
        # рейтинг тренеров по отзывам клиентов (Avg + Count по связанной модели Review)
        ctx['rated_trainers'] = (Trainer.objects.select_related('user')
                                 .annotate(avg=Avg('reviews__rating'), n=Count('reviews'))
                                 .filter(n__gt=0).order_by('-avg', '-n')[:5])
        return ctx


MONTHS = ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь', 'Июль', 'Август', 'Сентябрь', 'Октябрь',
          'Ноябрь', 'Декабрь']
FIRST_YEAR = 2020


class CurrentYearRedirectView(ManagerRequiredMixin, RedirectView):
    """/reports/year/ -> /reports/year/<текущий год>/ (redirect по имени маршрута, тема 1.8)."""
    permanent = False          # 302: «сегодняшний» год меняется, поэтому постоянный (301) редирект не подходит
    pattern_name = 'reports:year'

    def get_redirect_url(self, *args, **kwargs):
        return super().get_redirect_url(year=timezone.localdate().year)


class YearReportView(ManagerRequiredMixin, TemplateView):
    """Годовой отчёт по месяцам. Год приходит из URL через конвертер yyyy (int из 4 цифр)."""
    template_name = 'reports/year.html'

    def get_context_data(self, year, **kwargs):
        current = timezone.localdate().year
        if year < FIRST_YEAR or year > current:       # как в презентации: недопустимый год -> 404
            raise Http404('Отчёт за этот год недоступен.')
        ctx = super().get_context_data(**kwargs)

        sales = {r['m'].month: r for r in
                 Membership.objects.filter(purchased_at__year=year).annotate(m=TruncMonth('purchased_at'))
                 .values('m').annotate(revenue=Sum('price_paid'), sold=Count('id'))}
        visits = {r['m'].month: r['n'] for r in
                  Booking.objects.filter(status=Booking.ATTENDED, session__start__year=year)
                  .annotate(m=TruncMonth('session__start')).values('m').annotate(n=Count('id'))}
        sessions = {r['m'].month: r['n'] for r in
                    Session.objects.filter(start__year=year, is_cancelled=False)
                    .annotate(m=TruncMonth('start')).values('m').annotate(n=Count('id'))}

        rows, total_rev, total_visits = [], 0, 0
        for i, name in enumerate(MONTHS, start=1):
            revenue = sales.get(i, {}).get('revenue') or 0
            rows.append({'name': name, 'revenue': revenue, 'sold': sales.get(i, {}).get('sold', 0),
                         'visits': visits.get(i, 0), 'sessions': sessions.get(i, 0)})
            total_rev += revenue
            total_visits += visits.get(i, 0)
        mx = max((r['revenue'] for r in rows), default=0) or 1
        for r in rows:
            r['pct'] = int(r['revenue'] * 100 / mx)
        ctx.update(year=year, rows=rows, total_rev=total_rev, total_visits=total_visits,
                   prev_year=year - 1 if year > FIRST_YEAR else None,
                   next_year=year + 1 if year < current else None)
        return ctx
