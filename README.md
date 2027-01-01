# omarkable.org

The website for [omarkable](https://github.com/peconi/omarkable), an Omarchy-style Linux desktop for the
reMarkable Paper Pro: the home page, and Light vs full, Install and Guide pages in its wrapper. Plain HTML, CSS and a little JavaScript: no build step to serve it, no external fonts, no
trackers, no cookies. The only things it stores are the visitor's look (Color or Paper) in `localStorage["omk-theme"]` and light or dark in `localStorage["omk-mode"]`.

GitHub Pages serves this repository's main branch at https://omarkable.org (`CNAME`).

## What is here

| Path | What |
| --- | --- |
| `index.html` | the home page (built from `index.src.html`, see below) |
| `modes.html` | Light vs full, rendered from the product repo's `docs/modes.json` |
| `install.html`, `guide.html` | Install and Guide (built from `install.src.html` and `guide.src.html`) |
| `commands.html` | Commands: every command omarkable adds (built from `commands.src.html` and `data/commands.json`, the product's `docs/commands.json`) |
| `assets/css/site.css` | the four looks: Color (the default; green, blue and orange accents) or Paper (black on white), each light or dark (dark: a near-black page, the tablet screenshots untouched) |
| `assets/js/site.js` | the Color / Paper switch with its sun / moon switch (buttons, and the T key through all four looks), the logo's wink on hover or tap, copy buttons, the Light / Full install tabs, the hero's screenshot carousel, the lightbox (the screenshot in the drawn tablet) |
| `assets/img/` | whole-screen captures from the tablet, made by `tools/capture-site-shots.sh` (demo content only; capture time and build of each in `CAPTURES.json`) |
| `assets/fonts/` | Geist and JetBrains Mono (SIL OFL 1.1, licenses alongside), and Caveat's license (the hero note's lettering) |
| `assets/img/sponsors/` | the logos in the credit line and the Project by tab: their owners' trademarks, not under the MIT license (`NOTICE.md` there) |
| `assets/brand/` | the mark and wordmarks from the product repo's `branding/dist`, and `hero-note.svg` (the hero's hand-written note, from `tools/make-hero-note.py`) |
| `assets/og.png`, `assets/apple-touch-icon.png`, `assets/favicon.svg` | share card and icons |
| `CNAME` | `omarkable.org`, for GitHub Pages |
| `.nojekyll` | tells GitHub Pages to serve the files as they are |
| `tools/` | `build.py`, `capture-site-shots.sh` and `capture/` (the screenshots, from the tablet), `shoot.mjs` (headless screenshots of the site), `og.html` (source of the share card and icon) |
| `shots/final/` | the screenshots that checked this version (1440x900, 1280x720, 820x1180, 390x844; Paper and Color; the wink frames); local only, the public repository leaves `shots/` out |

## Preview locally

```sh
cd web
python3 -m http.server 8000
```

Open http://localhost:8000/. Press T to go through Color Light, Color Dark, Paper Light and Paper Dark.

## Edit and rebuild

- Change markup in `index.src.html`, `install.src.html` or `guide.src.html` and the words in the `COPY`, `SHOW`,
  `DECKS`, `FAQ` and `MODES_HOME` tables of `tools/build.py`, then run `python3 tools/build.py`. It fills the slots,
  builds `modes.html` from `MODES_PAGE` (checked against the public product's `docs/modes.json`, a clone of
  github.com/peconi/omarkable at `~/src/omarkable-public/omarkable` on the release `tools/build.py` pins), wraps the pages in the home page's
  head, header and footer, and writes the favicon. `python3 tools/build.py --check` exits 1 when a page is out of date.
- New tablet captures: `tools/capture-site-shots.sh` (or `--only NAME,NAME`) takes every picture fresh on the tablet in
  full mode, through the tablet lock, with demo content only, and puts the owner's session back afterwards. Look at
  every new capture for Wi-Fi names, IP addresses, names and document titles before it goes on the page.
  The bar dropdowns are `bar-*` scenes. `bar-wifi` runs with a stand-in for the panel's root helper
  (`tools/capture/wifi-standin.py`: demo networks and documentation addresses); the network in use reads "Studio"
  unless `OMK_SITE_WIFI` names it, so leave that unset (never the owner's home network or an employer's).
  `bar-weather` sets a demo place for its picture and puts the owner's location back.
