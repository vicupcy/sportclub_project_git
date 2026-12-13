from django.conf import settings
from django.contrib import messages
from django.db.models import Avg, Count, F, ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import (CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView)

from accounts.forms import TrainerUserForm
from accounts.mixins import ManagerRequiredMixin
from accounts.models import Profile, get_role
from bookings import services
from bookings.models import Booking
from audit.models import ChangeLog
from audit.services import record
from engagement.models import Favorite
from engagement.services import notify_favorite_fans
from memberships.models import MembershipPlan

from .forms import SessionFilterForm, SessionForm, TrainerForm, WorkoutTypeForm
from .models import Session, Trainer, WorkoutType


class HomeView(TemplateView):
    template_name = 'home.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['sessions'] = (Session.objects.upcoming().select_related('workout_type', 'trainer__user')
                           .with_load().order_by('start')[:6])
        ctx['plans'] = MembershipPlan.objects.filter(is_active=True).order_by('price')[:3]
        ctx['types'] = WorkoutType.objects.annotate(n=Count('sessions')).order_by('-n')[:4]
        return ctx


class ProtectedDeleteMixin:
    """Удаление с понятным сообщением, если объект используется."""
    template_name = 'confirm_delete.html'

    def form_valid(self, form):
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(self.request, 'Нельзя удалить: объект используется в других записях.')
            return redirect(self.success_url)
        messages.success(self.request, 'Запись удалена.')
        return response


# ---------- Занятия ----------
class SessionListView(ListView):
    template_name = 'schedule/session_list.html'
    context_object_name = 'sessions'
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        self.form = SessionFilterForm(self.request.GET or None)
        qs = (Session.objects.select_related('workout_type', 'trainer__user').with_load())
        qs = qs.filter(is_cancelled=False)
        d = self.form.cleaned_data if self.form.is_valid() else {}
        if not d.get('date_from') and not d.get('date_to'):
            qs = qs.filter(start__gte=timezone.now())
        if d.get('q'):
            q = d['q']
            qs = qs.filter(Q(workout_type__name__icontains=q) | Q(trainer__user__last_name__icontains=q)
                           | Q(trainer__user__first_name__icontains=q) | Q(hall__icontains=q))
        if d.get('workout_type'):
            qs = qs.filter(workout_type=d['workout_type'])
        if d.get('trainer'):
            qs = qs.filter(trainer=d['trainer'])
        if d.get('date_from'):
            qs = qs.filter(start__date__gte=d['date_from'])
        if d.get('date_to'):
            qs = qs.filter(start__date__lte=d['date_to'])
        if d.get('only_free'):
            qs = qs.filter(free__gt=0)
        return qs.order_by(d.get('sort') or 'start', 'start')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['filter_form'] = self.form
        params = self.request.GET.copy()
        params.pop('page', None)
        ctx['querystring'] = params.urlencode()
        return ctx


class SessionDetailView(DetailView):
    template_name = 'schedule/session_detail.html'
    context_object_name = 'session'

    def get_queryset(self):
        return Session.objects.select_related('workout_type', 'trainer__user').with_load()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        s, user = self.object, self.request.user
        role = get_role(user)
        ctx['role'] = role
        if role == Profile.ROLE_CLIENT:
            ctx['my_booking'] = Booking.objects.filter(client=user, session=s).exclude(
                status=Booking.CANCELLED).first()
        if role == Profile.ROLE_MANAGER or (role == Profile.ROLE_TRAINER and s.trainer.user_id == user.id):
            ctx['bookings'] = s.bookings.exclude(status=Booking.CANCELLED).select_related('client')
            ctx['can_mark'] = True
        return ctx


class SessionCreateView(ManagerRequiredMixin, CreateView):
    model = Session
    form_class = SessionForm
    template_name = 'form.html'
    extra_context = {'title': 'Новое занятие', 'submit': 'Создать занятие'}

    def form_valid(self, form):
        response = super().form_valid(form)
        record(self.object, ChangeLog.CREATED, self.request.user, f'Создано занятие «{self.object}»')
        notify_favorite_fans(self.object)          # уведомляем тех, у кого тренер в избранном
        return response

    def get_initial(self):
        init = super().get_initial()
        wt = self.request.GET.get('workout_type')
        if wt and wt.isdigit():
            w = WorkoutType.objects.filter(pk=wt).first()
            if w:
                init.update(workout_type=w, capacity=w.default_capacity)
        return init


class SessionUpdateView(ManagerRequiredMixin, UpdateView):
    model = Session
    form_class = SessionForm
    template_name = 'form.html'
    extra_context = {'title': 'Редактирование занятия', 'submit': 'Сохранить'}

    def form_valid(self, form):
        response = super().form_valid(form)
        record(self.object, ChangeLog.UPDATED, self.request.user,
               f'Изменено занятие «{self.object}»: ' + ', '.join(form.changed_data))
        return response


class SessionDeleteView(ManagerRequiredMixin, ProtectedDeleteMixin, DeleteView):
    model = Session
    success_url = reverse_lazy('schedule:session_list')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['title'] = f'Удалить занятие «{self.object}»?'
        return ctx

    def form_valid(self, form):
        if self.object.active_bookings.exists():
            messages.error(self.request, 'На занятие есть записи. Отмените занятие вместо удаления.')
            return redirect(self.object)
        return super().form_valid(form)


