# 7Timer over HTTPS: probe

Request: `GET https://www.7timer.info/bin/astro.php` with the same query as the HTTP recording. One request, TLS verification on, redirects not followed.

- Works: yes (status 200)
- Certificate valid: yes (the request succeeded with verification enabled)
- `Content-Type`: `text/html; charset=UTF-8`
- Response time: 0.1 s
- Body byte-identical to the HTTP body: yes
- `dataseries` equal to the HTTP one: yes
