import os
import requests
from dotenv import load_dotenv
from kalshi_python_sync import Configuration, KalshiClient

BASE_URL = "https://api.elections.kalshi.com/trade-api/v2"

#Exploring Bets
response = requests.get(
	f"{BASE_URL}/events",
	params={
		"limit": 20,
		"status": "open",
		"with_nested_marksets": True
	}
)
events = response.json().get("events", [])
print(f"Found {len(events)} events")

for event in events[:5]:
	print(f"Event: {event['title']}")
	print(f"  Category: {event.get('category', 'N/A')}")
	print(f"  Series: {event.get('series_ticker', 'N/A')}")
	print(f"  Markets inside: {len(event.get('markets', []))}")
	print()

#Markets Inside an Events
event = events[1]
markets = event.get("markets", [])

print(f"Event: {event['title']}")
print(f"Categorey: {event.get('category', 'N/A')}")
print(f"Number of markets: {len(markets)}\n")

for m in markets:
	print(f"  {m.get('yes_sub_title', m['ticker'])}")
	print(f"     Ticker: {m['ticker']}")
	print(f"     Bid: {m.get('yes_bid_dollars', 'N/A')} / Ask: {m.get('yes_ask_dollars', 'N/A')}")
	print()

#Browisng Markets Directly
response = requests.get(
	f"{BASE_URL}/markets",
	params={
		"limit": 20,
		"status": "open"
	}
)
markets_list = response.json().get("markets", [])

for m in markets_list[:5]:
	print(f"Market: {m.get('yes_sub_title', m['ticker'])}")
	print(f"  Ticker: {m['ticker']}")
	print(f"  Events: {m.get('event_ticker', 'N/A')}")
	print(f"  Bid: {m.get('yes_bid_dollars', 'N/A')} / Ask: {m.get('yes_ask_dollars', 'N/A')}")
	print(f"  Volume 24h: {m.get('volume_24h_fp', 'N/A')}")
	print()

#### Start it from here
########## DO NOT ADD TO KAIA - remember rule 8
#Finding Market
resp = requests.get(f"{BASE_URL}/series")
all_series = resp.json().get("series", [])

categories = {}
for s in all_series:
	cat = s.get("category", "")
	if cat:
		categories.setdefault(cat, []).append(s)


print(f"Total series: {len(all_series)}")
print(f"\nCategories:")
for cat, items in sorted(categories.items()):
	print(f"   {cat} ({len(items)} series)")

#Change to user input
#debate voice or text enter
crypto_series = categories["Crypto"]
print(f"Crypto series: {len(crypto_series)}\n")

for s in crypto_series[:10]:
	print(f"  {s['ticker']:30s} | {s['title']}")

resp = requests.get(
	f"{BASE_URL}/events",
	params={"series_ticker": s['ticker'], "status": "open", "with_nested_markets": True}
)
btc_events = resp.json().get("events", [])
print(f"Open events: {len(btc_events)}\n")

for e in btc_events:
	markets = e.get("markets", [])
	print(f"Event: {e['title']}")
	print(f"  Ticker: {e['event_ticker']}")
	print(f"  Markets: {len(markets)}")
	for m in markets:
		print(f"    {m.get('yes_sub_title', m['ticker'])} - Bid: {m.get('yes_bid_dollars', 'N/A')} / Ask: {m.get('yes_ask_dollars')}")
	print()

event = btc_events[0]
markets = event.get("markets", [])
ticker = markets[0]["ticker"]

print(f"Event: {event['title']}")
print(f"Market: {markets[0].get('yes_sub_title', ticker)}")
print(f"Ticker: {ticker}")
print(f"Bid: {markets[0].get('yes_bid_dollars', 'N/A')} / Ask: {markets[0].get('yes_ask_dollars', 'N/A')}")

#Single Market Deep Dive
response = requests.get(f"{BASE_URL}/markets/{ticker}")
market_detail = response.json().get("market", {})

print(f"Event: {event_title}")
print(f"Markets: {market_detail.get('yes_sub_title', 'N/A')}")
print(f"Ticker: {market_detail['ticker']}")
print(f"Status: {market_detail.get('status', 'N/A')}")
print(f"Type: {market_detail.get('market_type', 'N/A')}")
print(f"\nPricing:")
print(f"  Bid: ${market_detail.get('yes_bid_dollars', 'N/A')}")
print(f"  Ask: ${market_detail.get('yes_ask_dollars', 'N/A')}")
print(f"  Last price: ${market_detail.get('last_price_dollars', 'N/A')}")
print(f"\nVolume:")
print(f"   Total: {market_detail.get('volume_fp', 'N/A')} contracts")
print(f"   24h: {market_detail.get('volume_24h_fp', 'N/A')} contracts")
print(f"   Open interest: {market_detail.get('open_interest_fp', 'N/A')}")
print(f"\nSchedue:")
print(f"   Open: {market_detail.get('open_time', 'N/A')}")
print(f"   Close: {market_detail.get('close_time', 'N/A')}")

