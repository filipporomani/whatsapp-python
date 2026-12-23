"""Build a 2-screen WhatsApp Flow in Python and print the Flow JSON (placeholders only)."""

from whatsapp.flow_builder import (
    Complete,
    Dropdown,
    Flow,
    Footer,
    Form,
    Navigate,
    Option,
    Screen,
    TextHeading,
    TextInput,
    ref,
)

flow = Flow(screens=[
    Screen("DETAILS", title="Your details", children=[
        TextHeading("Tell us about you"),
        Form("details_form", [
            TextInput("Name", "name", required=True),
            Dropdown("Topic", "topic", [Option("sales", "Sales"), Option("support", "Support")],
                     required=True),
            Footer("Continue", Navigate("THANKS", {"name": ref.form("name"),
                                                   "topic": ref.form("topic")})),
        ]),
    ]),
    Screen("THANKS", title="Thank you", terminal=True, success=True,
           data={"name": {"type": "string", "__example__": "Ada"},
                 "topic": {"type": "string", "__example__": "sales"}},
           children=[
               TextHeading("Thanks, " + ref.data("name")),
               Footer("Done", Complete({"name": ref.data("name"), "topic": ref.data("topic")})),
           ]),
])

flow.assert_valid()
print(flow.to_json(indent=2))

# With a connected client (placeholders):
# wa = WhatsApp(token="<TOKEN>", phone_id="<PHONE_ID>", ...)
# created = wa.create_flow(name="Contact form", categories=["LEAD_GENERATION"],
#                          flow_json=flow.to_dict())
# wa.update_flow_json("<FLOW_ID>", flow.to_dict())
