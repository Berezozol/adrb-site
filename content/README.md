# Initial content (`content/`)

Fixtures for the stage 2 content (events and blog of stage 3: see the last part of this file): `loaddata` JSON with explicit `pk` values (from 1 in each model). Translatable fields are stored as a triple, as in `core/0002`: `name` = `name_sr` (Serbian Cyrillic), `name_en` (English). `sr-latn` is not stored. All `photo` fields are empty.

Load them on an empty database only: `python manage.py load_content` (`--path content`). The command refuses to run if any target table already has rows.

Source: the old site adrb.org (WordPress), read-only, 2026-11-21 (the import date). 11 requests in total (limit 12): `robots.txt` (allowed `/wp-json/`), the page list of the WP REST API, 8 pages by id, the home page HTML. Images were not requested. One thread, pause of at least 3 s, generic User-Agent `adrb-site-content-import`. Raw responses were kept outside the repository.

## Files

| File | Objects | Source pages (`modified` on the old site) |
|---|---|---|
| `founders.json` | 4 `HistorySection`, 14 `Person` (2 founders, 12 presidents, 0 board) | `/istorija-drustva/` (2026-05-11), `/predsednici-drustva/` (2024-07-23), `/o-drustvu/` (2025-05-20) |
| `telescopes.json` | 3 `Telescope` | `/opservatorija/` (2026-06-21), `/narodna-opservartorija/` (2023-08-31), `/predsednici-drustva/` (Danić biography) |
| `prices.json` | 9 `PriceItem` | `/opservatorija/`, `/planetarijum-2/` (2026-09-08), `/clanarina/` (2026-08-08), `/o-drustvu/`, `/narodna-opservartorija/` |
| `schedule.json` | 3 `OpeningHours`, 0 `Meeting` | `/` (home page, 2026-10-05), `/o-drustvu/`, `/planetarijum-2/` |

Page ids fetched: 6583, 6405, 5033, 786, 757, 7458, 4945 (`/kontakt/`), 72. `/kontakt/` was read only to compare with `core.SiteSettings` (see below); nothing from it is in the fixtures.

## What was rewritten

Texts are rewritten, not copied: typos fixed (for example "пуних шест", "на тереси", a Latin letter inside a Cyrillic word), duplicates removed, WordPress/Elementor markup, anchors and image placeholders dropped. Biographies were shortened to the facts the old pages state; nothing was added from outside the pages except the English translation. Mixed-script check on all `_sr` fields: no mixed words. Life years of presidents are in the biography text; `year_from`/`year_to` of a president are the term.

Founders (`Person`, role `founder`): Đorđe Nikolić (explicitly "founder of the Society") and Slobodanka Dimitrijević (the old text calls her one of the founders of the Academic Astronomical Society, 1934, and of the civic association, 1935). They also appear as presidents, so each has two records.

## Open items in the data (all in the questions below)

- Observation times: the home page says Friday and Saturday 20:00-22:00 all year; the "About" page says from 20:00 in winter and from 21:00 in summer. Loaded as the seasonal version with `closes_at` empty and a visible note "check by phone" (decision 14 of the stage 2 specification). The planetarium (Saturday from 19:00) is not disputed.
- Prices disagree between old pages (table below). Where pages disagree, the most recently modified page was loaded and the row carries a visible note "price not confirmed". This is a placeholder, not a decision.
- Telescopes: the list is incomplete (only what the pages name). Not confirmed with the society.

| Item | `/o-drustvu/` (2025-05) | `/narodna-opservartorija/` (2023-08) | `/opservatorija/` (2026-06) | `/planetarijum-2/` (2026-09) | Loaded |
|---|---|---|---|---|---|
| Night observation, adult | 100 | 200 | 400 | - | 400 |
| Night observation, child under 7 | 50 | 100 | "400" (obvious typo) | - | not loaded |
| Terrace visit (day), adult | 100 | 100 | - | - | 100 |
| Terrace visit (day), child under 7 | free | free | - | - | free |
| Group at the Observatory (30+) | 200 | - | - | - | 200 |
| Planetarium, adult | - | - | - | 300 | 300 |
| Planetarium, group (30+) | - | - | - | 400 | 400 |
| Members, observatory / planetarium | - | - | free | free | free |
| Membership per year | - | - | - | - | 1400 (`/clanarina/`, same as the known facts) |

