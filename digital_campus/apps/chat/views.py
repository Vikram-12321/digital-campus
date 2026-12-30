# chat/views.py
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Max
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import GroupChatForm
from .models import ChatAttachment, ChatMessage, ChatRoom


@login_required
def chat_list(request):
    """The user's conversations, most recently active first."""
    rooms = list(
        ChatRoom.objects.filter(participants=request.user)
        .annotate(last_active=Max("messages__timestamp"))
        .prefetch_related("participants")
    )
    rooms.sort(key=lambda r: (r.last_active is not None, r.last_active or r.pk), reverse=True)
    for room in rooms:
        room.title = room.title_for(request.user)
        room.last_message = room.messages.select_related("user").order_by("-timestamp").first()
    return render(request, "chat/chat_list.html", {"rooms": rooms})


@login_required
def chat_room(request, room_id):
    """One conversation. People who aren't in it get a 404."""
    room = get_object_or_404(ChatRoom, pk=room_id, participants=request.user)
    messages = (
        room.messages.select_related("user__profile").prefetch_related("attachments").order_by("timestamp")
    )
    return render(request, "chat/chat_room.html", {
        "room": room,
        "title": room.title_for(request.user),
        "chat_messages": messages,
    })


@login_required
@require_POST
def file_upload(request, room_id):
    """Save a shared file and show it to everyone in the room."""
    room = get_object_or_404(ChatRoom, pk=room_id, participants=request.user)
    file = request.FILES.get("file")
    if not file:
        return JsonResponse({"error": "No file provided"}, status=400)

    message = ChatMessage.objects.create(room=room, user=request.user, content="")
    ChatAttachment.objects.create(chat_message=message, file=file)
    async_to_sync(get_channel_layer().group_send)(
        room.group_name, {"type": "chat.event", "event": message.as_event()}
    )
    return JsonResponse({"message": "File uploaded successfully"})


@login_required
@require_POST
def start_private_chat(request, username):
    """Open the direct chat with someone, creating it the first time."""
    other = get_object_or_404(User, username=username)
    if other == request.user:
        return redirect("chat-list")
    return redirect("chat-room", room_id=ChatRoom.direct_between(request.user, other).pk)


@login_required
def create_group_chat(request):
    form = GroupChatForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        room = form.save()
        room.participants.add(request.user)
        return redirect("chat-room", room_id=room.pk)
    return render(request, "chat/create_group_chat.html", {"form": form})
