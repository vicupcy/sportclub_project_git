from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import resolve, reverse
from django.utils import timezone

from accounts.models import Profile
from memberships.models import Membership, MembershipPlan
from memberships.services import expire_memberships
from sportclub.converters import FourDigitYearConverter


class ConverterTests(TestCase):
    def test_converter_roundtrip(self):
        c = FourDigitYearConverter()
        self.assertEqual(c.to_python('2025'), 2025)
        self.assertEqual(c.to_url(2025), '2025')

    def test_url_with_custom_converter(self):
        self.assertEqual(reverse('reports:year', args=[2024]), '/reports/year/2024/')
        self.assertEqual(resolve('/reports/year/2024/').kwargs, {'year': 2024})

    def test_three_digit_year_does_not_match(self):
        self.assertEqual(self.client.get('/reports/year/202/').status_code, 404)


class YearReportTests(TestCase):
    def setUp(self):
        self.mgr = User.objects.create_user('mgr', password='x')
        self.mgr.profile.role = Profile.ROLE_MANAGER
        self.mgr.profile.save()

    def test_year_report_for_manager(self):
        self.client.login(username='mgr', password='x')
        year = timezone.localdate().year
        self.assertEqual(self.client.get(reverse('reports:year', args=[year])).status_code, 200)

    def test_future_year_is_404(self):
        self.client.login(username='mgr', password='x')
        self.assertEqual(self.client.get(reverse('reports:year', args=[timezone.localdate().year + 1])).status_code, 404)

    def test_redirect_to_current_year(self):
        self.client.login(username='mgr', password='x')
        r = self.client.get(reverse('reports:year_current'))
        self.assertRedirects(r, reverse('reports:year', args=[timezone.localdate().year]))

    def test_client_cannot_open_report(self):
        User.objects.create_user('cl', password='x')
        self.client.login(username='cl', password='x')
        self.assertEqual(self.client.get(reverse('reports:year', args=[2024])).status_code, 403)


class ExpireTests(TestCase):
    def test_used_up_membership_expires_even_before_end_date(self):
        u = User.objects.create_user('u', password='x')
        plan = MembershipPlan.objects.create(name='P', duration_days=30, visits_limit=1, price=1)
        today = timezone.localdate()
        m = Membership.objects.create(client=u, plan=plan, start_date=today, end_date=today + timedelta(days=20),
                                      visits_left=0, price_paid=1)
        self.assertEqual(expire_memberships(), 1)
        m.refresh_from_db()
        self.assertEqual(m.status, Membership.EXPIRED)
