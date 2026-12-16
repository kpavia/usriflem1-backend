# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Django backend for usriflem1.com — a reference site for the M1 Garand rifle. The core
feature is a serial-number lookup: given a serial number and manufacturer, it identifies
the rifle's production date and the parts (op rod, bolt, bullet guide, trigger group,
stock cartouche, etc.) that were fitted to it based on documented serial-number ranges.
It also offers a Springfield Research Service (SRS) record lookup and a list of embedded
videos.

The site is mid-migration from server-rendered Django templates to a separate React
frontend. Only the homepage template (`/`) remains; everything else, including the videos
page (`/videos` on the frontend), is served from DRF endpoints under `/api/v1/` (served from
`api.usriflem1.com`).

## Commands

All Django commands are run from `src/` (that's where `manage.py` lives).

```bash
cd src
python manage.py runserver         # dev server
python manage.py migrate           # apply migrations
python manage.py makemigrations m1 # after changing src/m1/models.py
python manage.py test m1           # run app tests (see note below on m1/tests.py)
python manage.py createsuperuser
```

Dependencies are installed from `requirements.txt` at the repo root (not `src/`).

There is no lint config, formatter config, or CI test stage in this repo — the Bitbucket
pipeline (`bitbucket-pipelines.yml`) only force-pushes `master` to Heroku on push, with no
test/build step. Note the local default branch is `main`, not `master`.

## Settings and local dev gotcha

`core/settings/__init__.py` tries to import `core/settings/local.py` first and falls back
to `core/settings/production.py` if that import fails (e.g. on Heroku). Shared settings
(`INSTALLED_APPS`, middleware, `ALLOWED_HOSTS`, etc.) live in `__init__.py` itself.

**`local.py` is gitignored** (`src/*/settings/local.py`), so it only exists on the dev
machine and is lost if the machine is rebuilt. It defines `SECRET_KEY`, `DEBUG = True`, a
SQLite `DATABASES` at `src/db.sqlite3` (also gitignored), and `CORS_ALLOWED_ORIGINS` for
local React dev servers (`localhost:3000`, `localhost:5173`). If it's missing, settings fall
back to `production.py`, which fails at import unless `SECRET_KEY` and `DATABASE_URL` are set.
`manage.py` commands run non-interactively (no prompts).

To refresh the local DB with production `m1` data (parts, receivers, SRS, videos — not
users) from the Heroku app `usriflem1` (requires `heroku login`):

```bash
cd src
heroku run --no-tty -a usriflem1 "cd src && python manage.py dumpdata m1 --indent 1" > /tmp/m1_prod.json
python manage.py migrate
python manage.py flush --no-input   # only if the local DB already has data
python manage.py loaddata /tmp/m1_prod.json
```

`dumpdata` runs on a one-off dyno, so prod credentials never touch the local machine. Check
that local and prod are on the same migration (`showmigrations m1` on both) before loading.

The Django test client's default host `testserver` is not in `ALLOWED_HOSTS`; use
`Client(HTTP_HOST='localhost')` for ad-hoc requests from `manage.py shell` (`TestCase`
handles this itself).

`production.py` is what Heroku uses via the `Procfile` (`gunicorn src.core.wsgi --preload`).
It sets `DEBUG` from the `DEBUG` env var and restricts CORS to `https://usriflem1.com` and
`https://www.usriflem1.com`. It also enforces HTTPS: `SECURE_PROXY_SSL_HEADER` (required
on Heroku, which terminates TLS at its router — removing it makes `SECURE_SSL_REDIRECT`
loop), `SECURE_SSL_REDIRECT`, secure session/CSRF cookies, and HSTS. `SECURE_HSTS_SECONDS`
starts at 3600 (1 hour) and is meant to be raised to 31536000 (1 year) once HTTPS is
confirmed working; HSTS include-subdomains and preload are deliberately off, so `check
--deploy` warns about them (W005, W021) — that's expected.

## Architecture

Three Django apps under `src/`:

- **`m1`** — the actual product. Models for every part category (`Receiver`, `OpRod`,
  `Bolt`, `BulletGuide`, `TriggerHousing`, `TriggerGuard`, `Trigger`, `Safety`, `Hammer`,
  `Cartouche`, `Follower`), plus `Srs`/`SRSVolume`/`Firearm` (SRS records) and `Video`.
  Nearly every part model shares the same shape: `maker`, a `drawing_number`, a
  `[starting_serial, ending_serial]` range, and optional `notes`. There's no shared base
  class for this — it's intentionally repeated per model. Deviations to be aware of:
  - `Receiver` and `OpRod` only allow makers `SA`/`W`; the other part models also allow
    `IHC`/`HR`. The API's maker validation uses `Receiver.MAKER_CHOICES`, so only `SA`/`W`
    are accepted for lookups.
  - `Receiver` has `month`/`year` instead of `drawing_number`/`notes`.
  - `OpRod` also has `year_range_start`/`year_range_end` (post-war rods with no serial range).
  - `Bolt` has no `notes`; `Cartouche` uses `cartouche` instead of `drawing_number`.
- **`user`** — custom auth user (`AUTH_USER_MODEL = 'user.User'`), extends
  `AbstractUser` with unique `email` and `uuid`. Has a `Profile` model.
- **`account`** — thin `Account` model (one-to-one with `User`, plus a `uuid`). Views/tests
  are still stubs.

### Routes

| Route | View | Purpose |
|---|---|---|
| `/` | `index` | Template homepage with the serial-number form |
| `/admin/` | Django admin | All `m1` models are registered (data entry happens here) |
| `/api/v1/videos/` | `VideoListView` | Video list for the React frontend |
| `/api/v1/serial-number/lookup/?serial_number=&maker=` | `SerialNumberView` | Returns the raw `rifle_data` dict |
| `/api/v1/srs/lookup/?serial_number=` | `SrsLookupView` | Returns `{serial_number, records, count}` of `Srs` rows |

Root URLs are in `core/urls.py`; API URLs are in `m1/urls.py` (included under `api/`).

### The serial-number lookup pipeline

`m1/tasks.py::rifle_data(data)` is the core. It looks up the `Receiver` whose serial range
contains the s/n (this gives month/year of production), then independently queries every
other part model (`get_op_rod`, `get_bolt`, `get_bullet_guide`, `get_cartouche`,
`get_trigger_housing`, `get_trigger_guards`, `get_triggers`, `get_safeties`,
`get_hammers`, `get_followers`) via the same `maker` + serial-range-containment pattern,
and assembles one dict describing every part likely fitted to that rifle. If no `Receiver`
matches, it returns `{}`.

Note: `get_op_rod`, `get_bolt`, and `get_bullet_guide` load all rows for the maker and
compare serials in Python; the rest filter in the DB with `starting_serial__lte` /
`ending_serial__gte`. Prefer the DB-filter style for new lookups — the Python-side ones
will `TypeError` on rows with null serials (only `get_op_rod` excludes nulls).

Two callers:
- **`SerialNumberView`** (API) validates query params with `SerialNumberMakerSerializer`
  (digits only, ≤ 6,100,500, maker uppercased and checked against `Receiver.MAKER_CHOICES`)
  and returns the `rifle_data` dict as-is — its keys are the API contract with the
  frontend.
- **`index`** (template) validates `RifleDateForm` (`m1/forms.py`) and reshapes the dict
  into human-readable strings in `context['rifle']`; on no match it re-renders with
  `error: True`.

When adding a new part category: add a model in `m1/models.py` following the existing
`maker`/`drawing_number`/`starting_serial`/`ending_serial`/`notes` shape, add a
`get_<part>(sn, maker)` lookup function in `m1/tasks.py` mirroring the DB-filter ones, wire
it into `rifle_data` (this automatically adds it to the API response — coordinate with the
frontend), register it in `m1/admin.py`, and add a line to the `context['rifle']` dict in
`m1/views.py::index` if the template page should show it.

### SRS lookup

`SrsLookupView` validates `serial_number` with `SrsSerialNumberSerializer` (integer,
0–6,100,499) and returns every `Srs` row with that serial, serialized by
`SrsLookupSerializer` (`firearm` as its string name, `source` from the related
`SRSVolume`). Multiple records per serial are expected (different firearms/volumes).

### Video API

`VideoListView` (DRF `ListAPIView`, `m1/serializers.py::VideoSerializer`) is exposed at
`/api/v1/videos/` for the frontend's `/videos` page, ordered by a custom category rank
(military, then maintenance, then production history) and `order` within category. Adding
a video only requires a `Video` row (via admin). `Video.Meta` also has its own default
`ordering = ['category', 'order']` and a unique constraint on `(category, order)` — keep
both orderings in mind if you touch video sort logic, since the view's `category_rank`
intentionally differs from the model's declared category order.

## Known issues

Present in the code as of this writing — verify before relying on them:

- In `index`, if `rifle_data` raises, the `except` only prints, and the following
  `if not rifle` hits an `UnboundLocalError`.
- In `index`, the op-rod line says "with a s/n range of" but interpolates `notes`, not
  `sn_range`.
- `index` displays any non-`SA` maker as "Winchester Repeating Arms".
- `LOGIN_URL = 'login'` and the email SMTP settings refer to auth flows that don't exist.

## Tests

`m1/tests.py` is a real `django.test.TestCase` suite, run by `python manage.py test` (from
`src/`). Each test creates its own rows, so it doesn't depend on the contents of the local DB.
It covers the per-part lookups in `m1/tasks.py`, `rifle_data`, `RifleDateForm`, the `index`
view, the `Video` model constraint, and `/api/v1/videos/`. Tests marked `@expectedFailure`
document known bugs (e.g. Python-side lookups crashing on null serials) — when fixing one,
remove its decorator. There are no tests yet for `SerialNumberView` or `SrsLookupView`, and
`user/tests.py` / `account/tests.py` are empty stubs.

**Python versions:** both Heroku and the dev venv run Python 3.14 (`.python-version`).
Django 5.2 supports 3.14 only from 5.2.8 onward — don't pin Django below that, or the
`IndexViewTests` break (`AttributeError: 'super' object has no attribute 'dicts'`).
A `UserWarning: No directory at: .../staticfiles/` during tests just means `collectstatic`
hasn't been run locally; it's harmless.
