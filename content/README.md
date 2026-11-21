# Initial content (`content/`)

Fixtures for the stage 2 content: `loaddata` JSON with explicit `pk` values (from 1 in each model). Translatable fields are stored as a triple, as in `core/0002`: `name` = `name_sr` (Serbian Cyrillic), `name_en` (English). `sr-latn` is not stored. All `photo` fields are empty.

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
