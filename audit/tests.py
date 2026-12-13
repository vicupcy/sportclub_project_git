from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Profile
from memberships.models import MembershipPlan
from memberships.services import purchase_membership

from .models import ChangeLog
from .services import history_for, record


class AuditTests(TestCase):
    def setUp(self):
        self.mgr = User.objects.create_user('mgr', password='x')
        self.mgr.profile.role = Profile.ROLE_MANAGER
        self.mgr.profile.save()
        self.plan = MembershipPlan.objects.create(name='P', duration_days=30, visits_limit=4, price=1000)

    def test_diff_shows_previous_state(self):
        record(self.plan, ChangeLog.CREATED, self.mgr, 'создан')
        self.plan.price = 1500
        self.plan.save()
        second = record(self.plan, ChangeLog.UPDATED, self.mgr, 'цена')
        changed = {f: (a, b) for f, a, b in second.diff()}
        self.assertEqual(set(changed), {'price'})
        self.assertEqual([float(v) for v in changed['price']], [1000.0, 1500.0])
        self.assertEqual(history_for(self.plan).count(), 2)

    def test_purchase_writes_history(self):
        c = User.objects.create_user('c', password='x')
        m = purchase_membership(c, self.plan)
        self.assertEqual(history_for(m).count(), 1)

    def test_only_manager_sees_journal(self):
        c = User.objects.create_user('c2', password='x')
        self.client.login(username='c2', password='x')
        self.assertEqual(self.client.get(reverse('audit:list')).status_code, 403)
        self.client.login(username='mgr', password='x')
        self.assertEqual(self.client.get(reverse('audit:list')).status_code, 200)
