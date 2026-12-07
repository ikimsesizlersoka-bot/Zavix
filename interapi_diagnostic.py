"""Private startup smoke test; never logs URLs or credentials."""
import tempfile
from interapi_adapter import documented_sample_download
from media_provider import ProviderError
def check():
    try:
        with tempfile.TemporaryDirectory() as folder:
            out=documented_sample_download(folder)
            print('InterAPI sample MP4 verified bytes='+str(out.stat().st_size),flush=True)
    except ProviderError as exc:
        print('InterAPI sample MP4 category='+str(exc),flush=True)
    except Exception as exc:
        print('InterAPI sample MP4 error='+type(exc).__name__,flush=True)
if __name__=='__main__':check()
