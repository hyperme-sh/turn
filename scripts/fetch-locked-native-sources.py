"""Fetch the two verified source archives needed by the offline wheel build."""

import hashlib
import tomllib
from pathlib import Path
from urllib.request import HTTPRedirectHandler, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


SOURCES = {
    "ckzg": (
        "2.1.8",
        "https://files.pythonhosted.org/packages/2b/88/"
        "552337d9fc69dc85fb6102c18b73a9f3f77efb39bb9a0c1a8c61bbdd7274/ckzg-2.1.8.tar.gz",
    ),
    "zstandard": (
        "0.25.0",
        "https://files.pythonhosted.org/packages/fd/aa/"
        "3e0508d5a5dd96529cdc5a97011299056e14c6505b678fd58938792794b1/zstandard-0.25.0.tar.gz",
    ),
}
lock = tomllib.loads(Path("uv.lock").read_text())

for name, (version, url) in SOURCES.items():
    package, = (entry for entry in lock["package"] if entry["name"] == name)
    source = package["sdist"]
    if package["version"] != version or source["url"] != url:
        raise ValueError(f"{name} lock does not match the approved source archive")

    with build_opener(NoRedirect()).open(url, timeout=60) as response:
        content = response.read(source["size"] + 1)
    if len(content) != source["size"] or "sha256:" + hashlib.sha256(content).hexdigest() != source["hash"]:
        raise ValueError(f"{name} source archive differs from the runtime lock")

    with Path(f"{name}-{version}.tar.gz").open("xb") as archive:
        archive.write(content)
