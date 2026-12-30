# chat/forms.py
from django import forms
from django.contrib.auth.models import User

from .models import ChatRoom


class GroupChatForm(forms.ModelForm):
    class Meta:
        model = ChatRoom
        fields = ["name", "participants"]
        labels = {"name": "Group name", "participants": "People"}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["participants"].queryset = (
            User.objects.filter(is_active=True).exclude(pk=user.pk).order_by("username")
        )
        self.fields["participants"].required = True

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if name.startswith("private_"):  # reserved for direct chats
            raise forms.ValidationError("Please choose a different name.")
        return name