class SessionCancelView(ManagerRequiredMixin, View):
    def post(self, request, pk):
        session = get_object_or_404(Session, pk=pk)
        n = services.cancel_session(session, by=request.user)
        messages.success(request, f'Занятие отменено. Возвращено занятий на абонементы: {n}.')
        return redirect('schedule:session_list')


# ---------- Виды тренировок ----------
class WorkoutTypeListView(ListView):
    model = WorkoutType
    template_name = 'schedule/workouttype_list.html'
    context_object_name = 'types'
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        qs = WorkoutType.objects.annotate(
            upcoming=Count('sessions', filter=Q(sessions__start__gte=timezone.now(),
                                                sessions__is_cancelled=False), distinct=True))
        q = self.request.GET.get('q', '').strip()
        qs = qs.filter(name__icontains=q) if q else qs
        return qs.order_by('name')


class WorkoutTypeCreateView(ManagerRequiredMixin, CreateView):
    model = WorkoutType
    form_class = WorkoutTypeForm
    template_name = 'form.html'
    success_url = reverse_lazy('schedule:type_list')
    extra_context = {'title': 'Новый вид тренировки', 'submit': 'Создать', 'multipart': True}


class WorkoutTypeUpdateView(ManagerRequiredMixin, UpdateView):
    model = WorkoutType
    form_class = WorkoutTypeForm
    template_name = 'form.html'
    success_url = reverse_lazy('schedule:type_list')
    extra_context = {'title': 'Редактирование вида тренировки', 'submit': 'Сохранить', 'multipart': True}


class WorkoutTypeDeleteView(ManagerRequiredMixin, ProtectedDeleteMixin, DeleteView):
    model = WorkoutType
    success_url = reverse_lazy('schedule:type_list')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['title'] = f'Удалить «{self.object}»?'
        return ctx


# ---------- Тренеры ----------
class TrainerListView(ListView):
    template_name = 'schedule/trainer_list.html'
    context_object_name = 'trainers'
    paginate_by = settings.PAGE_SIZE

    def get_queryset(self):
        qs = (Trainer.objects.select_related('user').prefetch_related('workout_types')
              .annotate(upcoming=Count('sessions', filter=Q(sessions__start__gte=timezone.now(),
                                                            sessions__is_cancelled=False), distinct=True),
                        avg_rating=Avg('reviews__rating'),
                        reviews_n=Count('reviews', distinct=True)))
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(Q(user__first_name__icontains=q) | Q(user__last_name__icontains=q)
                           | Q(specialization__icontains=q))
        wt = self.request.GET.get('type')
        if wt and wt.isdigit():
            qs = qs.filter(workout_types__id=wt)
        min_rating = self.request.GET.get('min_rating')
        if min_rating and min_rating.isdigit() and 1 <= int(min_rating) <= 5:
            qs = qs.filter(avg_rating__gte=int(min_rating))
        if self.request.GET.get('sort') == 'rating':
            return qs.order_by(F('avg_rating').desc(nulls_last=True), 'user__last_name')
        if self.request.GET.get('sort') == 'experience':
            return qs.order_by('-experience_years', 'user__last_name')
        return qs.order_by('user__last_name', 'user__first_name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['types'] = WorkoutType.objects.all()
        return ctx


class TrainerDetailView(DetailView):
    model = Trainer
    template_name = 'schedule/trainer_detail.html'
    context_object_name = 'trainer'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['sessions'] = (self.object.sessions.upcoming().select_related('workout_type')
                           .with_load().order_by('start')[:10])
        ctx['rating'] = self.object.reviews.aggregate(avg=Avg('rating'), n=Count('id'))
        ctx['reviews'] = self.object.reviews.select_related('author')[:10]
        user = self.request.user
        ctx['is_favorite'] = (get_role(user) == Profile.ROLE_CLIENT
                              and Favorite.objects.filter(user=user, trainer=self.object).exists())
        return ctx


class TrainerCreateView(ManagerRequiredMixin, View):
    """Создание тренера: сначала учётная запись (роль trainer), затем карточка."""
    template_name = 'schedule/trainer_create.html'

    def get(self, request):
        return render(request, self.template_name, {
            'user_form': TrainerUserForm(), 'trainer_form': TrainerForm(), 'multipart': True})

    def post(self, request):
        uf = TrainerUserForm(request.POST)
        tf = TrainerForm(request.POST, request.FILES)
        if uf.is_valid() and tf.is_valid():
            user = uf.save()
            user.profile.role = Profile.ROLE_TRAINER
            user.profile.save()
            trainer = tf.save(commit=False)
            trainer.user = user
            trainer.save()
            tf.save_m2m()
            messages.success(request, f'Тренер {trainer} создан.')
            return redirect(trainer)
        return render(request, self.template_name, {'user_form': uf, 'trainer_form': tf, 'multipart': True})


class TrainerUpdateView(ManagerRequiredMixin, UpdateView):
    model = Trainer
    form_class = TrainerForm
    template_name = 'form.html'
    extra_context = {'title': 'Редактирование тренера', 'submit': 'Сохранить', 'multipart': True}


class TrainerDeleteView(ManagerRequiredMixin, ProtectedDeleteMixin, DeleteView):
    model = Trainer
    success_url = reverse_lazy('schedule:trainer_list')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['title'] = f'Удалить тренера {self.object}?'
        return ctx
