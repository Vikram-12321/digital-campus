# chat/urls.py
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path

from . import views

urlpatterns = [
    path("chat/", views.chat_list, name="chat-list"),
    path("chat/new/", views.create_group_chat, name="chat-create"),
    path("chat/with/<str:username>/", views.start_private_chat, name="chat-start"),
    path("chat/<int:room_id>/", views.chat_room, name="chat-room"),
    path("chat/<int:room_id>/upload/", views.file_upload, name="chat-file-upload"),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
