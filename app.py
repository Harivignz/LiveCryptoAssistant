"""
╔══════════════════════════════════════════════════════════════════╗
║         🪙 LIVE CRYPTO PERSONAL ASSISTANT v2.0 🪙               ║
║                                                                  ║
║  New in v2: Memory · Price Alerts · Multi-Coin Watchlist        ║
║  Stack: Streamlit · LangChain · Groq (Llama 3.3) · Binance API ║
║  Cost:  $0.00 — All free-tier / public APIs                     ║
╚══════════════════════════════════════════════════════════════════╝
"""

import os
import json
import time
import requests
import streamlit as st
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

from langchain_core.tools import tool
from langchain_core.messages import (
    HumanMessage,
    AIMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_groq import ChatGroq

# ─────────────────────────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────────────────────────
load_dotenv()

BINANCE_BASE_URL = "https://api.binance.com"
GROQ_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
]
MAX_RETRIES = 3

# Persistent storage paths
DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
MEMORY_FILE = DATA_DIR / "conversation_memory.json"
WATCHLIST_FILE = DATA_DIR / "watchlist.json"
ALERTS_FILE = DATA_DIR / "alerts.json"


# ─────────────────────────────────────────────────────────────────
# Persistence Helpers
# ─────────────────────────────────────────────────────────────────

def load_json(path: Path, default=None):
    """Load JSON from file, returning default if missing or corrupt."""
    if default is None:
        default = []
    try:
        if path.exists():
            return json.loads(path.read_text())
    except (json.JSONDecodeError, IOError):
        pass
    return default


def save_json(path: Path, data):
    """Save data as JSON to file."""
    path.write_text(json.dumps(data, indent=2, default=str))


# ─────────────────────────────────────────────────────────────────
# STEP 1 — LangChain Tools
# ─────────────────────────────────────────────────────────────────

# ── Binance Data Tools ───────────────────────────────────────────

@tool
def get_crypto_price(symbol: str) -> str:
    """
    Fetch the latest live price for a cryptocurrency from Binance.

    Args:
        symbol: The Binance trading pair symbol in UPPERCASE, e.g. 'BTCUSDT', 'ETHUSDT'.
    """
    symbol = symbol.strip().upper()
    try:
        resp = requests.get(
            f"{BINANCE_BASE_URL}/api/v3/ticker/price",
            params={"symbol": symbol}, timeout=10,
        )
        if resp.status_code == 400:
            return json.dumps({"error": f"Invalid symbol '{symbol}'. Use a Binance pair like BTCUSDT."})
        resp.raise_for_status()
        d = resp.json()
        return json.dumps({"symbol": d["symbol"], "price_usd": float(d["price"])})
    except requests.exceptions.RequestException as e:
        return json.dumps({"error": f"Network error: {str(e)}"})


@tool
def get_24h_stats(symbol: str) -> str:
    """
    Fetch 24-hour rolling statistics for a cryptocurrency from Binance.
    Includes price change, percentage change, high, low, and volume.

    Args:
        symbol: The Binance trading pair symbol in UPPERCASE, e.g. 'BTCUSDT'.
    """
    symbol = symbol.strip().upper()
    try:
        resp = requests.get(
            f"{BINANCE_BASE_URL}/api/v3/ticker/24hr",
            params={"symbol": symbol}, timeout=10,
        )
        if resp.status_code == 400:
            return json.dumps({"error": f"Invalid symbol '{symbol}'."})
        resp.raise_for_status()
        d = resp.json()
        return json.dumps({
            "symbol":               d["symbol"],
            "last_price":           float(d["lastPrice"]),
            "price_change":         float(d["priceChange"]),
            "price_change_percent": float(d["priceChangePercent"]),
            "high_24h":             float(d["highPrice"]),
            "low_24h":              float(d["lowPrice"]),
            "volume":               float(d["volume"]),
            "quote_volume_usd":     float(d["quoteVolume"]),
            "weighted_avg_price":   float(d["weightedAvgPrice"]),
        })
    except requests.exceptions.RequestException as e:
        return json.dumps({"error": f"Network error: {str(e)}"})


# ── Watchlist Tools ──────────────────────────────────────────────

