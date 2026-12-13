from django import forms

from accounts.forms import StyledFormMixin

from .models import Review


class ReviewForm(StyledFormMixin, forms.ModelForm):
    rating = forms.TypedChoiceField(label='Оценка', coerce=int, choices=[(i, f'{i} — {"★" * i}') for i in range(5, 0, -1)],
                                    widget=forms.RadioSelect)

    class Meta:
        model = Review
        fields = ('rating', 'comment')
        widgets = {'comment': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Что понравилось, что улучшить?'})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()

    def clean_comment(self):
        text = self.cleaned_data['comment'].strip()
        if text and len(text) < 5:
            raise forms.ValidationError('Комментарий слишком короткий — напишите хотя бы пару слов.')
        return text
