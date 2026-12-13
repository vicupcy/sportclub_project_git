from django import forms

from accounts.forms import StyledFormMixin

from .models import Membership, MembershipPlan


class PlanForm(StyledFormMixin, forms.ModelForm):
    half_fields = ('duration_days', 'visits_limit', 'price')

    class Meta:
        model = MembershipPlan
        fields = ('name', 'description', 'duration_days', 'visits_limit', 'price', 'is_active', 'workout_types')
        widgets = {'description': forms.Textarea(attrs={'rows': 3}),
                   'workout_types': forms.CheckboxSelectMultiple}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()

    def clean(self):
        d = super().clean()
        days, visits = d.get('duration_days'), d.get('visits_limit')
        if days and visits and visits > days * 3:
            raise forms.ValidationError('Слишком много занятий для такого срока (не более 3 в день).')
        return d


class MembershipFilterForm(StyledFormMixin, forms.Form):
    four = True
    q = forms.CharField(label='Клиент', required=False)
    status = forms.ChoiceField(label='Статус', required=False, choices=[('', 'Любой')] + Membership.STATUS_CHOICES)
    plan = forms.ModelChoiceField(MembershipPlan.objects.all(), label='Тариф', required=False,
                                  empty_label='Все тарифы')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()
