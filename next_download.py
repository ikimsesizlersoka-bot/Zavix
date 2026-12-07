"""Isolated download orchestration; trusted authorization supplied by server."""
from engine_router import Engine, EngineError, dispatch, platform
from media_provider import ProviderError, download_media
from interapi_adapter import verified_metadata

def download(url, folder, fmt, quality, primary_download, access_check):
    def primary(value):
        return primary_download(value, folder, fmt, quality)
    def alternative(value, proof):
        try:
            info = verified_metadata(value, proof)
            return download_media(info, folder, fmt, quality)
        except ProviderError as exc:
            raise EngineError(str(exc)) from None
    return dispatch(url, Engine('yt-dlp', frozenset([platform(url)]), primary),
                    [Engine('InterAPI', frozenset(['TikTok']), alternative)], access_check)
