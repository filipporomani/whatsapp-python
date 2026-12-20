# Requires: pip install "whatsapp-python[dotenv]"
from os import getenv

from dotenv import load_dotenv

from whatsapp import Message, WhatsApp

if __name__ == "__main__":
    load_dotenv()
    messenger = WhatsApp(token=getenv("TOKEN"), phone_number_id={1: "1234", 2: "5678"})

    data = {"your": "data"}

    msg = Message(data=data, instance=messenger)
    msg.reply("lol")

    print(msg)
