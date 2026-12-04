## Running with Docker

You need Docker Desktop (or Docker Engine with the Compose plugin). Nothing else.

### Option A: pull from GitHub and run (final version)
```
docker compose up --build
```
Builds both images straight from this repository's `main` branch. Then check:
```
curl http://localhost:5000/v1/health
```
Demo student login: `demo_student` / `demo123`.

### Option B: development (uses your local files, reloads on save)
```
docker compose -f docker-compose.dev.yml up --build
```

### Useful commands
- Stop: `docker compose down`
- Stop and wipe the database so `schema.sql` and `seed.sql` load again: `docker compose down -v`
- See logs: `docker compose logs -f app`
- Change passwords or allowed websites: copy `.env.example` to `.env` and edit it.

The database loads `schema.sql` then `seed.sql` only when its data volume is empty,
so after editing either file run `down -v` first.
