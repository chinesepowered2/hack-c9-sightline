# Deploy

Sightline is a fully static site: no server code, no environment variables, no keys, no external requests at
runtime. Everything the app needs (including all precomputed aggregates under `data/`) is inside the build
output.

## Build

From the repository root, with Node 20+ and pnpm:

```bash
cd web
pnpm install --frozen-lockfile
pnpm build
```

Output directory: `web/dist` (deploy the contents of this folder).

The aggregates in `web/public/data/` are committed to the repository, so no pipeline run and no GRID data
access is needed to build or deploy.

Sanity check before deploying (optional):

```bash
pnpm preview   # serves web/dist at http://localhost:4173
```

## Hosting

Any static host works (Vercel, Netlify, Cloudflare Pages, GitHub Pages, an nginx directory).

- Vercel: set the project Root Directory to `web`, framework preset Vite, build command `pnpm build`,
  output directory `dist`. No environment variables.
- Netlify: base directory `web`, build command `pnpm build`, publish directory `web/dist`.
- Relative asset paths are already configured (`base: './'`), so subpath hosting works too.

### One note about `*.json.gz`

Data files ship pre-gzipped and the app decompresses them itself in the browser. Serve them as plain
static files:

- Do NOT set `Content-Encoding: gzip` on them (that would make the browser decompress them a second time).
- If your host lets you set headers, `Content-Type: application/octet-stream` for `*.json.gz` is ideal;
  the app also auto-detects already-decoded responses, so default host behavior is fine.

Example nginx location (only if you manage headers yourself):

```nginx
location ~ \.json\.gz$ {
  types { } default_type application/octet-stream;
  gzip off;
}
```

## Verify after deploy

1. Open the site: the Atlas loads on the demo opponent (FlyQuest Red) on Haven, with a non-empty
   heatmap and an evidence chip in the form "n = X/Y rounds, M matches".
2. Switch to Op Profiler, Report, Counter plan, Self-scout: all five views render from local data.
3. Reload with the network disabled after the first load: the app keeps working offline.