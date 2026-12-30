from django.db import models

class GroupChannel(models.Model):
    name = models.CharField(max_length=255)

    def __str__(self):
        return self.name
# chat/models.py
from django.db import models
from django.contrib.auth.models import User
from PIL import Image
import os

def chat_attachment_path(instance, filename):
    """
    Dynamically build path for chat attachments, e.g. chat_attachments/room_<room_id>/<filename>
    """
    return f"chat_attachments/room_{instance.chat_message.room.id}/{filename}"

class ChatRoom(models.Model):
    """
    ChatRoom can be a group chat or a direct 1:1 private room.
    """
    name = models.CharField(max_length=255, unique=True)
    participants = models.ManyToManyField(User, blank=True, related_name='chat_rooms')
    is_private = models.BooleanField(default=False)

    # Optional group icon
    room_icon = models.ImageField(upload_to='chat_room_icons/', null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=['name'])]

    @property
    def group_name(self):
        """Name of the channel-layer group that live updates go to."""
        return f"chat_{self.pk}"

    def title_for(self, user):
        """The other person's name in a direct chat, or the group's name."""
        if not self.is_private:
            return self.name
        other = next((p for p in self.participants.all() if p.pk != user.pk), None)
        return other.username if other else self.name

    @classmethod
    def direct_between(cls, user_a, user_b):
        """Get or create the one direct chat between two people."""
        first, second = sorted([user_a.pk, user_b.pk])
        room, _ = cls.objects.get_or_create(name=f"private_{first}_{second}", defaults={"is_private": True})
        room.participants.add(user_a, user_b)
        return room

class ChatMessage(models.Model):
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='messages')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField(blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} in {self.room.name}: {(self.content or '')[:20]}"

    def as_event(self):
        """This message in the form the browser receives it."""
        profile = getattr(self.user, 'profile', None)
        return {
            'type': 'text',
            'message': self.content or '',
            'username': self.user.username,
            'timestamp': self.timestamp.isoformat(),
            'profile_pic_url': profile.image.url if profile and profile.image else '',
            'attachments': [
                {
                    'url': a.file.url,
                    'name': os.path.basename(a.file.name),
                    'image': (a.thumbnail or a.file).url if a.is_image else '',
                }
                for a in self.attachments.all()
            ],
        }

class ChatAttachment(models.Model):
    """
    Store original file and possibly a thumbnail for images/videos.
    """
    chat_message = models.ForeignKey(ChatMessage, on_delete=models.CASCADE, related_name='attachments')
    file = models.FileField(upload_to=chat_attachment_path)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    # We'll store a thumbnail if it's an image. (Optional)
    thumbnail = models.ImageField(upload_to='chat_attachments/thumbnails/', null=True, blank=True)

    @property
    def is_image(self):
        return self.file.name.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp'))

    def save(self, *args, **kwargs):
        """
        Override save to create a thumbnail if it's an image.
        """
        first_save = self.pk is None
        super().save(*args, **kwargs)          # one DB hit
        if first_save and self.is_image:
            self.generate_thumbnail()   

    def generate_thumbnail(self):
        """
        Create a thumbnail for the uploaded image.
        """
        try:
            img = Image.open(self.file)
            img.thumbnail((300, 300))  # max width/height
            thumbnail_name, thumbnail_extension = os.path.splitext(self.file.name)
            thumbnail_extension = thumbnail_extension.lower()
            thumbnail_filename = thumbnail_name + '_thumb' + thumbnail_extension

            # Save to in-memory
            from io import BytesIO
            thumb_io = BytesIO()
            img.save(thumb_io, format=img.format)
            
            # Save the thumbnail to the field
            self.thumbnail.save(thumbnail_filename, content=thumb_io, save=False)
            super().save()
        except Exception as e:
            print("Error generating thumbnail:", e)