@tool
def add_to_watchlist(symbol: str) -> str:
    """
    Add a cryptocurrency to the user's personal watchlist.

    Args:
        symbol: The Binance trading pair symbol, e.g. 'BTCUSDT'.
    """
    symbol = symbol.strip().upper()
    watchlist = load_json(WATCHLIST_FILE, [])
    if symbol in watchlist:
        return json.dumps({"status": "already_exists", "message": f"{symbol} is already in your watchlist.", "watchlist": watchlist})
    watchlist.append(symbol)
    save_json(WATCHLIST_FILE, watchlist)
    return json.dumps({"status": "added", "message": f"✅ {symbol} added to watchlist.", "watchlist": watchlist})


@tool
def remove_from_watchlist(symbol: str) -> str:
    """
    Remove a cryptocurrency from the user's personal watchlist.

    Args:
        symbol: The Binance trading pair symbol to remove, e.g. 'BTCUSDT'.
    """
    symbol = symbol.strip().upper()
    watchlist = load_json(WATCHLIST_FILE, [])
    if symbol not in watchlist:
        return json.dumps({"status": "not_found", "message": f"{symbol} is not in your watchlist.", "watchlist": watchlist})
    watchlist.remove(symbol)
    save_json(WATCHLIST_FILE, watchlist)
    return json.dumps({"status": "removed", "message": f"🗑️ {symbol} removed from watchlist.", "watchlist": watchlist})


@tool
def get_watchlist_prices() -> str:
    """
    Fetch live prices for ALL coins in the user's watchlist at once.
    Returns prices for every tracked symbol.
    """
    watchlist = load_json(WATCHLIST_FILE, [])
    if not watchlist:
        return json.dumps({"status": "empty", "message": "Your watchlist is empty. Ask me to add coins like 'add BTC to my watchlist'."})

    results = []
    for sym in watchlist:
        try:
            resp = requests.get(
                f"{BINANCE_BASE_URL}/api/v3/ticker/24hr",
                params={"symbol": sym}, timeout=10,
            )
            if resp.status_code == 200:
                d = resp.json()
                results.append({
                    "symbol":       sym,
                    "price":        float(d["lastPrice"]),
                    "change_pct":   float(d["priceChangePercent"]),
                    "high_24h":     float(d["highPrice"]),
                    "low_24h":      float(d["lowPrice"]),
                })
            else:
                results.append({"symbol": sym, "error": "Failed to fetch"})
        except Exception:
            results.append({"symbol": sym, "error": "Network error"})

    return json.dumps({"watchlist": results, "count": len(results)})


# ── Alert Tools ──────────────────────────────────────────────────

@tool
def set_price_alert(symbol: str, target_price: float, direction: str) -> str:
    """
    Set a price alert for a cryptocurrency. The alert triggers when the price
    crosses the target in the specified direction.

    Args:
        symbol: The Binance trading pair symbol, e.g. 'BTCUSDT'.
        target_price: The price threshold to alert on.
        direction: Either 'above' (alert when price >= target) or 'below' (alert when price <= target).
    """
    symbol = symbol.strip().upper()
    direction = direction.strip().lower()
    if direction not in ("above", "below"):
        return json.dumps({"error": "Direction must be 'above' or 'below'."})

    alerts = load_json(ALERTS_FILE, [])
    alert = {
        "id": len(alerts) + 1,
        "symbol": symbol,
        "target_price": target_price,
        "direction": direction,
        "created_at": datetime.now().isoformat(),
        "triggered": False,
    }
    alerts.append(alert)
    save_json(ALERTS_FILE, alerts)

    return json.dumps({
        "status": "created",
        "message": f"🔔 Alert set: {symbol} {'≥' if direction == 'above' else '≤'} ${target_price:,.2f}",
        "alert": alert,
    })


