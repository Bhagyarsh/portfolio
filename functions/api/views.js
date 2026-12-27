// Reader counts and visit log for blog posts, kept in D1 (bound as DB in wrangler.toml, tables in schema.sql).
//   GET  /api/views?slugs=a,b     -> {"a": 12, "b": 3}
//   POST /api/views?slug=a&new=1  -> logs the visit, adds one reader if new=1, returns {"a": 13}
// The log holds IP addresses, so nothing here may ever return rows from it.
const SLUG = /^[a-z0-9-]{1,100}$/;

export async function onRequestGet({ request, env }) {
  const slugs = (new URL(request.url).searchParams.get('slugs') || '').split(',').filter((s) => SLUG.test(s)).slice(0, 100);
  if (!slugs.length) return Response.json({});
  const marks = slugs.map(() => '?').join(',');
  const { results } = await env.DB.prepare(`SELECT slug, readers FROM views WHERE slug IN (${marks})`).bind(...slugs).all();
  return Response.json(Object.fromEntries(results.map((r) => [r.slug, r.readers])));
}

export async function onRequestPost({ request, env }) {
  const url = new URL(request.url), slug = url.searchParams.get('slug') || '';
  // only the site's own pages may count, and only for posts that exist
  if (request.headers.get('Origin') !== url.origin) return new Response(null, { status: 403 });
  if (!SLUG.test(slug) || !(await env.ASSETS.fetch(new URL(`/blog/${slug}/`, url))).ok) return new Response(null, { status: 404 });
  const added = url.searchParams.get('new') === '1' ? 1 : 0;
  const cf = request.cf || {}, header = (name) => (request.headers.get(name) || '').slice(0, 500) || null;
  const referrer = (await request.text()).slice(0, 500) || null;  // the page the visitor came from, sent by the post
  const [, , count] = await env.DB.batch([
    env.DB.prepare('INSERT INTO visits (slug, new_reader, ip, country, region, city, timezone, network, user_agent, language, referrer) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)')
      .bind(slug, added, header('CF-Connecting-IP'), cf.country ?? null, cf.region ?? null, cf.city ?? null, cf.timezone ?? null,
        cf.asOrganization ?? null, header('User-Agent'), header('Accept-Language'), referrer),
    env.DB.prepare('INSERT INTO views (slug, readers) VALUES (?, ?) ON CONFLICT (slug) DO UPDATE SET readers = readers + excluded.readers').bind(slug, added),
    env.DB.prepare('SELECT readers FROM views WHERE slug = ?').bind(slug),
  ]);
  return Response.json({ [slug]: count.results[0].readers });
}
