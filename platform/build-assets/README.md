# Tailwind build (one-time / on-demand, not part of the running app)

`app/static/tailwind.css` is a prebuilt, static CSS file checked into the
repo. The running app never talks to Node, npm, or any CDN for styling --
it just serves that file like any other static asset. This directory only
exists to regenerate it when template class names change.

## Rebuild after editing any file under `app/templates/`

```bash
cd build-assets
npm install        # first time only
npm run build
```

This scans `../app/templates/**/*.html` for Tailwind utility class names
and regenerates `../app/static/tailwind.css`. If you add a class name to a
template and forget this step, that class simply won't exist in the
stylesheet -- the browser will silently ignore it (unstyled, no error),
so re-run the build whenever you touch a template's class list.

## Why not the Tailwind Play CDN (`cdn.tailwindcss.com`)?

It was tried first and tested in a real (headless) browser -- and failed
to load under a restricted/proxied network (`ERR_TUNNEL_CONNECTION_FAILED`,
`tailwind is not defined`), which left every page of the app completely
unstyled. A self-hosted static file has no such failure mode: it's just a
file on disk, served by the app itself.
