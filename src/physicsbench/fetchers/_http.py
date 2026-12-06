"""HTTP transport shared by the online sources."""
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def get(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": "PhysicsBench/0.1 (academic metadata collection)"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=45) as response:
                return response.read()
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except (TimeoutError, URLError):
            if attempt == 2:
                raise
        time.sleep(3 * (attempt + 1))
