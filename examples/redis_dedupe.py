"""Share webhook de-duplication between several worker processes via Redis."""

import redis

from whatsapp import WhatsApp
from whatsapp.dedupe import RedisDedupe

wa = WhatsApp(
    token="YOUR_ACCESS_TOKEN",
    phone_number_id={"main": "YOUR_PHONE_NUMBER_ID"},
    verify_token="a-long-random-string",
    dedupe_store=RedisDedupe(redis.Redis.from_url("redis://localhost:6379/0"), ttl=86400),
)

# Async variant:
#   import redis.asyncio as aredis
#   from whatsapp.dedupe import AsyncRedisDedupe
#   dedupe_store=AsyncRedisDedupe(aredis.Redis.from_url("redis://localhost:6379/0"))


@wa.on_message
def handle(msg):
    print(msg.id)


if __name__ == "__main__":
    wa.run()
