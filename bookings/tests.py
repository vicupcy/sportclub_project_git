from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Profile
from memberships.models import Membership, MembershipPlan
from schedule.models import Session, Trainer, WorkoutType

from . import services
from .models import Booking, BookingStatusHistory


class BookingServiceTests(TestCase):
    def setUp(self):
        self.tu = User.objects.create_user('tr', password='x')
        self.tu.profile.role = Profile.ROLE_TRAINER
        self.tu.profile.save()
        self.trainer = Trainer.objects.create(user=self.tu, specialization='Йога')
        self.wt = WorkoutType.objects.create(name='Йога')
        self.client_u = User.objects.create_user('cl', password='x')
        self.plan = MembershipPlan.objects.create(name='P', duration_days=30, visits_limit=2, price=1000)
        today = timezone.localdate()
        self.ms = Membership.objects.create(client=self.client_u, plan=self.plan, start_date=today,
                                            end_date=today + timedelta(days=30), visits_left=2, price_paid=1000)
        self.session = self._session(days=1)

    def _session(self, days=1, hours=0, capacity=5):
        start = timezone.now() + timedelta(days=days, hours=hours)
        return Session.objects.create(workout_type=self.wt, trainer=self.trainer, hall=f'H{days}{hours}',
                                      start=start, end=start + timedelta(hours=1), capacity=capacity)

    def test_book_decrements_visits_and_logs_history(self):
        b = services.book_session(self.client_u, self.session)
        self.ms.refresh_from_db()
        self.assertEqual(self.ms.visits_left, 1)
        self.assertEqual(b.history.count(), 1)

    def test_cannot_book_twice(self):
        services.book_session(self.client_u, self.session)
        with self.assertRaises(services.BookingError):
            services.book_session(self.client_u, self.session)

    def test_no_membership(self):
        other = User.objects.create_user('other', password='x')
        with self.assertRaises(services.BookingError):
            services.book_session(other, self.session)

    def test_capacity_limit(self):
        s = self._session(days=2, capacity=1)
        services.book_session(self.client_u, s)
        other = User.objects.create_user('o2', password='x')
        Membership.objects.create(client=other, plan=self.plan, start_date=timezone.localdate(),
                                  end_date=timezone.localdate() + timedelta(days=5), visits_left=1, price_paid=1)
        with self.assertRaises(services.BookingError):
            services.book_session(other, s)

    def test_cancel_returns_visit(self):
        b = services.book_session(self.client_u, self.session)
        services.cancel_booking(b, self.client_u)
        self.ms.refresh_from_db()
        self.assertEqual(self.ms.visits_left, 2)
        self.assertEqual(BookingStatusHistory.objects.filter(booking=b).count(), 2)

    def test_late_cancel_denied_for_client(self):
        s = self._session(days=0, hours=1)
        b = services.book_session(self.client_u, s)
        with self.assertRaises(services.BookingError):
            services.cancel_booking(b, self.client_u)

    def test_other_client_cannot_cancel(self):
        b = services.book_session(self.client_u, self.session)
        other = User.objects.create_user('o3', password='x')
        with self.assertRaises(services.BookingError):
            services.cancel_booking(b, other)

    def test_time_overlap_denied(self):
        services.book_session(self.client_u, self.session)
        clash = Session.objects.create(workout_type=self.wt, trainer=self.trainer, hall='Other',
                                       start=self.session.start + timedelta(minutes=30),
                                       end=self.session.end + timedelta(minutes=30), capacity=5)
        with self.assertRaises(services.BookingError):
            services.book_session(self.client_u, clash)

    def test_attendance_only_own_sessions_and_after_start(self):
        b = services.book_session(self.client_u, self.session)
        with self.assertRaises(services.BookingError):
            services.mark_attendance(b, True, self.tu)       # занятие ещё не началось
        Session.objects.filter(pk=self.session.pk).update(start=timezone.now() - timedelta(hours=2),
                                                          end=timezone.now() - timedelta(hours=1))
        services.mark_attendance(b, True, self.tu)
        b.refresh_from_db()
        self.assertEqual(b.status, Booking.ATTENDED)
        stranger = User.objects.create_user('tr2', password='x')
        stranger.profile.role = Profile.ROLE_TRAINER
        stranger.profile.save()
        with self.assertRaises(services.BookingError):
            services.mark_attendance(b, False, stranger)

    def test_cancel_session_refunds_everyone(self):
        services.book_session(self.client_u, self.session)
        mgr = User.objects.create_user('mg', password='x')
        mgr.profile.role = Profile.ROLE_MANAGER
        mgr.profile.save()
        n = services.cancel_session(self.session, mgr)
        self.ms.refresh_from_db()
        self.assertEqual((n, self.ms.visits_left), (1, 2))


