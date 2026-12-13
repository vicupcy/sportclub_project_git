from datetime import timedelta

from django import forms
from django.utils import timezone

from accounts.forms import StyledFormMixin


class PeriodForm(StyledFormMixin, forms.Form):
    date_from = forms.DateField(label='С', widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))
    date_to = forms.DateField(label='По', widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = timezone.localdate()
        self.fields['date_from'].initial = today - timedelta(days=90)
        self.fields['date_to'].initial = today
        self._style()

    def clean(self):
        d = super().clean()
        if d.get('date_from') and d.get('date_to') and d['date_from'] > d['date_to']:
            raise forms.ValidationError('Начало периода позже его конца.')
        return d
