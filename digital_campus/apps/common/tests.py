from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from apps.chat.models import ChatMessage, ChatRoom
from apps.chat.routing import websocket_urlpatterns
from apps.clubs.models import Club, ClubMembership
from apps.events.models import Event
from apps.posts.models import Post
from apps.search.engine import SearchEngine

LOCAL = {
    "STORAGES": {
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
    "CHANNEL_LAYERS": {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}},
    "SECURE_SSL_REDIRECT": False,
}


@override_settings(**LOCAL)
class SiteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("owner", password="pw")
        cls.other = User.objects.create_user("other", password="pw")
        cls.club = Club.objects.create(name="Chess Club", creator=cls.owner.profile)
        ClubMembership.objects.create(
            club=cls.club, profile=cls.owner.profile, role="owner",
            status=ClubMembership.STATUS_MEMBER,
        )
        cls.event = Event.objects.create(
            title="Open night", description="Come and play", location="Hall",
            starts_at=timezone.now() + timezone.timedelta(days=1),
            created_by=cls.owner, club=cls.club,
        )
        cls.post = Post.objects.create(title="Hello", content="First post", author=cls.owner)
        cls.room = ChatRoom.objects.create(name="Study Group")
        cls.room.participants.add(cls.owner)

    def check(self, urls):
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_public_pages(self):
        self.check([
            "/", "/about/", "/login/", "/register/", "/password-reset/", "/events/",
            "/user/owner/", "/club/chess-club/", f"/events/{self.event.pk}/", f"/post/{self.post.pk}/",
            "/search/?query=hello", "/autocomplete/?term=e",
        ])

    def test_signed_in_pages(self):
        self.client.force_login(self.owner)
        self.check([
            "/", "/events/", "/events/?filter=following", "/events/new/", f"/events/{self.event.pk}/edit/",
            "/my-events/", "/your-clubs/", "/new/", "/club/chess-club/", "/chess-club/settings/",
            "/post/new/", f"/post/{self.post.pk}/update", "/notifications/", "/follow-requests/",
            "/profile/", "/profile/settings/", "/chat/", "/chat/new/", f"/chat/{self.room.pk}/",
        ])
        self.assertRedirects(self.client.get("/account/"), "/profile/settings/")

    def test_editing_an_event_updates_it(self):
        self.client.force_login(self.owner)
        self.client.post(f"/events/{self.event.pk}/edit/", {
            "title": "Moved", "description": "x", "location": "Room 2", "starts_at": "2030-01-01T10:00",
        })
        self.assertEqual(list(Event.objects.values_list("title", flat=True)), ["Moved"])

    def test_only_owners_can_edit(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get("/chess-club/settings/").status_code, 403)
        self.assertEqual(self.client.get(f"/events/{self.event.pk}/edit/").status_code, 404)

    def test_joining_a_club(self):
        self.client.force_login(self.other)
        self.client.post("/chess-club/membership/")
        self.assertTrue(self.club.active_memberships.filter(profile=self.other.profile).exists())

    def test_outsiders_cannot_open_a_room(self):
        self.client.force_login(self.other)
        file = SimpleUploadedFile("a.txt", b"hi")
        self.assertEqual(self.client.get(f"/chat/{self.room.pk}/").status_code, 404)
        self.assertEqual(self.client.post(f"/chat/{self.room.pk}/upload/", {"file": file}).status_code, 404)
        self.assertNotContains(self.client.get("/chat/"), "Study Group")

    def test_direct_chat_is_shared_and_reused(self):
        self.client.force_login(self.owner)
        first = self.client.post("/chat/with/other/")
        self.assertContains(self.client.get(first.url), "other")
        self.client.force_login(self.other)
        self.assertEqual(self.client.post("/chat/with/owner/").url, first.url)
        self.assertContains(self.client.get("/chat/"), "owner")

    def test_creating_a_group(self):
        self.client.force_login(self.owner)
        response = self.client.post("/chat/new/", {"name": "Hackathon Team", "participants": [self.other.pk]})
        room = ChatRoom.objects.get(name="Hackathon Team")
        self.assertRedirects(response, f"/chat/{room.pk}/")
        self.assertEqual(set(room.participants.all()), {self.owner, self.other})

    def test_chat_upload(self):
        self.client.force_login(self.owner)
        file = SimpleUploadedFile("notes.txt", b"hi")
        self.assertEqual(self.client.post(f"/chat/{self.room.pk}/upload/", {"file": file}).status_code, 200)
        self.assertContains(self.client.get(f"/chat/{self.room.pk}/"), ".txt")

    def test_search_engine(self):
        engine = SearchEngine()
        engine.build_index([self.post], [self.owner])
        self.assertEqual(engine.search("first post")[0][0].id, self.post.pk)
        self.assertEqual(engine.correct_query("helo"), "hello")


@override_settings(**LOCAL)
class ChatTests(TransactionTestCase):
    def test_messages_reach_everyone_in_the_room(self):
        ana, ben, eve = (User.objects.create_user(n) for n in ("ana", "ben", "eve"))
        room = ChatRoom.objects.create(name="Study Group")
        room.participants.add(ana, ben)

        def connect(user):
            socket = WebsocketCommunicator(URLRouter(websocket_urlpatterns), f"/ws/chat/{room.pk}/")
            socket.scope["user"] = user
            return socket

        async def run():
            a, b, outsider = connect(ana), connect(ben), connect(eve)
            self.assertTrue((await a.connect())[0])
            self.assertTrue((await b.connect())[0])
            self.assertFalse((await outsider.connect())[0])
            await a.send_json_to({"type": "typing"})
            self.assertEqual(await b.receive_json_from(), {"type": "typing", "user": "ana"})
            await a.send_json_to({"message": "hi"})
            received = await b.receive_json_from()
            self.assertEqual((received["username"], received["message"]), ("ana", "hi"))
            self.assertEqual(await database_sync_to_async(ChatMessage.objects.count)(), 1)
            # Blank and malformed messages are ignored
            await a.send_json_to({"message": "  "})
            await a.send_to(text_data="not json")
            self.assertTrue(await b.receive_nothing())
            await a.disconnect()
            await b.disconnect()

        async_to_sync(run)()