- Screenshots, with a throwaway headless browser and no server to start:
  `node tools/shoot.mjs --serve . --url serve:/ --out /tmp/top.png --w 390 --h 844 --mobile --theme color`.
  Add `--measure` for `scrollWidth`, `--pages` for viewport shots down the page, `--reduced` for reduced motion.
- Share card and icon: `node tools/shoot.mjs --serve . --url serve:/tools/og.html --out assets/og.png --w 1200 --h 630`
  and `--url "serve:/tools/og.html?icon" --out assets/apple-touch-icon.png --w 180 --h 180`.

## Deploy to GitHub Pages

1. Create a public repository `peconi/omarkable-web` and push this one to it:
   `git remote add origin git@github.com:peconi/omarkable-web.git && git push -u origin main`.
2. In the repository: Settings > Pages > Build and deployment > Source: Deploy from a branch; Branch: `main`, folder
   `/ (root)`. Everything in the repository is served, including `tools/` (harmless); `shots/` stays in the local checkout
   and is never published.
3. Settings > Pages > Custom domain: `omarkable.org` (the `CNAME` file already says so). Save.
4. Recommended first: verify the domain for your account (GitHub: your profile Settings > Pages > Add a domain). It
   asks for a TXT record `_github-pages-challenge-peconi.omarkable.org`; with it, no one else can claim the domain for
   their own Pages site.
5. Create the DNS records below, wait until the Pages settings show the DNS check passing and the certificate issued,
   then tick Enforce HTTPS.

### DNS records

At the apex (`omarkable.org`), GitHub Pages' addresses:

| Type | Name | Value |
| --- | --- | --- |
| A | `@` | `185.199.108.153` |
| A | `@` | `185.199.109.153` |
| A | `@` | `185.199.110.153` |
| A | `@` | `185.199.111.153` |
| AAAA | `@` | `2606:50c0:8000::153` |
| AAAA | `@` | `2606:50c0:8001::153` |
| AAAA | `@` | `2606:50c0:8002::153` |
| AAAA | `@` | `2606:50c0:8003::153` |
| CNAME | `www` | `peconi.github.io` |
| TXT | `_github-pages-challenge-peconi` | the value GitHub shows in step 4 |

With the custom domain set to the apex, GitHub redirects `www.omarkable.org` to `omarkable.org` by itself. Check the
addresses against GitHub's own page ("Managing a custom domain for your GitHub Pages site") on the day: they have not
changed in years, but that page is the source.

### With Cloudflare in front

- **DNS only (grey cloud)**: Cloudflare just answers DNS. GitHub issues and renews the Let's Encrypt certificate and
  serves HTTPS itself. The simplest setup and the one to start with.
- **Proxied (orange cloud)**: first let GitHub issue its certificate with the records on DNS only and turn on Enforce
  HTTPS; then switch the A, AAAA and `www` records to Proxied and set SSL/TLS to **Full (strict)**, so Cloudflare
  checks GitHub's certificate. Never Flexible: it fetches the site from GitHub over plain HTTP, and with Enforce
  HTTPS on that loops forever. Cloudflare then adds its cache and its own edge certificate.
  If GitHub ever reports a certificate renewal problem, switch the records back to DNS only for a day.
- Either way, no DNS change is needed to keep previewing locally.

## License

MIT (`LICENSE`; credits in `NOTICE`), except the fonts in `assets/fonts/` (SIL OFL 1.1, licenses alongside; the hero note's letters are Caveat's outlines, SIL OFL 1.1, `assets/fonts/OFL-Caveat.txt`) and the logos in `assets/img/sponsors/`, which are their owners' trademarks, used with permission and not covered by the MIT license (`assets/img/sponsors/NOTICE.md`).
