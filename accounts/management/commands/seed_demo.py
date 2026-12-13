import random
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import Profile
from bookings.models import Attendance, Booking, BookingStatusHistory
from bookings import services
from memberships.models import Membership, MembershipPlan
from schedule.models import Session, Trainer, WorkoutType


class Command(BaseCommand):
    help = 'Заполняет базу демонстрационными данными.'

    def handle(self, *args, **opts):
        random.seed(1)
        if User.objects.filter(username='manager').exists():
            self.stdout.write('Демо-данные уже созданы.')
            return

        mgr = User.objects.create_superuser('manager', 'manager@club.local', 'manager123',
                                            first_name='Ирина', last_name='Орлова')
        mgr.profile.role = Profile.ROLE_MANAGER
        mgr.profile.save()

        types = {n: WorkoutType.objects.create(name=n, description=d, duration_minutes=m, default_capacity=c)
                 for n, d, m, c in [
                     ('Йога', 'Мягкая практика на гибкость и дыхание.', 60, 12),
                     ('Кроссфит', 'Функциональные тренировки высокой интенсивности.', 60, 10),
                     ('Плавание', 'Групповое занятие в бассейне с тренером.', 45, 8),
                     ('Пилатес', 'Укрепление мышц кора и осанки.', 55, 12),
                     ('Бокс', 'Техника и работа на мешках.', 75, 10)]}

        trainers = []
        for i, (u, f, l, spec, exp, kinds) in enumerate([
                ('trainer1', 'Алексей', 'Громов', 'Силовые и кроссфит', 8, ['Кроссфит', 'Бокс']),
                ('trainer2', 'Мария', 'Седова', 'Йога и пилатес', 6, ['Йога', 'Пилатес']),
                ('trainer3', 'Денис', 'Волков', 'Плавание', 11, ['Плавание'])]):
            user = User.objects.create_user(u, f'{u}@club.local', 'trainer123', first_name=f, last_name=l)
            user.profile.role = Profile.ROLE_TRAINER
            user.profile.phone = f'+7 900 100-00-0{i}'
            user.profile.save()
            t = Trainer.objects.create(user=user, specialization=spec, experience_years=exp,
                                       bio=f'{f} {l} проводит занятия по направлениям: {", ".join(kinds)}.')
            t.workout_types.set([types[k] for k in kinds])
            trainers.append(t)

        plans = []
        for name, days, visits, price, kinds in [
                ('Разовый', 7, 1, 500, []), ('Старт 8', 30, 8, 3200, []),
                ('Безлимит-месяц', 30, 30, 5900, []), ('Йога 12', 45, 12, 5400, ['Йога', 'Пилатес'])]:
            p = MembershipPlan.objects.create(name=name, duration_days=days, visits_limit=visits, price=price,
                                              description=f'Количество занятий: {visits}, срок действия: {days} дн.')
            p.workout_types.set([types[k] for k in kinds])
            plans.append(p)

        clients = []
        for i in range(1, 9):
            u = User.objects.create_user(f'client{i}', f'client{i}@mail.local', 'client123',
                                         first_name=['Анна', 'Пётр', 'Ольга', 'Сергей', 'Елена', 'Иван', 'Дарья',
                                                     'Павел'][i - 1],
                                         last_name=['Ким', 'Лебедев', 'Миронова', 'Попов', 'Зайцева', 'Крылов',
                                                    'Власова', 'Тихонов'][i - 1])
            u.profile.phone = f'+7 911 200-00-0{i}'
            u.profile.save()
            clients.append(u)

        # занятия: 3 недели назад — 2 недели вперёд
        now = timezone.now().replace(minute=0, second=0, microsecond=0)
        sessions = []
        for day in range(-21, 15):
            base = (now + timedelta(days=day)).replace(hour=10)
            for k, hour in enumerate((10, 18)):
                t = trainers[(day + k) % 3]
                wt = random.choice(list(t.workout_types.all()))
                start = base.replace(hour=hour)
                s = Session(workout_type=wt, trainer=t, hall=f'Зал {(day + k) % 3 + 1}', start=start,
                            end=start + timedelta(minutes=wt.duration_minutes), capacity=wt.default_capacity)
                try:
                    s.clean()
                except Exception:
                    continue
                s.save()
                sessions.append(s)

        today = timezone.localdate()
        for c in clients:
            plan = random.choice(plans[1:])
            start = today - timedelta(days=22)
            m = Membership.objects.create(client=c, plan=plan, start_date=start,
                                          end_date=start + timedelta(days=plan.duration_days + 20),
                                          visits_left=plan.visits_limit, price_paid=plan.price)
            Membership.objects.filter(pk=m.pk).update(purchased_at=timezone.now() - timedelta(days=22))

        # прошлые записи (создаём напрямую, т.к. сервис запрещает запись в прошлое)
        past = [s for s in sessions if s.start < timezone.now() and s.capacity]
        for c in clients:
            mem = Membership.objects.filter(client=c).first()
            for s in random.sample(past, 6):
                if mem.visits_left <= 0 or not s.workout_type_id:
                    continue
                if mem.plan.workout_types.exists() and not mem.plan.workout_types.filter(pk=s.workout_type_id).exists():
                    continue
                if Booking.objects.filter(client=c, session__start__lt=s.end, session__end__gt=s.start).exists():
                    continue
                status = random.choice([Booking.ATTENDED] * 4 + [Booking.MISSED])
                b = Booking.objects.create(client=c, session=s, membership=mem, status=status)
                Membership.objects.filter(pk=mem.pk).update(visits_left=mem.visits_left - 1)
                mem.refresh_from_db()
                BookingStatusHistory.objects.create(booking=b, old_status='', new_status=Booking.BOOKED, changed_by=c)
                BookingStatusHistory.objects.create(booking=b, old_status=Booking.BOOKED, new_status=status,
                                                    changed_by=s.trainer.user, comment='Отметка посещаемости')
                Attendance.objects.create(booking=b, present=status == Booking.ATTENDED, marked_by=s.trainer.user)

        # будущие записи — через сервис (проверка всех правил)
        future = [s for s in sessions if s.start > timezone.now()]
        for c in clients[:6]:
            for s in random.sample(future, 3):
                try:
                    services.book_session(c, s)
                except services.BookingError:
                    pass

        self.stdout.write(self.style.SUCCESS(
            'Готово. Логины: manager / manager123, trainer1 / trainer123, client1 / client123'))
