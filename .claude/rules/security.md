# Security

- The studio has no login. It listens on `127.0.0.1` and checks `Host` and `Origin` of every request. With any other address, or behind a reverse proxy (`--public-url`), it also requires signing in with a name and a password. Do not weaken either check.
- Everything under `/api/` needs a session, except `OPEN_URLS` in `studio/access.py`. The pages are open, because they are needed to sign in and show nothing without the API. New routes belong under `/api/`.
- Passwords are stored as scrypt hashes in `users.json` in the data folder (`studio/accounts.py`), never in logs, answers or addresses. The first account needs the setup code from the terminal, so that nobody else can take over a new studio. All users have the same rights.
- The browser gets a signed session, only for `clipweaver.localhost` and the public address, because cookies on `127.0.0.1` reach every other local program. The studio has to own its port on `127.0.0.1` and `::1` (`studio/loopback.py`, `compose.yaml`), because browsers try both for that name.
- The settings name programs that the server starts, so whoever reaches the API can run code.
- Paths and names from requests are untrusted. Resolve them through the functions in `studio/projects.py` that keep them inside the project folder, and refuse network paths.
- API keys are only stored in the `.env` of the data folder. They never go into `config.json`, logs, error messages or answers to the browser.
- Effects written by a model are shaders and run in the browser. Do not execute anything else that a model returns, and never use `v-html`.
- The song is never sent to an online service. The lyrics are only sent to write texts for platforms, and only if the user switched on **Use the lyrics** in that section. It is off by default.
- In Docker the port of the studio is published on `127.0.0.1` and `::1` only. Other computers get in through nginx with HTTPS (`docker/`), only if `CLIPWEAVER_HTTPS_HOST` is set, only under that one address and only after signing in. Its session cookie is `Secure` with the prefix `__Host-`.
