from django import forms

_W = "form-control form-control-lg"
_WSM = "form-control form-control-sm"


class RegisterForm(forms.Form):
    email = forms.EmailField(widget=forms.EmailInput(attrs={"class": _W, "autocomplete": "email"}))
    display_name = forms.CharField(
        max_length=120,
        label="Display name",
        widget=forms.TextInput(attrs={"class": _W, "autocomplete": "name"}),
    )


class EmailForm(forms.Form):
    email = forms.EmailField(widget=forms.EmailInput(attrs={"class": _W, "autocomplete": "email"}))


class CodeForm(forms.Form):
    email = forms.EmailField(widget=forms.HiddenInput(attrs={}))
    code = forms.CharField(
        max_length=6,
        min_length=6,
        widget=forms.TextInput(
            attrs={
                "pattern": r"\d{6}",
                "inputmode": "numeric",
                "autocomplete": "one-time-code",
                "class": "form-control form-control-lg text-center rp-verify-code",
            }
        ),
    )


class GroupNameForm(forms.Form):
    name = forms.CharField(max_length=120, widget=forms.TextInput(attrs={"class": _WSM}))


class AddFeedForm(forms.Form):
    url = forms.URLField(max_length=1000, widget=forms.URLInput(attrs={"class": _WSM}))
    group_id = forms.IntegerField()
