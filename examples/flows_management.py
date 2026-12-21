"""Create, validate, preview and delete a draft Flow (placeholders only)."""

from whatsapp import WhatsApp
from whatsapp.errors import FlowValidationError

wa = WhatsApp(
    token="YOUR_ACCESS_TOKEN",
    phone_number_id={"main": "YOUR_PHONE_NUMBER_ID"},
    business_account_id="YOUR_WABA_ID",
)

flow_json = {
    "version": "7.2",
    "screens": [
        {
            "id": "WELCOME",
            "title": "Welcome",
            "terminal": True,
            "success": True,
            "data": {},
            "layout": {
                "type": "SingleColumnLayout",
                "children": [
                    {"type": "TextHeading", "text": "Hello"},
                    {
                        "type": "Footer",
                        "label": "Done",
                        "on-click-action": {"name": "complete", "payload": {}},
                    },
                ],
            },
        }
    ],
}

flow_id = wa.create_flow("Example flow", ["OTHER"])["id"]
try:
    wa.update_flow_json(flow_id, flow_json, strict=True)
    preview = wa.get_flow_preview(flow_id)["preview"]
    print("Preview:", preview["preview_url"])
except FlowValidationError as exc:
    for issue in exc.errors:
        print(issue.get("message"))
finally:
    wa.delete_flow(flow_id)  # only drafts can be deleted
