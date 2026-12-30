# apps/common/management/commands/create_dummy_data.py

from django.contrib.staticfiles import finders
from django.core.files import File
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from django.db import transaction
from django.utils.text import slugify
import random

from apps.chat.models import ChatRoom
from apps.users.models import Profile
from apps.clubs.models import Club, ClubMembership
from apps.posts.models import Post
from apps.events.models import Event, EventOwnership, AttendanceRecord

USERS = ["maya", "daniel", "priya", "lucas", "amira", "owen", "sofia", "ethan", "grace", "noah"]

# name, description, two events
CLUBS = [
    ("Chess Club", "Casual and competitive chess, all levels welcome.", ["Blitz Night", "Beginner Workshop"]),
    ("Robotics Society", "We design, build and race robots.", ["Open Build Session", "Line-Follower Race"]),
    ("Film Society", "Weekly screenings and discussion.", ["Classic Film Screening", "Short Film Showcase"]),
    ("Outdoors Club", "Hikes, climbs and camping trips.", ["Sunrise Hike", "Indoor Climbing Trip"]),
    ("Data Science Club", "Projects, talks and competitions.", ["Intro to Machine Learning", "Mini Datathon"]),
]

POSTS = [
    ("Best quiet study spots?", "Exams are coming up. Where do you go when the library is full?"),
    ("Selling a first-year calculus textbook", "Good condition, a few highlighted pages. Message me if interested."),
    ("Study group for linear algebra", "We meet twice a week and work through past problem sets."),
    ("Lost: blue water bottle", "I think I left it in the main lecture hall on Tuesday."),
    ("Looking for a hackathon team", "I do front end and some design. Need two more people."),
]


class Command(BaseCommand):
    help = "Create dummy users, clubs, posts, events, and attendance records"

    def handle(self, *args, **options):
        # Profiles without a picture point at this file
        if not default_storage.exists("profile_pics/default.jpg"):
            with open(finders.find("digital_campus/images/default.jpg"), "rb") as f:
                default_storage.save("profile_pics/default.jpg", File(f))

        with transaction.atomic():
            # 1) Users & Profiles
            users = []
            for username in USERS:
                email = f"{username}@example.com"
                u, created = User.objects.get_or_create(
                    username=username,
                    defaults={'email': email}
                )
                if created:
                    u.set_password("campus-demo")
                    u.save()
                # Create or ensure Profile exists
                Profile.objects.get_or_create(
                    user=u,
                    defaults={'bio': 'Student on Digital Campus.'}
                )
                users.append(u)

            # 2) Clubs & Memberships
            clubs = []
            for name, description, _ in CLUBS:
                slug = slugify(name)
                c, _ = Club.objects.get_or_create(
                    slug=slug,
                    defaults={'name': name, 'description': description}
                )
                clubs.append(c)
                # Assign one random owner
                owner = random.choice(users)
                ClubMembership.objects.get_or_create(
                    profile=owner.profile,
                    club=c,
                    defaults={'role': 'owner'}
                )
                # Assign up to 3 other members
                others = [u for u in users if u != owner]
                k = min(len(others), 3)
                if k > 0:
                    for m in random.sample(others, k):
                        ClubMembership.objects.get_or_create(
                            profile=m.profile,
                            club=c,
                            defaults={'role': 'member'}
                        )

            room, _ = ChatRoom.objects.get_or_create(name="Study Group")
            room.participants.add(*users)

            # 3) Posts
            posts = []
            for i, (title, content) in enumerate(POSTS):
                author = users[i]
                p, _ = Post.objects.get_or_create(
                    title=title,
                    author=author,
                    defaults={'content': content}
                )
                posts.append(p)

            # 4) Events
            events = []
            # Club-hosted events
            for c, (_, _, titles) in zip(clubs, CLUBS):
                for title in titles:
                    start = timezone.now() + timezone.timedelta(days=random.randint(1, 14))
                    e, _ = Event.objects.get_or_create(
                        title=title,
                        club=c,
                        defaults={
                            'description': f'Hosted by the {c.name}. Everyone is welcome.',
                            'location': 'Student Centre',
                            'starts_at': start,
                            'ends_at': start + timezone.timedelta(hours=2),
                            'created_by': random.choice(users),
                        }
                    )
                    EventOwnership.objects.get_or_create(event=e, club=c)
                    # Add some tags if taggit used
                    try:
                        e.requirements.add('All levels')
                    except Exception:
                        pass
                    events.append(e)
            # User-hosted events
            for author, title in zip(users, ["Board Games Evening", "Campus Photo Walk", "Exam Study Session"]):
                start = timezone.now() + timezone.timedelta(days=random.randint(1, 10))
                e, _ = Event.objects.get_or_create(
                    title=title,
                    created_by=author,
                    defaults={
                        'description': 'Open to anyone who wants to come along.',
                        'location': 'Common Room',
                        'starts_at': start,
                        'ends_at': start + timezone.timedelta(hours=1),
                    }
                )
                EventOwnership.objects.get_or_create(event=e, user=author)
                events.append(e)

            # 5) AttendanceRecords
            for e in events:
                # random number of attendees up to total users
                max_att = len(users)
                num_att = random.randint(0, max_att)
                if num_att > 0:
                    for u in random.sample(users, num_att):
                        status = random.choice([
                            AttendanceRecord.STATUS_REQUESTED,
                            AttendanceRecord.STATUS_ATTENDING
                        ])
                        rec, _ = AttendanceRecord.objects.get_or_create(
                            event=e,
                            user=u,
                            defaults={'status': status}
                        )
                        if status == AttendanceRecord.STATUS_ATTENDING:
                            rec.responded_at = timezone.now()
                            rec.save()

            self.stdout.write(self.style.SUCCESS("Dummy data created successfully!"))