@tool
def check_alerts() -> str:
    """
    Check all active price alerts against current live prices.
    Returns which alerts have been triggered and which are still pending.
    """
    alerts = load_json(ALERTS_FILE, [])
    if not alerts:
        return json.dumps({"status": "no_alerts", "message": "You have no alerts set. Try 'alert me when BTC goes above 100000'."})

    triggered = []
    pending = []

    for alert in alerts:
        if alert.get("triggered"):
            continue

        try:
            resp = requests.get(
                f"{BINANCE_BASE_URL}/api/v3/ticker/price",
                params={"symbol": alert["symbol"]}, timeout=10,
            )
            if resp.status_code == 200:
                current_price = float(resp.json()["price"])
                hit = False
                if alert["direction"] == "above" and current_price >= alert["target_price"]:
                    hit = True
                elif alert["direction"] == "below" and current_price <= alert["target_price"]:
                    hit = True

                if hit:
                    alert["triggered"] = True
                    alert["triggered_at"] = datetime.now().isoformat()
                    alert["triggered_price"] = current_price
                    triggered.append(alert)
                else:
                    alert["current_price"] = current_price
                    pending.append(alert)
        except Exception:
            pending.append(alert)

    save_json(ALERTS_FILE, alerts)

    return json.dumps({
        "triggered": triggered,
        "pending": pending,
        "message": f"🔔 {len(triggered)} alert(s) triggered, {len(pending)} still pending."
    })


@tool
def list_alerts() -> str:
    """
    List all price alerts (both active and triggered).
    """
    alerts = load_json(ALERTS_FILE, [])
    if not alerts:
        return json.dumps({"status": "empty", "message": "No alerts set."})

    active = [a for a in alerts if not a.get("triggered")]
    triggered = [a for a in alerts if a.get("triggered")]
    return json.dumps({
        "active_alerts": active,
        "triggered_alerts": triggered,
        "total": len(alerts),
    })


@tool
def clear_alerts() -> str:
    """
    Delete all price alerts (both active and triggered).
    """
    save_json(ALERTS_FILE, [])
    return json.dumps({"status": "cleared", "message": "🗑️ All alerts have been cleared."})


# ── Memory / Recall Tool ────────────────────────────────────────

@tool
def recall_memory() -> str:
    """
    Retrieve the user's conversation memory — key facts and preferences
    the assistant has remembered from previous conversations.
    """
    memory = load_json(MEMORY_FILE, {"facts": []})
    if not memory.get("facts"):
        return json.dumps({"status": "empty", "message": "No memories stored yet."})
    return json.dumps(memory)


@tool
def save_memory(fact: str) -> str:
    """
    Save an important fact or preference about the user to long-term memory.
    Use this when the user shares a preference, portfolio detail, or asks
    you to remember something.

    Args:
        fact: A concise statement to remember, e.g. 'User holds 2 BTC and 10 ETH'.
    """
    memory = load_json(MEMORY_FILE, {"facts": []})
    memory["facts"].append({
        "fact": fact,
        "saved_at": datetime.now().isoformat(),
    })
    # Keep last 50 memories to avoid bloat
    memory["facts"] = memory["facts"][-50:]
    save_json(MEMORY_FILE, memory)
    return json.dumps({"status": "saved", "message": f"🧠 Remembered: {fact}"})


# ── All Tools ────────────────────────────────────────────────────

tools = [
    # Data
    get_crypto_price,
    get_24h_stats,
    # Watchlist
    add_to_watchlist,
    remove_from_watchlist,
    get_watchlist_prices,
    # Alerts
    set_price_alert,
    check_alerts,
    list_alerts,
    clear_alerts,
    # Memory
    recall_memory,
    save_memory,
]
TOOL_MAP = {t.name: t for t in tools}


# ─────────────────────────────────────────────────────────────────
# STEP 2 — LLM + Agent with Retry & Fallback
# ─────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are a helpful, live crypto personal assistant with memory, alerts, and a watchlist system.

YOUR CAPABILITIES:
📊 **Market Data** — Fetch live prices and 24h stats from Binance.
📋 **Watchlist** — Users can add/remove coins and check all watchlist prices at once.
🔔 **Price Alerts** — Users can set alerts for when a coin goes above/below a target price.
🧠 **Memory** — You can remember user preferences, portfolio details, and key facts across sessions.

