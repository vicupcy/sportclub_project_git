from django import forms
from django.utils import timezone

from accounts.forms import StyledFormMixin

from .models import Session, Trainer, WorkoutType

DT = forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M')


class SessionForm(StyledFormMixin, forms.ModelForm):
    half_fields = ('workout_type', 'trainer', 'start', 'end', 'hall', 'capacity')

    class Meta:
        model = Session
        fields = ('workout_type', 'trainer', 'start', 'end', 'hall', 'capacity')
        widgets = {'start': DT, 'end': DT}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in ('start', 'end'):
            self.fields[f].input_formats = ['%Y-%m-%dT%H:%M']
        self._style()

    def clean_start(self):
        start = self.cleaned_data['start']
        if not self.instance.pk and start < timezone.now():
            raise forms.ValidationError('Нельзя создать занятие в прошлом.')
        return start


class WorkoutTypeForm(StyledFormMixin, forms.ModelForm):
    half_fields = ('duration_minutes', 'default_capacity')

    class Meta:
        model = WorkoutType
        fields = ('name', 'description', 'duration_minutes', 'default_capacity', 'image')
        widgets = {'description': forms.Textarea(attrs={'rows': 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


class TrainerForm(StyledFormMixin, forms.ModelForm):
    half_fields = ('specialization', 'experience_years')

    class Meta:
        model = Trainer
        fields = ('specialization', 'experience_years', 'bio', 'photo', 'workout_types')
        widgets = {'bio': forms.Textarea(attrs={'rows': 4}),
                   'workout_types': forms.CheckboxSelectMultiple}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()

    def clean_experience_years(self):
        v = self.cleaned_data['experience_years']
        if v > 60:
            raise forms.ValidationError('Проверьте значение стажа.')
        return v


class SessionFilterForm(StyledFormMixin, forms.Form):
    four = True
    field_order = ['q', 'workout_type', 'trainer', 'sort', 'date_from', 'date_to', 'only_free']
    q = forms.CharField(label='Поиск', required=False)
    workout_type = forms.ModelChoiceField(WorkoutType.objects.all(), label='Вид', required=False,
                                          empty_label='Все виды')
    trainer = forms.ModelChoiceField(Trainer.objects.select_related('user'), label='Тренер', required=False,
                                     empty_label='Все тренеры')
    date_from = forms.DateField(label='С даты', required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    date_to = forms.DateField(label='По дату', required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    only_free = forms.BooleanField(label='Есть свободные места', required=False)
    sort = forms.ChoiceField(label='Сортировка', required=False, choices=[
        ('start', 'По дате'), ('-free', 'По свободным местам'), ('workout_type__name', 'По названию')])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()
