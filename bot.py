import requests
from bs4 import BeautifulSoup
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
import schedule
import time
import threading
import asyncio

# Il tuo TOKEN
TOKEN = '8346129588:AAEPHzyA98DWEgTaNVM3O6xlSdMVrrEYp58'

# Ricerche
searches = [
    {'keywords': 'Yonex EZONE 100 2025 tennis racket used', 'threshold': 120.0,
     'variations': ['Yonex Ezone 100 2025', 'Yonex EZONE 100 8th gen', 'Yonex EZONE 100 2025 racket']},
    {'keywords': 'Head Speed MP 2026 tennis racket used', 'threshold': 150.0,
     'variations': ['Head Speed MP 2026', 'Head Speed MP Hy-Bor 2026', 'Head Speed MP 2026 racket']}
]

checked_items = set()

def scrape_ebay(keywords):
    url = f"https://www.ebay.com/sch/i.html?_from=R40&_nkw={keywords.replace(' ', '+')}&_sacat=0&_sop=15"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124 Safari/537.36"}
    try:
        r = requests.get(url, headers=headers, timeout=12)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        items = []
        for li in soup.select("li.s-item")[:12]:
            title = li.select_one(".s-item__title")
            price = li.select_one(".s-item__price")
            link = li.select_one(".s-item__link")
            if title and price and link:
                title_text = title.get_text(strip=True)
                price_text = price.get_text(strip=True).replace("EUR", "").replace("$", "").replace(",", "").split("to")[0].strip()
                try:
                    p = float(price_text)
                    if "$" in price_text: p *= 0.92
                except:
                    continue
                cond = "Used" if "Pre-owned" in li.text else "New" if "New" in li.text else "?"
                items.append({"title": title_text, "price": p, "cond": cond, "link": link["href"].split("?")[0]})
        return items
    except Exception as e:
        print(f"Scraping error ({keywords}): {e}")
        return []

async def check_prices(app: "Application", chat_id: int):
    for s in searches:
        all_items = scrape_ebay(s["keywords"])
        for v in s["variations"]:
            all_items.extend(scrape_ebay(v))
        seen = {i["link"]: i for i in all_items}.values()
        for item in seen:
            if item["price"] < s["threshold"] and item["link"] not in checked_items:
                txt = f"OFFERTA BASSA!\n{s['keywords'].split()[0]} {s['keywords'].split()[1]}\n{item['title']}\n€ {item['price']:.2f}  ({item['cond']})\n{item['link']}"
                await app.bot.send_message(chat_id, txt)
                checked_items.add(item["link"])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    await update.message.reply_text("Bot partito!\nControllo ogni ~15 min per Yonex <120€ e Head <150€")
    threading.Thread(target=run_loop, args=(context.application, chat_id), daemon=True).start()

async def set_search(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if len(args) < 3:
        await update.message.reply_text("Es: /set_search yonex \"Yonex EZONE 100 2025 used\" 130")
        return
    model = args[0].lower()
    thresh = float(args[-1])
    kw = " ".join(args[1:-1])
    for s in searches:
        if model in s["keywords"].lower():
            s["keywords"] = kw
            s["threshold"] = thresh
            await update.message.reply_text(f"Aggiornato {model}: {kw} < {thresh}€")
            return
    await update.message.reply_text("Usa yonex o head")

def run_loop(app, chat_id):
    schedule.every(15).minutes.do(lambda: asyncio.run_coroutine_threadsafe(check_prices(app, chat_id), asyncio.get_event_loop()))
    while True:
        schedule.run_pending()
        time.sleep(60)

if __name__ == "__main__":
    print("Avvio bot...")
    application = ApplicationBuilder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("set_search", set_search))
    application.run_polling(allowed_updates=Update.ALL_TYPES)