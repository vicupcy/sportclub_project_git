# Спортклуб FORMA — Django 4.2.1 (вариант 12п, продвинутый уровень)

## Запуск
```
python -m venv venv
venv\Scripts\activate          # Windows (cmd);  Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo     # демо-данные (если база пустая)
python manage.py runserver
```
Сайт: http://127.0.0.1:8000/ · Админка: /admin/ · Тесты: `python manage.py test` (40 тестов)

Демо-логины: `manager / manager123`, `trainer1 / trainer123`, `client1 / client123`.

## Приложения
| Приложение | Назначение |
|---|---|
| accounts | Profile (роль), регистрация, кабинеты, миксины прав |
| schedule | WorkoutType, Trainer, Session — расписание, поиск, фильтры, CRUD |
| memberships | MembershipPlan, Membership — тарифы, покупка, истечение |
| bookings | Booking, Attendance, BookingStatusHistory; бизнес-логика в `services.py` |
| engagement | Review (рейтинг), Favorite (избранные тренеры), Notification (уведомления) |
| audit | ChangeLog — журнал со снимками состояний объектов и сравнением «было → стало» |
| reports | Статистика (annotate/aggregate/F/Q), годовой отчёт `/reports/year/<yyyy>/` |

Подробное объяснение для защиты — файл `ОБЪЯСНЕНИЕ_ДЛЯ_ЗАЩИТЫ.md`.
