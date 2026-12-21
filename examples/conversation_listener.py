"""A tiny multi-step conversation using ``wa.listen`` and filters.

Run:  python examples/conversation_listener.py   (placeholders below)
"""

import logging

from whatsapp import AsyncWhatsApp, ListenerTimeout, filters

logging.basicConfig(level=logging.INFO)

wa = AsyncWhatsApp(
    token="YOUR_ACCESS_TOKEN",
    phone_number_id={"main": "YOUR_PHONE_NUMBER_ID"},
    verify_token="YOUR_VERIFY_TOKEN",
    app_secret="YOUR_APP_SECRET",
    # Return 200 to Meta right away while the handler waits for the user.
    background_handlers=True,
)


@wa.on_message(filters=filters.text & filters.startswith("/order"))
async def order(msg):
    await msg.reply("What would you like? (pizza / pasta)")
    try:
        choice = await msg.wait_for_reply(
            filters=filters.text & (filters.equals("pizza") | filters.equals("pasta")),
            timeout=120,
        )
        await choice.reply("How many?")
        qty = await choice.wait_for_reply(filters=filters.regex(r"^\d+$"), timeout=120)
        await qty.reply("Order received, thanks!")
    except ListenerTimeout:
        await msg.reply("Timed out, send /order to start again.")


@wa.on_message
async def fallback(msg):
    await msg.reply("Send /order to start an order.")


if __name__ == "__main__":
    wa.run(port=5000)
