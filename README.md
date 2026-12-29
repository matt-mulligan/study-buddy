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

The local password is `study-buddy`. Change it in `backend/.env`.

## Deploying

The app needs these environment variables:

| Name | Value |
|---|---|
| `DATABASE_URL` | A Postgres address. Neon's Vercel integration sets this for you |
| `APP_PASSWORD` | The password for logging in. Make it long, as it is all that protects your data |
| `SESSION_SECRET` | At least 32 random characters, for example from `openssl rand -hex 32` |

Database changes are applied during each deploy. If one fails, the deploy stops and the previous version stays up.
