from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User
from .models import SystemSetting

class CRMUserCreationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    referral_code = forms.CharField(required=False, widget=forms.TextInput(attrs={'placeholder': 'Referral Code (Optional)'}))

    class Meta:
        model = User
        fields = ("username", "email")

class CRMAuthenticationForm(AuthenticationForm):
    username = forms.CharField(widget=forms.TextInput(attrs={'autofocus': True, 'placeholder': 'Username'}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={'placeholder': 'Password'}))

class SystemSettingForm(forms.ModelForm):
    class Meta:
        model = SystemSetting
        fields = ('key', 'value', 'description')
        widgets = {
            'key': forms.TextInput(attrs={'placeholder': 'Setting Key'}),
            'value': forms.TextInput(attrs={'placeholder': 'Value'}),
            'description': forms.Textarea(attrs={'placeholder': 'Description', 'rows': 2}),
        }
