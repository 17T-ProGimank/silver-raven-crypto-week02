"""Silver Raven Crypto: a conservative live paper-trading bot for predicted.gg.

Race: make.fun predicted-crypto-week-02 (crypto spot or perps only).
Scoring is annualized MPPM(gamma=10) over UTC calendar-day splits, which
punishes variance and drawdown hard and pays only above the cash floor
(MPPM > 0). So this bot trades tiny and steady:

- One position at a time, in a liquid BTC, ETH or SOL perpetual.
- Notional is about 2% of equity, so a 3% daily move in the underlying
  moves equity by roughly 0.06%: the variance penalty stays negligible
  and the score tracks the mean daily return. No leverage lottery, no
  averaging down, liquidation is structurally out of reach at this size.
- Direction is cross-sectional momentum: each session reads the public
  24h price history of BTC, ETH and SOL, picks the coin with the
  strongest absolute 24h drift, and trades with that drift (long after
  an up drift, short after a down drift).
- Each session closes the previous position first, then opens the next
  one, so fills land spread across UTC days (target: 10+ fills in the
  window) instead of being bunched at the end. If every drift is noise
  (under 0.15%), it still opens a half-size BTC long rather than sitting
  flat: a flat session earns nothing and starves the fill count, while a
  1%-of-equity position costs almost nothing in variance or fees.
- Every race order is tagged client_order_id mf1.<commit8>.<n>.

The API key is read from the CT_API_KEY environment variable or a key
file outside the repository (CT_KEY_FILE). Keys are never committed.
State (order counter) lives outside the repo too (CT_STATE_FILE), so the
submitted commit never changes during the race.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://predicted.gg"
NOTIONAL_FRACTION = 0.02      # ~2% of equity per position
QUIET_FRACTION = 0.01         # half size when every drift is noise
MIN_DRIFT = 0.0015            # drifts under 0.15% count as noise
COINS = ("BTC", "ETH", "SOL")  # liquid perpetual underlyings


def api_key() -> str:
    key = os.environ.get("CT_API_KEY", "").strip()
    if key:
        return key
    key_file = os.environ.get("CT_KEY_FILE", "")
    if key_file:
        data = json.loads(Path(key_file).read_text())
        return data["api_key"]
    raise SystemExit("set CT_API_KEY or CT_KEY_FILE (key file outside the repo)")


def call(method: str, path: str, key: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(
        API + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as err:
        payload = err.read().decode(errors="replace")
        raise SystemExit(f"{method} {path} -> HTTP {err.code}: {payload}") from err


def load_state() -> dict:
    path = Path(os.environ.get("CT_STATE_FILE", "bot-state.json"))
    if path.exists():
        return json.loads(path.read_text())
    return {"n": 0}


def save_state(state: dict) -> None:
    path = Path(os.environ.get("CT_STATE_FILE", "bot-state.json"))
    path.write_text(json.dumps(state, indent=1))


def drift_24h(key: str, coin: str) -> float | None:
    # Instruments carry no price; predicted.gg serves no quote endpoint and
    # each bot brings its own market data. The public asset price history
    # (1d window, 5-minute points) is that data source here.
    data = call("GET", f"/v1/assets/crypto/{coin.lower()}/prices?window=1d", key)
    points = data.get("points") or []
    if len(points) < 2:
        return None
    try:
        first = float(points[0]["price"])
        last = float(points[-1]["price"])
    except (KeyError, TypeError, ValueError):
        return None
    if first <= 0:
        return None
    return last / first - 1


def pick_perp(key: str, coin: str) -> dict:
    data = call("GET", "/v1/instruments?instrument_type=perp", key)
    items = data.get("instruments") or data.get("items") or []
    for inst in items:
        if str(inst.get("symbol", "")).upper() == f"{coin}-PERP":
            return inst
    for inst in items:
        symbol = str(inst.get("symbol", "")).upper()
        if symbol.startswith(coin) and "PERP" in symbol:
            return inst
    raise SystemExit(f"no perpetual instrument listed for {coin}")


def next_tag(state: dict) -> str:
    commit8 = os.environ.get("CT_COMMIT8", "").strip()
    if len(commit8) != 8:
        raise SystemExit("set CT_COMMIT8 to the first 8 chars of the repo commit")
    state["n"] += 1
    return f"mf1.{commit8}.{state['n']}"


def place(key: str, state: dict, **order) -> dict:
    order["client_order_id"] = next_tag(state)
    result = call("POST", "/v1/orders", key, order)
    save_state(state)
    print(json.dumps({"sent": order, "answer": result}, default=str)[:2000])
    return result


def main() -> None:
    key = api_key()
    state = load_state()
    account = call("GET", "/v1/account", key)
    equity = float(account.get("equity") or account.get("cash") or 0)
    positions = call("GET", "/v1/positions", key)
    open_positions = positions.get("positions") or positions.get("items") or []
    print(f"equity={equity} open_positions={len(open_positions)}")

    # Close whatever the previous session opened (reduce-only side).
    for pos in open_positions:
        qty = str(pos.get("qty") or pos.get("quantity") or "0")
        if float(qty) == 0:
            continue
        side = "sell" if float(qty) > 0 else "buy"
        place(
            key, state,
            symbol=pos["symbol"], asset_class="crypto", side=side,
            qty=str(abs(float(qty))), type="market", time_in_force="gtc",
            position_effect="close",
        )
        time.sleep(2)

    if equity <= 0:
        save_state(state)
        return

    drifts = {}
    for coin in COINS:
        drift = drift_24h(key, coin)
        if drift is not None:
            drifts[coin] = drift
    print("drift_24h=" + json.dumps({k: round(v, 5) for k, v in drifts.items()}))
    if not drifts:
        print("no price history; staying flat this session")
        save_state(state)
        return

    coin = max(drifts, key=lambda c: abs(drifts[c]))
    drift = drifts[coin]
    if abs(drift) < MIN_DRIFT:
        # Quiet tape: half-size BTC long keeps fills flowing at negligible
        # variance instead of wasting the session flat.
        coin, side, fraction = "BTC", "buy", QUIET_FRACTION
        print("all drifts are noise; half-size BTC long")
    else:
        side = "buy" if drift > 0 else "sell"
        fraction = NOTIONAL_FRACTION
        print(f"strongest drift {coin} {drift:.4%}; going {side}")

    inst = pick_perp(key, coin)
    notional = round(equity * fraction, 2)
    place(
        key, state,
        symbol=inst["symbol"], asset_class="crypto", side=side,
        notional=f"{notional:.2f}", type="market", time_in_force="gtc",
        position_effect="open",
    )
    save_state(state)


if __name__ == "__main__":
    sys.exit(main())
