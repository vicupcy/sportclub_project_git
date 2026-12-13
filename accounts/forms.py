import re
from datetime import date

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Profile


class StyledFormMixin:
    """Добавляет CSS-классы всем виджетам. half_fields — поля в пол-ширины (две колонки)."""
    half_fields = ()

    def _style(self):
        for f in self.fields.values():
            w = f.widget
            if isinstance(w, forms.CheckboxInput):
                continue
            w.attrs['class'] = (w.attrs.get('class', '') + ' field').strip()


def validate_phone(value):
    if value and not re.fullmatch(r'\+?\d[\d\s\-()]{9,18}', value):
        raise forms.ValidationError('Введите телефон в формате +7 900 123-45-67.')


def validate_birth_date(value):
    if value:
        age = (date.today() - value).days // 365
        if value > date.today():
            raise forms.ValidationError('Дата рождения не может быть в будущем.')
        if age < 14:
            raise forms.ValidationError('Записаться в клуб можно с 14 лет.')
        if age > 100:
            raise forms.ValidationError('Проверьте дату рождения.')


class RegisterForm(StyledFormMixin, UserCreationForm):
    first_name = forms.CharField(label='Имя', max_length=60)
    last_name = forms.CharField(label='Фамилия', max_length=60)
    email = forms.EmailField(label='Email')
    phone = forms.CharField(label='Телефон', validators=[validate_phone])
    birth_date = forms.DateField(label='Дата рождения', widget=forms.DateInput(attrs={'type': 'date'}),
                                 validators=[validate_birth_date])

    field_order = ['username', 'first_name', 'last_name', 'email', 'phone', 'birth_date', 'password1', 'password2']
    half_fields = ('first_name', 'last_name', 'phone', 'birth_date', 'password1', 'password2')

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Пользователь с таким email уже зарегистрирован.')
        return email

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            p = user.profile
            p.role = Profile.ROLE_CLIENT
            p.phone = self.cleaned_data['phone']
            p.birth_date = self.cleaned_data['birth_date']
            p.save()
        return user


class ProfileForm(StyledFormMixin, forms.ModelForm):
    first_name = forms.CharField(label='Имя', max_length=60)
    last_name = forms.CharField(label='Фамилия', max_length=60)
    email = forms.EmailField(label='Email')

    field_order = ['first_name', 'last_name', 'email', 'phone', 'birth_date', 'photo', 'notes']
    half_fields = ('first_name', 'last_name', 'phone', 'birth_date')

    class Meta:
        model = Profile
        fields = ('phone', 'birth_date', 'photo', 'notes')
        widgets = {'birth_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
                   'notes': forms.Textarea(attrs={'rows': 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        u = self.instance.user
        self.fields['first_name'].initial = u.first_name
        self.fields['last_name'].initial = u.last_name
        self.fields['email'].initial = u.email
        self.fields['phone'].validators.append(validate_phone)
        self.fields['birth_date'].validators.append(validate_birth_date)
        self._style()

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.user_id).exists():
            raise forms.ValidationError('Этот email уже занят.')
        return email

    def save(self, commit=True):
        p = super().save(commit=False)
        u = p.user
        u.first_name = self.cleaned_data['first_name']
        u.last_name = self.cleaned_data['last_name']
        u.email = self.cleaned_data['email']
        if commit:
            u.save()
            p.save()
        return p


class TrainerUserForm(StyledFormMixin, UserCreationForm):
    """Менеджер создаёт учётную запись тренера."""
    first_name = forms.CharField(label='Имя', max_length=60)
    last_name = forms.CharField(label='Фамилия', max_length=60)
    email = forms.EmailField(label='Email')
    field_order = ['username', 'first_name', 'last_name', 'email', 'password1', 'password2']
    half_fields = ('first_name', 'last_name', 'password1', 'password2')

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


from django.contrib.auth.forms import AuthenticationForm


class StyledAuthForm(StyledFormMixin, AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()