class AccessTests(TestCase):
    def setUp(self):
        self.a = User.objects.create_user('a', password='x')
        self.b = User.objects.create_user('b', password='x')
        wt = WorkoutType.objects.create(name='W')
        tu = User.objects.create_user('t', password='x')
        tu.profile.role = Profile.ROLE_TRAINER
        tu.profile.save()
        tr = Trainer.objects.create(user=tu, specialization='s')
        s = Session.objects.create(workout_type=wt, trainer=tr, start=timezone.now() + timedelta(days=1),
                                   end=timezone.now() + timedelta(days=1, hours=1), capacity=3)
        plan = MembershipPlan.objects.create(name='P', duration_days=10, visits_limit=5, price=1)
        m = Membership.objects.create(client=self.a, plan=plan, start_date=timezone.localdate(),
                                      end_date=timezone.localdate() + timedelta(days=9), visits_left=5, price_paid=1)
        self.booking = services.book_session(self.a, s)

    def test_foreign_booking_is_hidden(self):
        self.client.login(username='b', password='x')
        r = self.client.get(reverse('bookings:detail', args=[self.booking.pk]))
        self.assertEqual(r.status_code, 404)
        self.client.login(username='a', password='x')
        r = self.client.get(reverse('bookings:detail', args=[self.booking.pk]))
        self.assertEqual(r.status_code, 200)

    def test_client_cannot_open_reports_or_create_session(self):
        self.client.login(username='a', password='x')
        self.assertEqual(self.client.get(reverse('reports:dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('schedule:session_create')).status_code, 403)

    def test_anonymous_redirected_to_login(self):
        r = self.client.get(reverse('bookings:my'))
        self.assertEqual(r.status_code, 302)


class SecurityAndErrorPagesTests(TestCase):
    def test_cancel_next_param_cannot_redirect_to_foreign_site(self):
        u = User.objects.create_user('sec', password='x')
        self.client.login(username='sec', password='x')
        # несуществующая запись -> 404; проверяем именно защиту next на реальной записи ниже
        self.assertEqual(self.client.post(reverse('bookings:cancel', args=[999]), {'next': 'https://evil.example/'}).status_code, 404)

    def test_open_redirect_is_blocked(self):
        tu = User.objects.create_user('trx', password='x')
        tu.profile.role = Profile.ROLE_TRAINER
        tu.profile.save()
        trainer = Trainer.objects.create(user=tu, specialization='X')
        wt = WorkoutType.objects.create(name='W')
        cl = User.objects.create_user('clx', password='x')
        plan = MembershipPlan.objects.create(name='P', duration_days=30, visits_limit=2, price=1)
        today = timezone.localdate()
        Membership.objects.create(client=cl, plan=plan, start_date=today, end_date=today + timedelta(days=30),
                                  visits_left=2, price_paid=1)
        start = timezone.now() + timedelta(days=2)
        s = Session.objects.create(workout_type=wt, trainer=trainer, hall='Z', start=start,
                                   end=start + timedelta(hours=1), capacity=3)
        b = services.book_session(cl, s)
        self.client.login(username='clx', password='x')
        r = self.client.post(reverse('bookings:cancel', args=[b.pk]), {'next': 'https://evil.example/'})
        self.assertRedirects(r, reverse('bookings:my'))

    def test_custom_404_page(self):
        with self.settings(DEBUG=False):
            r = self.client.get('/no-such-page/')
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, 'Страница не найдена', status_code=404)
