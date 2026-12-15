# Demo deployment checklist: demo content

Project `adrb` (compose project name), service `web`. Every action on the demo host needs the owner's OK.
Demo photos (`content/demo/media/`) are excluded from the image by `.dockerignore`; they are copied to the host separately.

1. Back up the database first (before any data operation).
2. Set `DEMO_CONTENT_ENABLED=true` in the demo `.env` (production default is `false`; leave it unset there). Recreate the stack so the variable is picked up:
   `docker compose -p adrb up -d web`
3. Copy the photos into the running container (the folder must end up as `/app/content/demo/media`):
   `docker compose -p adrb cp content/demo/media web:/app/content/demo/`
   Also make sure `content/demo/media.json` is present (it is in the image).
4. Load the demo examples (events, blog, observations):
   `docker compose -p adrb exec web python manage.py load_content --demo`
5. Attach the photos with their authorship:
   `docker compose -p adrb exec web python manage.py load_demo_media`
6. Check: `/health`, a few pages with photos (credit is visible).

Note: files copied with `cp` live in the container layer; after `up --force-recreate` or an image update repeat step 3.

## Removing the demo photos

`docker compose -p adrb exec web python manage.py load_demo_media --remove`

Then set `DEMO_CONTENT_ENABLED=false` (or remove it) in `.env` and recreate `web`. Rollback of step 4 is a restore from the step 1 backup.

## Image check (AC-30)

`docker build --target dev -t adrb-ac30 .` then `docker run --rm adrb-ac30 ls /app/content/demo` must not list `media`.
