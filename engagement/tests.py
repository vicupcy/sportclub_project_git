from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Profile
from bookings import services as bsvc
from bookings.models import Booking
from memberships.models import Membership, MembershipPlan
from schedule.models import Session, Trainer, WorkoutType

from . import services
from .models import Favorite, Notification, Review


class EngagementBase(TestCase):
    def setUp(self):
        self.tu = User.objects.create_user('tr', password='x', first_name='Тр', last_name='Енер')
        self.tu.profile.role = Profile.ROLE_TRAINER
        self.tu.profile.save()
        self.trainer = Trainer.objects.create(user=self.tu, specialization='Йога')
        self.wt = WorkoutType.objects.create(name='Йога')
        self.cl = User.objects.create_user('cl', password='x')
        self.other = User.objects.create_user('other', password='x')
        plan = MembershipPlan.objects.create(name='P', duration_days=30, visits_limit=5, price=1000)
        today = timezone.localdate()
        for u in (self.cl, self.other):
            Membership.objects.create(client=u, plan=plan, start_date=today, end_date=today + timedelta(days=30),
                                      visits_left=5, price_paid=1000)
        start = timezone.now() + timedelta(days=1)
        self.session = Session.objects.create(workout_type=self.wt, trainer=self.trainer, hall='A', start=start,
                                              end=start + timedelta(hours=1), capacity=5)

    def attended_booking(self):
        b = bsvc.book_session(self.cl, self.session)
        # «прокручиваем» время: занятие уже прошло
        Session.objects.filter(pk=self.session.pk).update(start=timezone.now() - timedelta(hours=3),
                                                          end=timezone.now() - timedelta(hours=2))
        bsvc.mark_attendance(b, True, self.tu)
        b.refresh_from_db()
        return b


class ReviewTests(EngagementBase):
    def test_review_only_after_attendance(self):
        b = bsvc.book_session(self.cl, self.session)
        with self.assertRaises(bsvc.BookingError):
            services.leave_review(b, self.cl, 5, 'Отлично')

    def test_review_created_once_and_trainer_notified(self):
        b = self.attended_booking()
        services.leave_review(b, self.cl, 5, 'Отличная тренировка')
        self.assertEqual(Review.objects.count(), 1)
        self.assertTrue(Notification.objects.filter(user=self.tu, text__contains='отзыв').exists())
        with self.assertRaises(bsvc.BookingError):
            services.leave_review(b, self.cl, 4, 'Ещё раз')

    def test_cannot_review_foreign_booking(self):
        b = self.attended_booking()
        with self.assertRaises(bsvc.BookingError):
            services.leave_review(b, self.other, 5, '')

    def test_foreign_booking_page_is_404(self):
        b = self.attended_booking()
        self.client.login(username='other', password='x')
        self.assertEqual(self.client.get(reverse('engagement:review_create', args=[b.pk])).status_code, 404)

    def test_review_form_view_flow(self):
        b = self.attended_booking()
        self.client.login(username='cl', password='x')
        r = self.client.post(reverse('engagement:review_create', args=[b.pk]), {'rating': 4, 'comment': 'Хорошо!!'})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Review.objects.get().rating, 4)

    def test_form_rejects_bad_rating(self):
        b = self.attended_booking()
        self.client.login(username='cl', password='x')
        r = self.client.post(reverse('engagement:review_create', args=[b.pk]), {'rating': 9, 'comment': ''})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Review.objects.count(), 0)


class FavoriteAndNotificationTests(EngagementBase):
    def test_toggle_favorite(self):
        self.assertTrue(services.toggle_favorite(self.cl, self.trainer))
        self.assertFalse(services.toggle_favorite(self.cl, self.trainer))
        self.assertEqual(Favorite.objects.count(), 0)

    def test_only_client_can_toggle(self):
        self.client.login(username='tr', password='x')
        r = self.client.post(reverse('engagement:favorite_toggle', args=[self.trainer.pk]))
        self.assertEqual(r.status_code, 403)

    def test_fans_notified_about_new_session(self):
        services.toggle_favorite(self.cl, self.trainer)
        services.notify_favorite_fans(self.session)
        self.assertEqual(Notification.objects.filter(user=self.cl).count(), 1)
        self.assertFalse(Notification.objects.filter(user=self.other).exists())

    def test_booking_creates_notifications(self):
        bsvc.book_session(self.cl, self.session)
        self.assertTrue(Notification.objects.filter(user=self.cl).exists())
        self.assertTrue(Notification.objects.filter(user=self.tu).exists())

    def test_user_sees_only_own_notifications(self):
        services.notify(self.cl, 'для cl')
        services.notify(self.other, 'для other')
        self.client.login(username='cl', password='x')
        r = self.client.get(reverse('engagement:notifications'))
        self.assertContains(r, 'для cl')
        self.assertNotContains(r, 'для other')

    def test_mark_read(self):
        n = services.notify(self.cl, 'x')
        self.client.login(username='cl', password='x')
        self.client.post(reverse('engagement:read_all'))
        n.refresh_from_db()
        self.assertTrue(n.is_read)

    def test_cannot_mark_foreign_notification(self):
        n = services.notify(self.other, 'x')
        self.client.login(username='cl', password='x')
        self.client.post(reverse('engagement:read_one', args=[n.pk]))
        n.refresh_from_db()
        self.assertFalse(n.is_read)
