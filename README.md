# 🪙 Live Crypto Personal Assistant v2

A real-time cryptocurrency assistant with **memory, price alerts, and a multi-coin watchlist** — built and run for **$0**.

## What's New in v2

| Feature | How it works |
|---|---|
| 🧠 **Memory** | Remembers your portfolio, preferences, and facts across sessions (stored in `data/conversation_memory.json`) |
| 🔔 **Price Alerts** | Set alerts like "tell me when ETH drops below 3000" — checks live prices against targets |
| 📋 **Watchlist** | Track multiple coins — sidebar shows live prices + 24h change for all watched coins |
| 📊 **Live Sidebar** | Watchlist prices, active alerts, and memories update in the sidebar in real-time |
| 🗑️ **Data Controls** | Clear chat only, or wipe all data (watchlist + alerts + memory) from the sidebar |

## Architecture

```
┌──────────────────┐     ┌──────────────────────┐     ┌──────────────┐
│  Streamlit UI    │────▶│  LangChain Agent     │────▶│  Groq API    │
│  • Chat          │◀────│  (11 tools bound)    │◀────│  (Llama 3.3) │
│  • Sidebar       │     └──────────┬───────────┘     └──────────────┘
│    panels        │                │ tool calls
└──────────────────┘     ┌──────────▼───────────┐
                         │  Tools:              │
                         │  • get_crypto_price   │──▶ Binance API
                         │  • get_24h_stats      │──▶ Binance API
                         │  • add_to_watchlist   │──▶ data/watchlist.json
                         │  • get_watchlist      │──▶ data/ + Binance
                         │  • set_price_alert    │──▶ data/alerts.json
                         │  • check_alerts       │──▶ data/ + Binance
                         │  • save/recall_memory │──▶ data/memory.json
                         └──────────────────────┘
```

## Quick Start

```bash
# 1. Get free Groq key at https://console.groq.com
# 2. Configure
cp .env.example .env   # Edit and paste your key

# 3. Install
pip install -r requirements.txt

# 4. Run
streamlit run app.py
```

## Example Conversations

```
You: What's the price of Bitcoin?
Bot: [fetches BTCUSDT] Bitcoin is trading at $84,231.50...

You: Add BTC, ETH, and SOL to my watchlist
Bot: ✅ Added BTCUSDT, ETHUSDT, SOLUSDT to your watchlist.

You: Show my watchlist
Bot: [fetches all 3] Here's your watchlist: BTC $84,231 (+1.2%), ETH $3,142 (-0.5%)...

You: Alert me when ETH goes above 4000
Bot: 🔔 Alert set: ETHUSDT ≥ $4,000.00

You: Remember that I hold 2 BTC and 50 SOL
Bot: 🧠 Remembered: User holds 2 BTC and 50 SOL

You: What do you remember about me?
Bot: [recalls memory] You mentioned that you hold 2 BTC and 50 SOL.

You: Check my alerts
Bot: [checks live prices] 0 triggered, 1 still pending (ETH currently $3,142).
```

## File Structure

```
├── app.py                  # Complete application
├── requirements.txt        # Dependencies
├── .env.example            # API key template
├── README.md               # This file
└── data/                   # Auto-created persistent storage
    ├── watchlist.json      # Tracked coins
    ├── alerts.json         # Price alerts
    └── conversation_memory.json  # User facts & preferences
```

## Cost: $0.00

| Component | Cost |
|---|---|
| Binance Public API | Free (no key needed) |
| Groq API (Llama 3.3 70B) | Free tier |
| Streamlit | Free (local) |
| LangChain | Open source |
| Storage | Local JSON files |
