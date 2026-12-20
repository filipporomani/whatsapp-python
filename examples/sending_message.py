# Requires: pip install "whatsapp-python[dotenv]"
from os import getenv

from dotenv import load_dotenv

from whatsapp import Message, WhatsApp

if __name__ == "__main__":
    load_dotenv()
    messenger = WhatsApp(token=getenv("TOKEN"), phone_number_id={1: "1234", 2: "5678"})

    msg = Message(instance=messenger, content="Hello World!", to="919999999999")
    response = msg.send(sender=1)

    print(response)
