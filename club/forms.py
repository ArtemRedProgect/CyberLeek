from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User


class RegisterForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        label='Электронная почта',
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'player@example.com'})
    )
    phone = forms.CharField(
        required=False,
        max_length=20,
        label='Телефон (необязательно)',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+375 (29) 123-45-67'})
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')

    def clean_email(self):
        email = self.cleaned_data.get('email').strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Пользователь с таким email уже зарегистрирован.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
            phone = self.cleaned_data.get('phone', '').strip()
            if phone and hasattr(user, 'profile'):
                user.profile.phone = phone
                user.profile.save(update_fields=['phone'])
        return user
