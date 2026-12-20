# Requires: pip install "whatsapp-python[dotenv]"
from os import getenv

from dotenv import load_dotenv

from whatsapp import WhatsApp

if __name__ == "__main__":
    load_dotenv()
    messenger = WhatsApp(token=getenv("TOKEN"), phone_number_id={1: "1234", 2: "5678"})

    response = messenger.send_audio(
        audio="https://www.soundhelix.com/examples/mp3/SoundHelix-Song-1.mp3",
        recipient_id="255757xxxxxx",
        sender=1,
    )

    print(response)
