"""Public ZAVIX crawler metadata; keeps the existing application intact."""
from analytics import app
from flask import Response

SITE = 'https://dkvideo.onrender.com/'
ROBOTS = (
    'User-agent: *\n'
    'Allow: /\n'
    'Disallow: /download\n'
    'Disallow: /preview\n'
    'Disallow: /health\n'
    '\n'
    f'Sitemap: {SITE}sitemap.xml\n'
)
SITEMAP = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    f'  <url><loc>{SITE}</loc></url>\n'
    '</urlset>\n'
)


@app.get('/robots.txt')
def zavix_robots():
    return Response(ROBOTS, content_type='text/plain; charset=utf-8')


@app.get('/sitemap.xml')
def zavix_sitemap():
    return Response(SITEMAP, content_type='application/xml; charset=utf-8')
