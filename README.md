# Study Buddy

A generic, self-hostable study tool for flashcards and quizzes. See the [design doc](docs/design.md).

- `frontend/`: [Nuxt](https://nuxt.com) single-page app
- `backend/`: [FastAPI](https://fastapi.tiangolo.com) API, served under `/api`

You need Node 24, Python 3.14 and `make`.

```bash
make install
make dev      # app on http://localhost:3000, API docs on http://localhost:8000/api/docs
make types    # after changing the API
make -j test
make build
```
