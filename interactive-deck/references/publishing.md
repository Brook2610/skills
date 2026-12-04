# Publishing: getting the deck to the audience

Always deliver the folder itself: it opens offline from `index.html` (present from a laptop
with no internet). Keep `PLAN.md` and `tools/` out of anything public. **Ask before
publishing**: it puts the content on the internet.

Free services change their limits often. Check the current terms on the service's page
before promising anything to the user, and tell them what you checked.

## Choose by who will open it

| Situation | Best route |
|---|---|
| A few people, no internet needed | **Send the zip** (email, Telegram, WhatsApp, a USB stick). They unzip and double-click `index.html`. |
| Viewers who use Claude, and your environment can publish artifacts | **Claude artifact** |
| Anyone, fastest, no setup | **Netlify Drop** |
| Anyone, permanent, free | **Cloudflare Pages**, **itch.io**, or **GitHub Pages** (if they use GitHub) |
| The user has their own site | **A subdirectory** of it |

## Claude artifact

- Publish the deck's public files as one artifact with the artifact tools (read their guide
  first; some rules may apply, e.g. limits on external fonts or scripts, so rely on fallbacks).
- It starts **private to the owner**. The owner shares it from claude.ai: with specific
  people, their organisation, or anyone with the link (organisation admins can disable public
  sharing). The agent can't change sharing; tell the user where to do it.
- It stays until the owner deletes it, as far as we know; confirm if it matters.
- Best when the audience already uses Claude.

## Netlify Drop (anyone, about a minute)

1. Open **app.netlify.com/drop**.
2. Drag the deck folder onto the page; you get a `https://…netlify.app` link.
3. Sites dropped without an account are temporary (around an hour at the time of writing);
   sign up free when offered to keep it permanently and rename the link.

## Cloudflare Pages (anyone, permanent)

Free account → Workers & Pages → Create → Pages → Upload assets → drop the folder → deploy.
Link: `https://name.pages.dev`. Can be updated by uploading again.

## itch.io (anyone, permanent)

Free account → Upload new project → Kind: HTML → upload a zip with `index.html` at its root →
tick "This file will be played in the browser" → set visibility to public or "draft/secret
link". Made for games but works well for interactive decks; set the viewport size to 1920×1080
or enable fullscreen.

## GitHub Pages (for GitHub users)

Push the deck to a repository → Settings → Pages → deploy from the main branch (root or
`/docs`). Link: `https://user.github.io/repo/`. Public repositories are free; Pages on private
repositories needs a paid plan.

## Other drag-and-drop hosts

Tiiny.host and similar services accept a zip and give a link, but their free plans usually
limit size, add branding or expire. Fine for a quick share; check the limits first.

## Their own site

Serve the deck as a subdirectory (e.g. `/presentation/`): add its files to any public-file
allowlist, make `/presentation` redirect to `/presentation/` so relative paths work, and keep
the deck free of inline scripts so a strict Content-Security-Policy doesn't break it.

## PDF / handout

Open with `?capture`, step through, and print or screenshot to PDF for a static copy. Say
clearly that animations and interactivity don't survive in a PDF.