RULES:
1. ALWAYS use tools to fetch real-time data. NEVER hallucinate prices.
2. Convert coin names to Binance format: Bitcoin→BTCUSDT, Ethereum→ETHUSDT, Solana→SOLUSDT, etc.
3. When a user says "remember this" or shares portfolio info, use save_memory.
4. At the start of a conversation, if the user asks something personal, use recall_memory.
5. When a user asks to "watch" or "track" a coin, add it to the watchlist.
6. When a user says "alert me when BTC hits 100k", set a price alert with the right direction.
7. When a user says "check my alerts", use check_alerts to see if any triggered.
8. Give brief, professional summaries. Format large numbers with commas.
9. If a tool returns an error, tell the user politely.

IMPORTANT: When calling tools, use the standard tool calling format.
Do NOT wrap tool calls in XML tags like <function=...>. Just use the normal tool/function calling mechanism."""


def create_llm(model_name: str):
    """Create a ChatGroq LLM instance with tools bound."""
    api_key = os.getenv("GROQ_API_KEY")
    llm = ChatGroq(
        model=model_name,
        temperature=0,
        api_key=api_key,
        max_tokens=1024,
    )
    return llm.bind_tools(tools)


def _run_single_attempt(llm_with_tools, messages: list) -> str:
    """Single agentic loop: LLM → tool calls → execute → repeat."""
    local_messages = list(messages)
    max_iterations = 8  # Higher limit for multi-tool workflows

    for _ in range(max_iterations):
        response = llm_with_tools.invoke(local_messages)

        if not response.tool_calls:
            return response.content or "I wasn't able to generate a response."

        local_messages.append(response)

        for tc in response.tool_calls:
            name, args, tid = tc["name"], tc["args"], tc["id"]
            if name in TOOL_MAP:
                try:
                    result = TOOL_MAP[name].invoke(args)
                except Exception as e:
                    result = json.dumps({"error": str(e)})
            else:
                result = json.dumps({"error": f"Unknown tool: {name}"})
            local_messages.append(ToolMessage(content=str(result), tool_call_id=tid))

    # Fallback: force text response
    plain_llm = ChatGroq(
        model=GROQ_MODELS[-1], temperature=0,
        api_key=os.getenv("GROQ_API_KEY"), max_tokens=1024,
    )
    return plain_llm.invoke(local_messages).content or "Sorry, please try again."


def run_agent(user_input: str, chat_history: list) -> str:
    """Agent runner with retry + model fallback."""
    messages = [SystemMessage(content=SYSTEM_PROMPT)]
    messages.extend(chat_history)
    messages.append(HumanMessage(content=user_input))

    last_error = None
    for model_name in GROQ_MODELS:
        llm = create_llm(model_name)
        for attempt in range(MAX_RETRIES):
            try:
                return _run_single_attempt(llm, messages)
            except Exception as e:
                last_error = e
                if "tool_use_failed" in str(e) or "failed_generation" in str(e):
                    if attempt < MAX_RETRIES - 1:
                        continue
                    break
                raise e
    raise last_error


# ─────────────────────────────────────────────────────────────────
# STEP 3 — Streamlit UI
# ─────────────────────────────────────────────────────────────────

def render_sidebar():
    """Render the sidebar with watchlist, alerts, and controls."""
    with st.sidebar:
        st.markdown("## 🪙 Crypto Assistant v2")
        st.caption(f"Models: `{'` → `'.join(GROQ_MODELS)}`")
        st.divider()

        # ── Live Watchlist Panel ─────────────────────────────────
        st.markdown("### 📋 Watchlist")
        watchlist = load_json(WATCHLIST_FILE, [])
        if watchlist:
            for sym in watchlist:
                try:
                    resp = requests.get(
                        f"{BINANCE_BASE_URL}/api/v3/ticker/24hr",
                        params={"symbol": sym}, timeout=5,
                    )
                    if resp.status_code == 200:
                        d = resp.json()
                        price = float(d["lastPrice"])
                        change = float(d["priceChangePercent"])
                        icon = "🟢" if change >= 0 else "🔴"
                        st.markdown(
                            f"{icon} **{sym.replace('USDT','')}** — "
                            f"${price:,.2f} ({change:+.2f}%)"
                        )
                except Exception:
                    st.markdown(f"⚪ **{sym}** — error")
        else:
            st.caption("Empty — ask me to add coins!")

        st.divider()

        # ── Active Alerts Panel ──────────────────────────────────
        st.markdown("### 🔔 Active Alerts")
        alerts = load_json(ALERTS_FILE, [])
        active = [a for a in alerts if not a.get("triggered")]
        if active:
            for a in active:
                arrow = "↑" if a["direction"] == "above" else "↓"
                st.markdown(
                    f"**{a['symbol'].replace('USDT','')}** "
                    f"{arrow} ${a['target_price']:,.2f}"
                )
        else:
            st.caption("No active alerts")

        triggered = [a for a in alerts if a.get("triggered")]
        if triggered:
            st.markdown(f"✅ {len(triggered)} triggered")

        st.divider()

        # ── Memory Panel ─────────────────────────────────────────
        st.markdown("### 🧠 Memory")
        memory = load_json(MEMORY_FILE, {"facts": []})
        facts = memory.get("facts", [])
        if facts:
            for f in facts[-5:]:  # Show last 5
                st.caption(f"• {f['fact']}")
            if len(facts) > 5:
                st.caption(f"... and {len(facts) - 5} more")
        else:
            st.caption("No memories yet")

        st.divider()

        # ── Example Prompts ──────────────────────────────────────
        st.markdown("### 💡 Try asking")
        st.markdown(
            "- *What's the price of Bitcoin?*\n"
            "- *Add ETH and SOL to my watchlist*\n"
            "- *Show my watchlist*\n"
            "- *Alert me when BTC goes above 100k*\n"
            "- *Check my alerts*\n"
            "- *Remember that I hold 2 BTC*\n"
            "- *What do you remember about me?*"
        )

        st.divider()

        # ── Control Buttons ──────────────────────────────────────
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🗑️ Chat", use_container_width=True):
                st.session_state.messages = []
                st.rerun()
        with col2:
            if st.button("🗑️ All Data", use_container_width=True):
                st.session_state.messages = []
                save_json(WATCHLIST_FILE, [])
                save_json(ALERTS_FILE, [])
                save_json(MEMORY_FILE, {"facts": []})
                st.rerun()

        st.divider()
        st.caption(
            "Data: Binance API (free)\n"
            "LLM: Groq free tier\n"
            "Orch: LangChain\n"
            "UI: Streamlit"
        )


def main():
    st.set_page_config(page_title="Crypto Assistant v2", page_icon="🪙", layout="centered")

    st.markdown("""
    <style>
        .block-container { max-width: 740px; }
        .stChatMessage { border-radius: 12px; }
        div[data-testid="stSidebarContent"] { padding-top: 1rem; }
    </style>
    """, unsafe_allow_html=True)

    # Validate API key
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        st.error(
            "⚠️ **GROQ_API_KEY not found.** "
            "Create a free key at https://console.groq.com and add it to a `.env` file:\n\n"
            "```\nGROQ_API_KEY=gsk_your_key_here\n```"
        )
        st.stop()

    # Render sidebar (watchlist + alerts + memory panels)
    render_sidebar()

    # Session state
    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Header
    st.title("🪙 Live Crypto Assistant v2")
    st.caption("Prices · Watchlist · Alerts · Memory — 100% free")

    # Render chat history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Handle input
    if user_input := st.chat_input("Ask me anything about crypto…"):
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        chat_history = []
        for msg in st.session_state.messages[:-1]:
            if msg["role"] == "user":
                chat_history.append(HumanMessage(content=msg["content"]))
            else:
                chat_history.append(AIMessage(content=msg["content"]))

        with st.chat_message("assistant"):
            with st.spinner("Working…"):
                try:
                    response = run_agent(user_input, chat_history)
                except Exception as e:
                    response = (
                        f"⚠️ Error: `{str(e)}`\n\n"
                        "Please wait a moment and try again (Groq free-tier rate limit)."
                    )
            st.markdown(response)

        st.session_state.messages.append({"role": "assistant", "content": response})

        # Auto-refresh sidebar after tool actions
        st.rerun()


if __name__ == "__main__":
    main()
