# chat/consumers.py

import json

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from .models import ChatMessage, ChatRoom


class ChatConsumer(AsyncWebsocketConsumer):
    """One person's live connection to one chat room."""

    room = None

    async def connect(self):
        user = self.scope["user"]
        if user.is_anonymous:
            return await self.close()

        self.room = await self.get_room(user)
        if self.room is None:
            return await self.close()

        await self.channel_layer.group_add(self.room.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if self.room is not None:
            await self.channel_layer.group_discard(self.room.group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        try:
            data = json.loads(text_data or "")
        except json.JSONDecodeError:
            return
        if not isinstance(data, dict):
            return

        if data.get("type") == "typing":
            event = {"type": "typing", "user": self.scope["user"].username}
        else:
            text = str(data.get("message") or "").strip()
            if not text:
                return
            event = await self.save_message(text)
        await self.channel_layer.group_send(self.room.group_name, {"type": "chat.event", "event": event})

    async def chat_event(self, message):
        await self.send(text_data=json.dumps(message["event"]))

    @database_sync_to_async
    def get_room(self, user):
        room_id = self.scope["url_route"]["kwargs"]["room_id"]
        return ChatRoom.objects.filter(pk=room_id, participants=user).first()

    @database_sync_to_async
    def save_message(self, text):
        return ChatMessage.objects.create(room=self.room, user=self.scope["user"], content=text).as_event()
