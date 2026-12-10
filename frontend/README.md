# Grok Register React WebUI

The local control plane uses React 19, TypeScript and Vite. FastAPI remains the API owner and serves the compiled frontend from `frontend/dist`. Build the frontend before opening the WebUI. If the build is missing, the root URL returns HTTP 503 with build instructions; API routes remain available for development. Docker images already include the compiled frontend.

## Requirements

Node.js 22.12 or newer.

## Build

~~~bash
cd frontend
npm install
npm run typecheck
npm test
npm run build
~~~

Start the local API server as usual:

~~~bash
python -m web.server
~~~

Then open http://127.0.0.1:8092. The server automatically serves the React build after npm run build.

## Development

Run the API server and Vite in separate terminals:

~~~bash
python -m web.server
~~~

~~~bash
cd frontend
npm install
npm run dev
~~~

Vite serves the frontend at http://127.0.0.1:5173 and proxies API requests to http://127.0.0.1:8092.

The React frontend provides configuration, registration control, dependency checks, proxy pool and Outlook mailbox workflows, alongside account management, reauthentication and job history. The Python GUI and CLI remain available.

## Visual system

The WebUI uses a native CSS material system inspired by [Liquid Glass UI](https://liquidglass.onemorethink.dev/docs/layout): opaque content panels, tinted translucent interactive surfaces, a restrained accent, and consistent spacing. Light and dark colors follow the system appearance. Native controls retain their existing handlers, focus, semantics and disabled states. Reduced-motion users receive static feedback; browsers without backdrop filters use opaque surfaces. No WebGL renderer or new dependencies are required.

The existing browser smoke exercises all seven pages and writes real Chromium desktop/mobile screenshots for both appearances to the CI visual-review artifact. Screenshots use disposable local data and synthetic fixtures; no real task is started for visual review.

### Visual acceptance checklist

- Shared SVG brand artwork and vector search icons; check visible image and component geometry, not only document width.
- System/light/dark appearance, localized controls, keyboard focus, real pointer interactions and reduced-motion preference.
- Compact overview with an independent sponsor section; preserve the original sponsor image and aspect ratio.
- Mobile navigation exposes all seven destinations, dates are grouped, and wide tables retain a visible action column and keyboard-scrollable region.
- Local read requests have a 15-second timeout; write requests are not automatically retried or given a blanket timeout. Failed local queries do not render stale rows as current results.
- Browser screenshots are review artifacts, not automatically approved pixel baselines. WebKit is not actual Safari; desktop Safari still needs manual review.

### Visual review procedure

The cross-browser fixture run now saves screenshots for both languages and themes at desktop and mobile sizes. Review the generated artifacts alongside the Chromium full-page captures. These are review candidates, not approved golden images. A stable pixel-diff baseline must be reviewed and accepted before it can serve as an automated visual regression oracle. No live third-party requests or real jobs are required for these checks.