Zeiss refractor: 110/2030 on `/opservatorija/` (the detailed article reads the value engraved on the objective), 110/2000 on `/istorija-drustva/`, 110/2040 on `/narodna-opservartorija/`. Loaded: 110/2030.

## What was not transferred

- Directions to the Observatory (three long routes, repeated twice on `/o-drustvu/`): there is no model for them; they belong on the "Contact" page. Question 11.
- Marketing text about what is visible through the telescope, panorama description, planetarium advertising: not history, not data.
- Weekday daytime hours of the Observatory from the 2023 page (Tue-Thu 9-16, Fri-Sat 15-22): contradicts the newer pages; question 6.
- Planetarium rules (15 minutes' lateness, 50% of the prepayment kept): only the 15 minutes lateness went into the group price note; the cancellation rule is not in the model. Question 12.
- Payment instructions for membership (IPS QR code, payment slip): no model. The account number is the same as in `SiteSettings` data (see below).
- Events and news on the home page (beginners' school, 26th Belgrade Astronomical Meetings, 43rd Belgrade Astronomical Weekend, assembly, 107th course): stage 3 (`Event`, `Post`).
- Panoramic telescope on the terrace and "a number of other telescopes, 6-33 cm": no individual data; question 2.
- The anecdote about the American general and the objective, the mother's remark about night observing, details of Đuričić's dismissal as mayor: left out as not needed.
- Authorship line "Милан Јеличић" under the presidents' biographies: not carried over; question 9.
- Pages unrelated to the stage: `/qr-1/`, `/politika-privatnosti/`, `/test/`, `/zivot-i-delatnost-rudjera-boskovica/`, `/homepage-2/`, `/izdanja-2/`, `/lokacije/`, `/vasiona/`, blog pages: not requested.

## Spam and external links

Not followed (no requests were made to them). Not transferred to the fixtures.

- `https://kattwilliams-tour.com/` in the text of `/o-drustvu/` — looks like SEO spam. Not transferred. Question 5.
- `https://www.astromm.space/profesor-danic` (two places on `/predsednici-drustva/`, a link to a site about Prof. Danić): not transferred; needs checking before use.
- Home page: `https://www.facebook.com/groups/12774192402/` (a Facebook group, not a page), `https://www.instagram.com/adrb.bg/`, three `https://maps.app.goo.gl/...` links (`fk13YJPcsLNADkup9`, `UYba3afRGgosHiys7`, `dJZ3ZfNuDkdTgq1x7`; two venues and probably the two "Location" buttons). Not transferred. The Facebook/Instagram fields of `SiteSettings` belong to the team lead.
- Links to adrb.org itself (sections, events, news) were dropped with the markup.

## Images (permission needed)

Nothing was downloaded, nothing is referenced in the fixtures. Permission of the society is needed before any of these is used (all under `https://adrb.org/wp-content/uploads/`):

- `/o-drustvu/`: `2022/04/Planetarijum5.jpg`, `2024/06/1280px-Belgrade_Planetarium_closeup-e1718966931696.jpg` (the name suggests a Wikimedia Commons photo, so the licence is separate), `2024/06/IMG_0026.jpg`
- `/opservatorija/`: `2024/05/viber_image_2024-05-24_15-22-46-852.jpg`, `2026/06/Picture1.png` ... `Picture4.png`, `Picture5.jpg` (figures of the Zeiss article: historical photos, copyright of the authors/archives; candidates for the Zeiss and Otway telescope cards)
- `/planetarijum-2/`: `2022/04/Planetarijum4-e1650040406452.jpg`, `2022/04/Planetarijum5.jpg`, `2024/05/viber_image_2024-05-24_17-21-00-108.jpg`, `2024/06/IMG_0020-jpg-scaled.jpg`, `2024/08/planetarijum-new.jpg`
- `/kontakt/`: `2024/05/viber_image_2024-05-24_17-21-01-069.jpg`
- `/narodna-opservartorija/`: `2019/07/kurs.jpeg`
- `/clanarina/`: `2022/04/Uplatnica-1-e1650552317683.png` (payment slip, not for the site)
- Home page: `2024/05/kula-donji-grad.jpg`, `2026/08/planetarijum-new22.jpg`, logo `2024/05/logo-transparent-scaled.png`
- Portraits of founders and presidents: none found on the pages read.

## Check against `core.SiteSettings` (team lead)

`/kontakt/` states: Горњи град 16, Калемегдан, Београд; tel. 011 303-2133 (the planetarium page also has `tel:+381113032133`); adrb@adrb.org; PIB 100053143; registration number 07024142; activity code 9412 "Делатности струковних удружења"; giro account 205-29948-66 (the same as the payment account on `/clanarina/`). The migration `core/0002` sets name, address, phone and e-mail (they match); PIB, registration number and bank account are not set there. Not changed (not my zone).

## Questions to the society

1. Observation start: from 20:00 in winter and 21:00 in summer, or 20:00 to 22:00 all year? What is the end time? When does "summer" start (clock change)?
2. Current list of telescopes and their parameters: Zeiss 110/2030 or 110/2000 or 110/2040? Is the TAL 200 K a reflector or a Klevtsov catadioptric? Is the Otway refractor on the terrace the same instrument as the "OTWAY 100/1600" objective donated by Prof. Danić, and where is it now? The panoramic telescope and the "other telescopes 6-33 cm": parameters, which are used at public events?
3. Are there regular meetings of members (sections, meeting days)? None are on the old site; the `Meeting` table is empty.
4. May the photos of the old site (list above) be used? Who owns them? Are there portraits of presidents?
5. The link `kattwilliams-tour.com` in the text of "About the society": was the site hacked?
6. Is the night-observation ticket 100, 200 or 400 dinars; children under 7: 50, 100 or free? Is the terrace daytime visit (100, children free) still offered and on which days (the 2023 page: Tue-Thu 9-16, Fri-Sat 15-22)? Is the Observatory group price 200? Planetarium 300 (individual) and 400 (group)?
7. Is the membership of 1400 dinars per year (with a subscription to Vasiona) still correct? It matches the known facts and `/clanarina/`.
8. Life years of Prof. Jelena Milogradov-Turin: 1936-2011 (list) or 1935-2011 (her biography)? Dates and facts on the 50 years of the Society in "Записи и сећања": the old text says 1964 "for 50 years of the Society", which does not match the founding year 1934 (left out).
9. May the biographies be reused (the old page signs them "Милан Јеличић"); should the author be credited on the site?
10. Who is on the Management Board (управа) now, and which of them should be shown? The old pages give only the president. The list of the founders: are Nikolić and Dimitrijević the only ones to name?
11. Should the directions to the Observatory and the Planetarium (three routes in the old text) go onto the "Contact" page?
12. The cancellation and lateness rules for group visits of the Planetarium (15 minutes; 50% of prepayment kept): publish them? Where?

---

# Stage 3: events and blog (`events.json`, `blog.json`)

Fixtures with explicit `pk` from 1, translatable fields as a triple (`title` = `title_sr`, `title_en`, as in stage 2), explicit `slug`, `uid` (UUID4), all times in UTC with `Z`. `cover` is empty everywhere. Load them after the stage 2 data with `python manage.py load_content events blog` (only into empty `events_*` / `blog_*` tables).

## Source and requests

The old site adrb.org (WordPress REST API), read-only, 2026-11-21. **6 requests** (limit 12), one thread, pause of 2-3 s, `User-Agent: adrb-site-content-import`. `robots.txt` was not requested (checked earlier by the team lead). Images were not requested. Raw responses were kept outside the repository (the container's `/tmp`, which does not survive a rebuild).

1. `GET /wp-json/wp/v2/types?_fields=slug,name,rest_base` - empty list: no plugin post type for events (events are ordinary posts).
2. `GET /wp-json/wp/v2/categories?per_page=100&_fields=id,name,slug,count` - "Активности" (id 43, 26 posts), "Вести" (id 114, 10), "Догађаји" (id 44, 1), "Uncategorized" (0).
3. `GET /wp-json/wp/v2/posts?per_page=100&after=2024-11-21T00:00:00&_fields=id,date,date_gmt,modified,slug,link,title,categories,tags` - 10 posts in total (`X-WP-Total: 10`), none with tags.
4. `GET /wp-json/wp/v2/posts?include=8670,8660,8582,8541,8410,8395,8327,8324,8021,7986&per_page=100&_fields=…,excerpt,content,…` - texts of all 10.
5. `GET /wp-json/wp/v2/pages?search=Активности&_fields=id,slug,link,title,content,modified` - no "Активности" page exists (the search returned 4 unrelated pages: home copy, history, locations, "about" copy); "Активности" is only a post category.
6. `GET /` (HTML) - the event list on the home page (it lists the same posts; older "Вести" items there are from 2024, out of scope).

Not made: tags (no post has tags) and plugin events (no such type).

How the old site works: events are posts of the category "Активности" (URL `/aktivnosti/<slug>/`), news are posts of "Вести" (`/vesti/<slug>/`). A post has no event date field: the date of the event is only in the text (or in an image). The WordPress timezone is a fixed UTC+1 (`date` = `date_gmt` + 1 h also in summer).

## Files

| File | Objects | Source posts (WP id) |
|---|---|---|
| `events.json` | 7 `events.event` (pk 1-7, ordered by start) | 7986, 8021, 8324, 8395, 8410, 8582, 8670 |
| `blog.json` | 0 `blog.tag`, 1 `blog.post` | 8541 |

`created_at` = `date_gmt` of the post, `updated_at` = `modified` minus 1 h (WordPress local time to UTC), `published_at` = `date_gmt`. All events are `published`; none is `cancelled` (the old site has no such notices). `blog.json` has no tags: the old posts have none, and none were invented.

| pk | Event | Kind | Local start - end (Belgrade) | Price |
|---|---|---|---|---|
| 1 | 107th course for beginners (WP 7986) | `course` | 2025-04-04 17:00 - 19:00 (first lecture) | not stated |
| 2 | 25th Belgrade Astronomical Meetings (8021) | `other` | 2025-06-21 12:00 - 2025-06-22 14:30 (*) | free |
| 3 | Total lunar eclipse, 7 Sept 2025 (8324) | `observation` | 2025-09-07 19:00 - 22:56 (*) | not stated |
| 4 | Astronomy School 2026, 109th course (8395) | `course` | 2026-04-11 17:00 - 19:00 (first lecture) | not stated |
| 5 | General Assembly (8410) | `assembly` | 2026-04-18 12:00 - 14:00 (*) | not stated |
| 6 | 43rd Belgrade Astronomy Weekend (8582) | `weekend` | 2026-07-04 12:00 - 2026-07-05 15:00 | free |
| 7 | Astronomy School, autumn 2026, 110th course (8670) | `course` | 2026-10-10 17:00 - 19:00 (first lecture) | free (the course) |

(*) assumed end, see "Assumptions". The post: "Почетак лета 2026. године" (`kind` news, author "Бранко Миловановић", 2026-06-21).

## Selection (decision 23)

Events: starting on or after 2024-11-21 (24 months). Posts: published on or after 2025-11-21 (12 months), at most 20.

Left out:
- WP 8660 "26. Београдски астрономски сусрети" (post of 2026-09-28): **the date of the event is not in the text** (probably only on the three images). An event needs a start, so it was not loaded. Question 14.
- WP 8327 "Јесен почиње у понедељак 22.9.2025" (news, 2025-09-03): older than 12 months. Only one news post (8541) is inside the window, so the blog is nearly empty. First candidate if the society wants a wider window.
- Older news from the home page list (2024: "Привремени мини Месец" 2024-10-01, "Представљање Аутостоперског водича кроз фантастику" 2024-07-11): not requested, outside both windows.
- The 107th course (WP 7986) is also in the categories "Вести" and "Догађаји"; loaded once, as an event.

## What was rewritten

Texts are rewritten, not copied: ALL CAPS titles in normal case, "XXV" became "25.", typos fixed ("ха истоку" to "на истоку", "о полусенке", "Земљиних сенке", "постање" to "постанак"), Latin letters inside Cyrillic words fixed ("Aстрономско", "Tеоријски", "od 20:30ч", "Jesen"), tables turned into lists, signatures dropped (the "АДРБ" line, "Branko Milovanović" under announcements), images and WordPress markup dropped. Body HTML uses only `p, strong, em, ul, ol, li, h2, h3` (no `<a>`, no images, no `wp-content`). Mixed-script check on all `_sr` fields: no mixed words.

Course schedules (32 lectures) are kept as a list of days, two lectures per day. Each course is one event starting at its first lecture (decision 4); the other dates are in the text.

English: full translation in all `_en` fields (`title`, `summary`, `description`, `location`, `author_name`, `excerpt`, `body`). `price_note` and `cover_alt` are empty (no source). Personal names are transcribed to Latin (Bošković, Racković, Gašić ...); names that were already Latin on the old pages (Branko Milovanović) are kept.

## Assumptions

- **Unknown end of an event.** Where the source gives no end, the end is the start plus 2 h: the assembly (14:00). For the courses the end is the end of the second lecture of the first day (19:00). The meetings (pk 2) end at 14:30: the last talk starts at 14:00 and a 30-minute slot is assumed, as for the other talks. The lunar eclipse (pk 3) runs from moonrise (19:00) to the end of the penumbral phase (22:56), both from the text; the hours of the terrace observation are not stated. The weekend (pk 6) ends at 15:00, the end of the Sunday tour.
- **109th course venue** is not in its text; loaded as the Planetarium (as for the 107th and 110th). Question 17.
- **Location** "Београдски планетаријум, Калемегдан (Доњи град)" is used throughout; the 107th page gives "Булевар војводе Бојовића 5" (kept in the description only).
- `price_rsd` is 0 only where the text says entry is free ("улаз слободан", "курс је бесплатан"); otherwise empty (not shown).
- The author "Бранко Миловановић" of the news post is the signature under the text.
- The Assembly notice is kept with both agendas, including the list of proposed Board members and officers, as published (question 16).
- The date in an event slug is the local (Belgrade) start date.

## External links

The texts contain no links (no `<a href>`). Nothing to check, nothing transferred. No SEO spam found.

## Images (permission needed)

None downloaded, none referenced in the fixtures. Permission of the society is needed before any is used (all under `https://adrb.org/wp-content/uploads/` unless stated):

- WP 8670 (110th course): `2026/10/18034.png.webp` (poster).
- WP 8660 (26th Meetings, not loaded): `2026/09/818062441_18023185382875008_7196882164015610016_n-819x1024.webp`, `2026/09/814222772_18023185409875008_612467923875267832_n.webp`, `2026/09/790397962_18023185397875008_6498842362375491033_n.webp` (the names suggest Instagram posters; they probably carry the date).
- WP 8582 (43rd Weekend): `2026/07/1-819x1024.png`, `2026/07/2-819x1024.png`, `2026/07/3-819x1024.png` (poster and programme).
- WP 8541 (start of summer): `2026/06/leto2026-1-1024x768.jpg`.
- WP 8324 (lunar eclipse): `https://media1.adrb.org/2025/09/Шема-ППМ.jpg` (diagram on another host, `media1.adrb.org`; the sentence about the diagram was dropped from the text).
- WP 8395, 8410, 8327, 8021, 7986: no images.

## Questions to the society (continuing the numbering of stage 2)

14. **26th Belgrade Astronomical Meetings** (post of 2026-09-28): date, time and place? The old page has no date in the text. Are the "Сусрети" held every June (the 25th: 21-22 June 2025) and the "Викенд" every July (the 43rd: 4-5 July 2026)?
15. **End times of events.** The assembly (18 April 2026), the meetings (22 June 2025) and the terrace observation during the lunar eclipse (7 September 2025) have no stated end; assumed ones were loaded (see above). Please confirm or give the real times.
16. **Assembly notice with the Board list.** The notice names 12 proposed Board members, signs as "Председник УО АДРБ" Dr Miodrag Dačić, and proposes Dr Vladimir Gašić as Board president in the second agenda. Keep these names on the new site? Is this the current Board (question 10)? Who is the president of the Board? Is a notice meant for members suitable for the public site?
17. **Courses.** Where was the 109th course (spring 2026) held and who lectured? Are courses free in general (only the 110th says so) or is there a fee? One event per course (now: the first lecture) or one per lecture?
18. **Yearly events.** Which of the old events repeat every year and should be re-announced on the new site?
19. **News window.** Only one news post is younger than 12 months. Should the blog also carry "Јесен почиње у понедељак 22.9.2025" and the 2024 items? Who will write news in the future?
20. **Author name** under news ("Бранко Миловановић" signs the summer post): show it, or show the Society as the author?
21. **Images.** May the event posters (list above) be used as covers? Who owns them (the weekend posters may be a designer's work; the eclipse diagram sits on another host)?
22. **Event kinds.** "Сусрети" are loaded as `other` and "Школа" as `course` (decision of the specification). Does the society want separate kinds?

---

# Demo content (`content/demo/`)

Example data for showing the site before the society supplies its real content: `events.json` (6 `Event`), `blog.json` (4 `Tag`, 4 `Post`). Same format as the main fixtures (`loaddata` JSON, translatable fields as a triple, explicit `slug`, `uid` of events is a random UUID4, times in UTC with `Z`, `cover` empty), but with `pk` from 101 in each model, so they do not clash with the main fixtures.

**Everything here is an example, not a fact about the society.** Dates, times, places and programmes are invented to fill the pages; they are marked in the data itself:

- events and posts: "(пример)" / "(example)" at the end of the title; events also start `summary` and `description` with "Пример за демонстрацију сајта: датум и програм нису потврђени." / "Demo example: the date and programme are not confirmed."; posts start `excerpt` and `body` with "Пример текста за демонстрацију сајта." / "Demo text for showing the site.".

Only the astronomy is real: Moon phases, the Geminids, the solstice, perihelion, the Mars and Jupiter oppositions and planet positions for December 2026 - February 2027 were calculated with Skyfield (`docs/proposals/stage-r2.md`, section 1; Belgrade time) or are common knowledge (the Geminid parent body is the asteroid 3200 Phaethon, radiant near Castor in Gemini). No people, prices, course numbers or images are named. The events are in the future relative to 2026-12-02 (12 Dec 2026 - 30 Jan 2027) and will pass; the demo is for the demo site only.

`observations.json` (1 `Post`, `pk` 105, stage R4): one observing record, `observed_night` 2026-11-28 (a Saturday), published 2026-11-29. It has no photos, no `author` and an empty `author_name`, no tags (so it loads on its own), and no claims about the weather or what was visible: the sky and forecast card of that night comes from the database. Load it alone with `python manage.py load_content --demo observations`; like the other demo files it refuses if its `pk` or `slug` is taken. Requires the `observed_night` field (stage R4).

Load (on a database that already has the main content; it refuses if any `pk` or `slug` is taken):

```
python manage.py load_content --demo
```

Remove: in the admin, delete the events and posts whose title contains "(пример)". The four tags (Небо месеца, Метеорски потоци, Марс, Планете) are not marked; they are harmless and can be kept or deleted too.

## Questions to the society (what to confirm to drop the marks)

1. Real dates, times and programme of public observing evenings and lectures for December 2026 - February 2027; may the example kinds (Geminids, Moon, Mars before the opposition) be used as real announcements?
2. The owner believes the society has no regular meetings; the schedule page says so. If meetings are introduced, add them in the admin (Society → Meetings).
3. Is an information meeting about the spring course for beginners held, and when?
4. Who writes the blog, and under whose name (`author_name` is empty in the demo posts)?

# Demo media and biographies (`content/demo/media.json`, `founders.json`, `people-sources.md`)

Source: demo content proposal `docs/proposals/2026-12-15-demo-content.md`, photo collection report `docs/reports/demo-media-2026-12.md` (2026-12-15).

## Photos: manifest and files

`content/demo/media.json` is a list of 17 entries (format: proposal 6.3). The files themselves are in `content/demo/media/{people,posts,observations}/` and are **not in git and not in the image** (`.gitignore`, `.dockerignore`): 12 files, about 1 MB. The manifest has a `sha256` of every file and a `download_url` for the collection script. Check without files and without the flag: `python manage.py load_demo_media --check-manifest`. Load (needs `DEMO_CONTENT_ENABLED=true` and the main content plus `load_content --demo`): `python manage.py load_demo_media`. Remove: `python manage.py load_demo_media --remove`.

| Entries | Target | File | Author (`credit`) | Licence |
|---|---|---|---|---|
| 4 | `Person` 1 and 3 (one file for both records), 11; `Person` 5 | `people/adrb-nikolic.jpg`, `people/adrb-knezevic.jpg`; `people/commons-djuricic.jpg` | АДРБ; Unknown author (as on Wikimedia Commons; the field is not translated) | `adrb`; `pd` |
| 4 | `Post` cover 1, 101, 102, 104 | `posts/adrb-leto2026.jpg` ("АДРБ (илустрација)": the sky photo under the labels is probably not the society's), `posts/commons-jupiter-saturn.jpg` (David Prasad), `posts/commons-geminids-fathi.jpg` (Aref Fathi), `posts/commons-solstice-lighting.jpg` (Przemyslaw "Blueshade" Idzkiewicz) | as listed | `adrb`; `cc-by-sa-2.0`; `cc-by-4.0`; `cc-by-sa-2.0` |
| 5 | `Event` cover 101, 102, 103, 105, 106 | the same files by theme: 101 `adrb-landscape1.jpg` (meteor), 102 `commons-solstice-lighting.jpg`, 103 `adrb-posmatranja1.jpg` (crescent Moon), 105 `commons-jupiter-saturn.jpg`, 106 `adrb-posmatranja2.jpg` (observer at a telescope) | as above | as above |
| 4 | `ObservationPhoto` of `Post` 105 (`sort_order` 1-4) | `observations/adrb-posmatranja1.jpg`, `adrb-posmatranja2.jpg`, `adrb-orion.jpg`, `commons-geminid-trails.jpg` (Paul Balfe) | АДРБ; `cc-by-2.0` | `adrb`; `cc-by-2.0` |

Rules followed: the photo is an illustration of the theme, never of "this" event (the cover `alt` says "illustration"; every demo observation caption starts with "Пример" / "Example" and says the photo is not from that evening); no photo of a telescope (none is known to be of that exact instrument); no NASA/JPL material; posters of events are not used.

**No cover:** the Mars post (`Post` 103) and the Mars lecture (`Event` 104): no free or own Mars photo was found.
**No photo:** the three telescopes (the only telescope photos on adrb.org carry a third-party photographer's watermark and do not show which instrument it is), and the people `Person` 2/4, 6, 7, 8, 9, 10, 12, 13, 14 (no portrait on adrb.org; none found or no search result on Commons, which was overloaded).

**Deviation from the brief, for the team lead:** for files from adrb.org, `source_url` is the address of the file on adrb.org (not empty), because `apps/core/demo_media.py` rejects an empty `source_url` and the demo photos are recognised by it (proposal Р6). The page therefore shows a "source" link to adrb.org next to "Фото: АДРБ". If the link is unwanted, the loader must accept an empty `source_url` for `adrb` and identify such photos some other way.

**Rights:** the society's own photos from adrb.org have no named author and no confirmed permission (question К4 in `docs/CONTENT.md`); they are for the closed demo site only. `Person` 1 and 3 is an archive portrait, the file name is the only evidence of who it shows; `Person` 11 looks like a press photo. Wikimedia files were checked on the file page (author, licence) by the data engineer; `commons-geminids-fathi.jpg` carries a visible news-agency watermark with the same author name.

## Biographies

`founders.json`: the `bio` / `bio_sr` / `bio_en` of 13 of the 14 `Person` records were rewritten; `Person` 10 (Božidar Popović) is unchanged, nothing beyond his years is known. Nikolić (1 and 3) and Slobodanka Dimitrijević (2 and 4) have the same text in both of their records (founder and president). Texts are retold in our own words from the facts below, not copied; nothing is added that is not in a source. `content/people-sources.md` says where every fact comes from.

Apply to a database that already has the content: `python manage.py load_content --update founders`.

Sources and requests (2026-12-15, one thread, read only, `User-Agent: ADRB-demo-media/1.0 (https://solindex.net)`):

| Host | Requests | What |
|---|---|---|
| `adrb.org` | 2 | WP REST pages 6405 (`/predsednici-drustva/`, modified 2024-07-23) and 6583 (`/istorija-drustva/`, modified 2026-05-11); pause of at least 3 s |
| `sr.wikipedia.org` | 9 | one request lost to a command-line encoding error (garbled titles, all "missing"), 2 batch checks of titles, 6 article texts (Ђурковић, Шеварлић, Милоградов Турин, Ђуричић, Кнежевић, Димитријевић) |
| `en.wikipedia.org` | 2 | batch title checks (intro extracts) |

11 of the 26 allowed Wikipedia requests; pause of at least 6 s between requests; no HTTP errors, no retries. No article was found under the tried titles for Nikolić, Slobodanka Dimitrijević, Danić, Popović, Dačić (the title does not exist or belongs to another person; the English "Đorđe Nikolić" and "Nenad Janković" are a footballer and a musician); the Serbian article "Ненад Јанковић" is about a different man (born 1973) and was not used.

## Questions to the society (demo media and biographies)

1. **Jelena Milogradov-Turin: year of birth.** adrb.org gives 1936 in the list of presidents (and on `/istorija-drustva/`) and 1935 in the heading of her biography on the same page; Serbian Wikipedia: 28 January 1935. The bio no longer names the year; which one to put?
2. **Milan S. Dimitrijević: terms.** adrb.org: president of the society 1982-2004, editor of Vasiona 1985-2004, president of the Society of Astronomers of Serbia 2008-2012; Serbian Wikipedia: 1982-2005, 1984-2004 (in one place) and 1985-2004 (in another), 2008-2014. The bio keeps the adrb.org years.
3. **Observatory building:** adrb.org says the Observatory is in the Dizdar Tower, Serbian Wikipedia (article on Đurković) says the Despot Tower. The bios do not name the tower; the history page does (`HistorySection` 3). Which is right?
4. **Božidar Popović:** is there a short biography (adrb.org gives only years and term)?
5. **Photos:** may the archive portraits of Đorđe Nikolić and Zoran Knežević and the sky/observation photos from adrb.org be shown on the demo site; who is their author; is there a portrait of any other president?
