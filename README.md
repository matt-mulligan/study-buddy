# Study Buddy

A generic, self-hostable study tool for flashcards and quizzes. See the [design doc](docs/design.md).

- `frontend/`: [Nuxt](https://nuxt.com) single-page app
- `backend/`: [FastAPI](https://fastapi.tiangolo.com) API, served under `/api`

You need Node 24, Python 3.14, Docker and `make`. Docker runs the local database.

```bash
make install
make dev      # app on http://localhost:3000, API docs on http://localhost:8000/api/docs
make types    # after changing the API
make -j test
make build
```

The first time, the app asks for the site password, which is `study-buddy` locally, and then for your own username and password. Settings for local use are in `backend/.env`.

## Settings

`backend/study.toml` sets the time zone, the starting number of cards per session, the longest gap between reviews, and the most people who can have an account. **Set `timezone` to your own**, as it decides when cards become due.

## Deploying

The app needs these environment variables:

| Name | Value |
|---|---|
| `DATABASE_URL` | A Postgres address. Neon's Vercel integration sets this for you |
| `APP_PASSWORD` | The site password. You need it once to set up your own account, and again if you forget your login. Make it long |
| `SIGNUP_CODE` | Optional. Lets people who have it create an account. At least 16 random characters, for example from `openssl rand -hex 16`. Without it, sign-ups are closed |
| `SESSION_SECRET` | At least 32 random characters, for example from `openssl rand -hex 32` |

Open the site straight after the first deploy and set up your account. To let other people in, send them the sign-up link from your account page. If you forget your own login, go to `/setup`.

Database changes are applied during each deploy. If one fails, the deploy stops and the previous version stays up.
