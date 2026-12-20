# bhagyarsh.com

Source for my personal site: one static HTML page, no build step.

- `index.html` is the whole site
- `favicon.svg`, `Bhagyarsh_Dhumal_Resume.pdf` are served as they are

## Deploy

Pushing to `main` runs `.github/workflows/deploy.yml`, which checks that the required files exist and local links resolve, then publishes to Cloudflare Pages (project `bhagyarsh`). Pull requests run the checks only.

The workflow needs two repository secrets: `CLOUDFLARE_API_TOKEN` (Pages edit permission) and `CLOUDFLARE_ACCOUNT_ID`.

To deploy by hand:

```
mkdir dist && cp index.html favicon.svg Bhagyarsh_Dhumal_Resume.pdf og-image.png robots.txt sitemap.xml dist/
npx wrangler@3 pages deploy dist --project-name bhagyarsh --branch main
```