#Order Book
response = requests.get(
	f"{BASE_URL}/markets/{ticker}/orderbook",
	params={"depth": 10}
)
orderbook = response.json().get("orderbook_fp", {})

yes_levels = orderbook.get("yes_dollars", [])
no_levels = orderbook.get("no_dollars", [])

print(f"=== Order Book: {ticker} ===")
print(f"\nYES side ({len(yes_levels)} levels):")
for price, size in yes_levels[:5]:
	print(f"   ${price} | {size} contracts")

print(f"\nNO side ({len(no_levels)} levels):")
for price, size in no_levels[:5]:
	print(f"   ${price} | {size} contracts")

if yes_levels and no_levels:
	best_yes_bid = float(yes_levels[0][0])
	best_no_bid = float(no_levels[0][0])
	best_yes_ask = 1.0 - best_no_bid
	spread = best_yes_ask - best_yes_bid

	print(f"Best Yes bid: ${best_yes_bid:.4f}")
	print(f"Best Yes ask: ${best_yes_ask:.4f}")
	print(f"Spread: ${spread:.4f}")
	print(f"Midpoint: ${(best_yes_bid + best_yes_ask) / 2:.4f}")

response = requests.get(
	f"{BASE_URL}/markets/trades",
	parmas={"ticker": ticker, "limit": 5}
)
trades = response.json().get("trades", [])

print(f"Recent trades for {ticker}:\n")
for t in trades:
	print(f"   Price: ${t.get('yes_price_dollars', t.get('yes_price', 'N/A'))} |"
		f"Count: {t.get('count_fp', t.get('count', 'N/A'))} | "
		f"Taker: {t.get('taker_side', 'N/A')} | "
		f"Time: {t.get('created_time', 'N/A')}")

#Authentication
load_dotenv()

#make account to get ID
#look into UI login - or just UI itself
#fuck you the private key would be a pain
##fuck you webscrap that shit
#fuck you might work as a background run not front end
##Account parasing
#would still need them to create
## what about secondary login
#have you ever used kalshi
# no, but you haven't either
## tocah motherfucker
# ha ha you can't even spell
## neither can you
# ... ... ... fuck you
API_KEY_ID = os.getenv("API KEY")
PRIVATE_KEY_PATH = os.getenv("Key Path")

config = Configuration(host=BASE_URL)

with open(PRIVATE_KEY_PATH, "r") as f:
	config.private_key_pem = f.read()

config.api_key_id = API_KEY_ID

client = KalshiClient(config)

balance = client.get_balance()
print(f"Balance: ${balance.balance / 100:.2f}")

#Place bet
#Make user input for bet, set as integer
bet_amount = 2.00

current_ask = float(market_detail.get('yes_ask_dollars', '0'))
count = int(bet_amount / current_ask)

print(f"Current ask: ${current_ask}")
print(f"Bet amount: ${bet_amount}")
print(f"Contracts: {count} (at ${current_ask} each = ${count * current_ask:.2f})")

results = client.create_order(
	ticker=ticker,
	action="buy",
	side="yes",
	count=count,
	yes_price=99,
	type="limit",
	time_in_force="fill_or_kill",
)
print(f"\n Order executed!")
print(f"   Order ID: {result.order.order_id}")
print(f"   Status: {result.order.status}")

#Get open positions
positions = client.get_positions()
market_positions = positions.market_positions or []
print(f"Open positions: {len(market_positions)}\n")

for pos in market_positions:
	print(f"   Market: {pos.ticker}")
	print(f"   Position: {pos.position_fp} contracts")
	print(f"   Market exposure: ${pos.market_exposure_dollars}")
	print()


#Place a limit order
bet_amount = 2.00
price_per_contract = 0.30s

count = int(bet_amount / price_per_contract)
price_cents = int(price_per_contract * 100)

print(f"Bet amount:${bet_amount}")
print(f"Price per contracts: {price_per_contract}")
print(f"Contracts: {count}")
print(f"Total cost if filled: ${count * price_per_contract:.2f}")

result = client.create_order(
	ticker=ticker,
	action="buy",
	side="yes",
	count=count,
	yes_price=price_cents,
	type="limit",
	time_in_force="good_till_canceled",
)
limit_order_id = result.order.order_id

print(f"\nLimit oder placed")
print(f"   Order ID: {limit_order_id}")
print(f"   Status: {result.order.status}")

#Find Open Orders
orders_resp = client.get_orders(status="resting")
orders = orders_resp.orders or []
print(f"Resting orders: {len(orders)}\n")

for o in orders:
	print(f"   ID: {o.order_id}")
	print(f"   Market: {o.ticker}")
	print(f"   {o.action.upper()} {o.side.upper()} @ ${o.yes_price_dollars}")
	print(f"   Remaining: {o.remaining_count_fp} contracts")
	print()

#Cancel Order
result = client.cancel_order(order_id=limit_order_id)
print(f"Cancelled order: {limit_order_id}")