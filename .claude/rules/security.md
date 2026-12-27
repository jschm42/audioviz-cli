# Security

- The studio has no login. It listens on `127.0.0.1` and checks `Host` and `Origin` of every request. With any other address, or behind a reverse proxy (`--public-url`), it also requires the access token. Do not weaken either check.
- The access token never goes into a cookie or the arguments of a program. The browser gets a signed session (`studio/access.py`), only for `clipweaver.localhost` and the public address, because cookies on `127.0.0.1` reach every other local program. The studio has to own its port on `127.0.0.1` and `::1` (`studio/loopback.py`, `compose.yaml`), because browsers try both for that name.
- The settings name programs that the server starts, so whoever reaches the API can run code.
- Paths and names from requests are untrusted. Resolve them through the functions in `studio/projects.py` that keep them inside the project folder, and refuse network paths.
- API keys are only stored in the `.env` of the data folder. They never go into `config.json`, logs, error messages or answers to the browser.
- Effects written by a model are shaders and run in the browser. Do not execute anything else that a model returns, and never use `v-html`.
- The song and the lyrics are never sent to an online service.
- In Docker the port of the studio is published on `127.0.0.1` and `::1` only. Other computers get in through nginx with HTTPS (`docker/`), only if `CLIPWEAVER_HTTPS_HOST` is set, only under that one address and only with the token. Its session cookie is `Secure` with the prefix `__Host-`. Nothing may log the address of a request, because the first one contains the token.
