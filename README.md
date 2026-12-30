<img src="digital_campus/apps/common/static/digital_campus/images/logo.png" alt="Digital Campus" width="220">

# Digital Campus

A social platform for university communities. Students can post, join clubs, organize events and chat in
real time.

Built by Vikram Bhojanala with Django, Channels, PostgreSQL and AWS.

![The home feed, mixing posts and upcoming events](docs/home.png)

## Features

- **Feed:** posts and upcoming events in one stream, with filters and infinite scroll.
- **Posts:** text with image and video attachments, likes and comments.
- **Clubs:** club pages with owner, moderator and member roles. Joining can be open or by request.
- **Events:** hosted by a person or a club, with tags, attachments and attendance, optionally by request.
- **Real-time chat:** group and private rooms over WebSockets, with typing indicators and file sharing.
- **Search:** posts, people, clubs and events, with autocomplete and spelling suggestions.
- **Profiles and follows:** private accounts, follow requests and in-app notifications.

| Clubs | Chat |
|---|---|
| ![A club page](docs/club.png) | ![A chat room](docs/chat.png) |

## Tech stack

| Part | Tools |
|---|---|
| Backend | Python 3.11, Django 5.2, Django REST Framework |
| Real time | Django Channels, Daphne, Redis |
| Data | PostgreSQL in production, SQLite in development |
| Search | RapidFuzz, scikit-learn |
| Front end | Django templates, Bootstrap 4, jQuery |
| Storage and hosting | AWS S3, Elastic Beanstalk |

## Run it locally

You need Python 3.11. No database, Redis or AWS account is required.

```bash
git clone https://github.com/Vikram-12321/digital-campus.git
cd digital-campus/digital_campus

python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
python manage.py migrate
python manage.py create_dummy_data
python manage.py runserver
```

Open <http://localhost:8000> and sign in as `maya` with the password `campus-demo`. The sample data also
includes a chat room at <http://localhost:8000/chat/demo/>. The sample accounts are for local use only, so
don't run `create_dummy_data` on a public server.

Run the tests with:

```bash
python manage.py test
```

## Project structure

```
digital_campus/
├── apps/
│   ├── chat/            WebSocket consumer, rooms, attachments
│   ├── clubs/           Clubs, memberships and roles
│   ├── common/          Feed, shared templates, sample data, tests
│   ├── connections/     Following and follow requests
│   ├── events/          Events, ownership and attendance
│   ├── notifications/   In-app notifications
│   ├── posts/           Posts, comments, likes, attachments
│   ├── search/          Search, autocomplete, ranking
│   └── users/           Accounts and profiles
├── digital_campus/      Settings, URLs, ASGI and WSGI entry points
└── manage.py
```

## Configuration

Settings come from environment variables. [`.env.example`](digital_campus/.env.example) lists them all.
In production, set `DEBUG=false`, a unique `SECRET_KEY`, `ALLOWED_HOSTS`, `DATABASE_URL`, `REDIS_URL` and the
AWS values. Chat needs an ASGI server:

```bash
daphne -b 0.0.0.0 -p 8000 digital_campus.asgi:application
```

## Known limitations

- Chat rooms are created in the Django admin. There is no page for starting one yet.
- Courses, clubs, activity and badges on other people's profiles are placeholder content.
- The TF-IDF engine in `apps/search/engine.py` is built and tested, but the results page still uses keyword
  matching.
