"""Writes the CryptoPunks floor and last sale to a public bucket, in the
format the Mac terminals parse: 'punksfloor:27.99 ETH punkslast:31.4 ETH'."""
import json
import os
import re
import urllib.request

FLOOR_URL = "https://api.coingecko.com/api/v3/nfts/cryptopunks"
RPC_URL = os.environ.get("RPC_URL", "https://ethereum-rpc.publicnode.com")
CONTRACT = "0xb47e3cd837dDF8e4c57F05d70Ab865de6e193BBB"
PUNK_BOUGHT = "0x58e5d5a525e3b40bc15abaa38b5882678db1ee68befd2f60bafe3a7fd06db9e3"
BLOCKS = 9000  # about 30 hours; the public node refuses older ranges
PAGE = re.compile(r"punksfloor:([\d.]+) ETH punkslast:([\d.]+) ETH")


def fetch(url, body=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode() if body else None,
        headers={"content-type": "application/json", "user-agent": "punksfloor-updater/1.0"},
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def rpc(method, params):
    reply = fetch(RPC_URL, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    if "result" not in reply:
        raise RuntimeError(f"{method}: {reply.get('error')}")
    return reply["result"]


def get_floor():
    data = fetch(FLOOR_URL)
    if data["native_currency_symbol"] != "ETH":
        raise ValueError("floor is not in ETH")
    return float(data["floor_price"]["native_currency"])


def get_last_sale():
    """Latest sale in ETH, or None if there was none in the window."""
    head = int(rpc("eth_blockNumber", []), 16)
    logs = rpc("eth_getLogs", [{"address": CONTRACT, "topics": [PUNK_BOUGHT],
                                "fromBlock": hex(head - BLOCKS), "toBlock": hex(head)}])
    logs.sort(key=lambda l: (int(l["blockNumber"], 16), int(l["logIndex"], 16)))
    # Accepted bids are logged with value 0 (a known contract bug), so skip them.
    values = [int(l["data"], 16) / 1e18 for l in logs]
    values = [v for v in values if v > 0]
    return values[-1] if values else None


def fmt(value):
    return f"{value:.2f}".rstrip("0").rstrip(".")


def build_page(previous):
    """Returns (page, errors). A failed source keeps its previous value."""
    old = PAGE.search(previous or "")
    values, errors = [], []
    for i, source in enumerate((get_floor, get_last_sale), start=1):
        value = None
        try:
            value = source()
        except Exception as e:
            errors.append(f"{source.__name__}: {e!r}")
        if value and value > 0:
            values.append(fmt(value))
        elif old:
            values.append(old.group(i))
        else:
            raise RuntimeError(f"no value and no previous page: {source.__name__} {errors}")
    return f"punksfloor:{values[0]} ETH punkslast:{values[1]} ETH\n", errors


def update(request):
    from google.cloud import storage
    blob = storage.Client().bucket(os.environ["BUCKET"]).blob("index.html")
    previous = blob.download_as_text() if blob.exists() else ""
    page, errors = build_page(previous)
    blob.cache_control = "public, max-age=300"
    blob.upload_from_string(page, content_type="text/html")
    for e in errors:
        print("WARNING", e)
    return page
