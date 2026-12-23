'use strict';
// Independent routing policy; no network, credentials, eval or remote scripts.
const domains = Object.freeze({'tiktok.com':'TikTok','instagram.com':'Instagram','facebook.com':'Facebook','fb.watch':'Facebook','x.com':'X','twitter.com':'X','pinterest.com':'Pinterest','pin.it':'Pinterest','threads.net':'Threads','threads.com':'Threads','youtube.com':'YouTube','youtu.be':'YouTube'});
const technical = new Set(['api_connection','api_endpoint','api_json','schema','media_source_missing','media_size_missing','timeout','format']);
function selectPlatform(value) {
  try {
    const u = new URL(value);
    if(u.protocol !== 'https:' || u.username || u.password || u.port) return null;
    return Object.entries(domains).find(([d])=>u.hostname===d || u.hostname.endsWith('.'+d))?.[1] ?? null;
  } catch { return null; }
}
function nextEngine(platform, failure, proof, available=[]) {
  if (!Object.values(domains).includes(platform)) return null;
  if (failure == null) return available.includes('yt-dlp')?'yt-dlp':null;
  if (!technical.has(failure) || proof?.access!=='public' || proof.age_restricted!==false || proof.download_allowed!==true || proof.is_live!==false) return null;
  return platform==='TikTok' && available.includes('InterAPI') ? 'InterAPI' : null;
}
module.exports = {selectPlatform,nextEngine};
