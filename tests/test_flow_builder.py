import json

import pytest

from whatsapp.ext._flows import normalize_flow_json
from whatsapp.flow_builder import (
    CalendarPicker,
    CheckboxGroup,
    Complete,
    DataExchange,
    DatePicker,
    Dropdown,
    EmbeddedLink,
    Flow,
    Footer,
    Form,
    If,
    Image,
    Navigate,
    OpenUrl,
    OptIn,
    Option,
    RadioButtonsGroup,
    Raw,
    RichText,
    Screen,
    Switch,
    TextArea,
    TextBody,
    TextCaption,
    TextHeading,
    TextInput,
    TextSubheading,
    UpdateData,
    data_field,
    ref,
)


def hello() -> Flow:
    return Flow(screens=[Screen("HELLO", title="Hello", terminal=True, success=True, children=[
        TextHeading("Hello"), Footer("Done", Complete())])])


def test_refs():
    assert ref.data("a") == "${data.a}"
    assert ref.form("a") == "${form.a}"
    assert ref.screen("S", "f") == "${screen.S.form.f}"
    assert ref.screen("S", "f", storage="data") == "${screen.S.data.f}"
    with pytest.raises(ValueError):
        ref.screen("S", "f", storage="x")


def test_docs_static_example():  # flowjson docs: "Static properties"
    expected = {
        "version": "7.3",
        "screens": [{"id": "DEMO_SCREEN", "title": "Demo Screen", "terminal": True,
                     "success": True,
                     "layout": {"type": "SingleColumnLayout", "children": [
                         {"type": "TextHeading", "text": "This is a static heading"},
                         {"type": "Footer", "label": "Static footer label",
                          "on-click-action": {"name": "complete", "payload": {}}}]}}],
    }
    flow = Flow(screens=[Screen("DEMO_SCREEN", title="Demo Screen", terminal=True, success=True,
                                children=[TextHeading("This is a static heading"),
                                          Footer("Static footer label", Complete())])])
    assert flow.to_dict() == expected
    assert flow.validate() == []


def test_docs_form_example():  # flowjson docs: "Forms and Form properties"
    expected = {"version": "7.3", "screens": [{
        "id": "FORM_EXAMPLE", "title": "Demo Screen", "terminal": True, "success": True,
        "data": {},
        "layout": {"type": "SingleColumnLayout", "children": [{
            "type": "Form", "name": "user_data", "children": [
                {"type": "TextInput", "required": True, "label": "First name",
                 "name": "first_name"},
                {"type": "CheckboxGroup", "name": "favourite_language",
                 "label": "Favourite Languages",
                 "data-source": [{"id": "javascript", "title": "Javascript"},
                                 {"id": "css", "title": "CSS"}]},
                {"type": "Footer", "label": "Submit data", "on-click-action": {
                    "name": "complete", "payload": {"name": "${form.first_name}",
                                                    "lang": "${form.favourite_language}"}}}]}]}}]}
    form = Form("user_data", [
        TextInput("First name", "first_name", required=True),
        CheckboxGroup("Favourite Languages", "favourite_language",
                      [Option("javascript", "Javascript"), {"id": "css", "title": "CSS"}]),
        Footer("Submit data", Complete({"name": ref.form("first_name"),
                                        "lang": ref.form("favourite_language")}))])
    flow = Flow(screens=[Screen("FORM_EXAMPLE", "Demo Screen", [form], terminal=True,
                                success=True, data={})])
    assert flow.to_dict() == expected
    assert flow.validate() == []


def test_docs_dynamic_data_and_endpoint():  # flowjson docs: endpoint powered example
    flow = Flow(
        data_api_version="3.0", routing_model={"MY_FIRST_SCREEN": []},
        screens=[Screen("MY_FIRST_SCREEN", "MY_FIRST_SCREEN", terminal=True, success=True,
                        data={"hello_world_text": data_field("string", "Hello World")},
                        children=[TextHeading(ref.data("hello_world_text")),
                                  Footer("Static footer label", DataExchange())])])
    d = flow.to_dict()
    assert list(d) == ["version", "data_api_version", "routing_model", "screens"]
    assert d["screens"][0]["data"] == {
        "hello_world_text": {"type": "string", "__example__": "Hello World"}}
    assert flow.validate() == []


def test_component_shapes():
    assert TextSubheading("s").to_dict() == {"type": "TextSubheading", "text": "s"}
    assert TextBody(["a"], markdown=True, font_weight="bold").to_dict() == {
        "type": "TextBody", "text": ["a"], "font-weight": "bold", "markdown": True}
    assert TextCaption("c", visible=False).to_dict()["visible"] is False
    assert RichText("# h").to_dict() == {"type": "RichText", "text": "# h"}
    assert TextInput("L", "n", input_type="phone", helper_text="h", min_chars=2).to_dict() == {
        "type": "TextInput", "label": "L", "name": "n", "input-type": "phone",
        "helper-text": "h", "min-chars": 2}
    assert TextArea("L", "n", max_length=10).to_dict()["max-length"] == 10
    assert Dropdown("L", "n", "${data.opts}").to_dict()["data-source"] == "${data.opts}"
    assert RadioButtonsGroup("L", "n", [Option("a", "A", description="d")]).to_dict()[
        "data-source"] == [{"id": "a", "title": "A", "description": "d"}]
    assert DatePicker("L", "n", min_date="2024-01-01", unavailable_dates=["2024-02-01"]).to_dict() \
        == {"type": "DatePicker", "label": "L", "name": "n", "min-date": "2024-01-01",
            "unavailable-dates": ["2024-02-01"]}
    assert CalendarPicker("c", label={"start-date": "a", "end-date": "b"}, mode="range",
                          include_days=["Mon"], min_days=3).to_dict() == {
        "type": "CalendarPicker", "name": "c", "label": {"start-date": "a", "end-date": "b"},
        "mode": "range", "include-days": ["Mon"], "min-days": 3}
    assert OptIn("L", "n", on_click_action=OpenUrl("https://x.test")).to_dict() == {
        "type": "OptIn", "label": "L", "name": "n",
        "on-click-action": {"name": "open_url", "url": "https://x.test"}}
    assert EmbeddedLink("t", Navigate("B")).to_dict()["on-click-action"] == {
        "name": "navigate", "next": {"type": "screen", "name": "B"}, "payload": {}}
    assert Image("b64", scale_type="cover", alt_text="x").to_dict() == {
        "type": "Image", "src": "b64", "scale-type": "cover", "alt-text": "x"}
    assert Footer("F", Complete(), left_caption="l", right_caption="r").to_dict() == {
        "type": "Footer", "label": "F", "on-click-action": {"name": "complete", "payload": {}},
        "left-caption": "l", "right-caption": "r"}
    assert Form("f", [], init_values={"a": "b"}).to_dict() == {
        "type": "Form", "name": "f", "children": [], "init-values": {"a": "b"}}
    assert UpdateData({"a": 1}).to_dict() == {"name": "update_data", "payload": {"a": 1}}
    assert Raw("NavigationList", {"name": "n"}).to_dict() == {
        "type": "NavigationList", "name": "n"}
    assert TextBody("x", extra={"foo-bar": 1}).to_dict()["foo-bar"] == 1


def test_if_switch_shape():  # components docs: If / Switch
    cond = If("${form.a} != ''", [TextBody("yes")], [TextBody("no")])
    assert cond.to_dict() == {"type": "If", "condition": "${form.a} != ''",
                              "then": [{"type": "TextBody", "text": "yes"}],
                              "else": [{"type": "TextBody", "text": "no"}]}
    sw = Switch("${form.a}", {"cat": [TextHeading("cat")]})
    assert sw.to_dict() == {"type": "Switch", "value": "${form.a}",
                            "cases": {"cat": [{"type": "TextHeading", "text": "cat"}]}}


def test_hello_world_flow_and_roundtrip(tmp_path):
    flow = hello()
    assert flow.assert_valid() is flow
    d = json.loads(flow.to_json())
    assert d == flow.to_dict()
    assert json.loads(flow.to_json(indent=2)) == d
    for form in (flow.to_dict(), flow.to_json(), flow.to_json().encode()):
        assert json.loads(normalize_flow_json(form)) == d
    p = tmp_path / "f.json"
    p.write_text(flow.to_json())
    assert json.loads(normalize_flow_json(p)) == d


def _two(**kw) -> Flow:
    return Flow(screens=[
        Screen("A", children=[TextInput("L", "n"), Footer("Go", Navigate("B"))]),
        Screen("B", terminal=True, children=[Footer("End", Complete())])], **kw)


def test_valid_two_screens():
    assert _two().validate() == []


def has(flow, text):
    return any(text in i for i in flow.validate())


def test_version_rule():
    assert not has(Flow([hello().screens[0]], version="7.3"), "version")
    for bad in ("7", "v7.3", "7.3.1", ""):
        assert has(Flow([hello().screens[0]], version=bad), "version")


def test_screen_rules():
    assert has(Flow([]), "at least one screen")
    s = hello().screens[0]
    assert has(Flow([s, s]), "duplicate screen id")
    assert has(Flow([Screen("SUCCESS", terminal=True, children=[Footer("x", Complete())])]),
               "reserved")
    assert has(Flow([Screen("A", children=[Footer("x", Complete())])]), "no terminal screen")
    assert has(Flow([Screen("A", terminal=True, children=[TextBody("x")])]), "must have a Footer")
    assert has(Flow([Screen("A", success=True, children=[Footer("x", Complete())])]), "success")
    assert has(Flow([Screen("A", terminal=True, data={"a": {"type": "string"}},
                            children=[Footer("x", Complete())])]), "__example__")
    many = [TextBody("x")] * 50 + [Footer("x", Complete())]
    assert has(Flow([Screen("A", terminal=True, children=many)]), "maximum")


def test_navigate_rules():
    f = Flow([Screen("A", children=[Footer("x", Navigate("NOPE"))]),
              Screen("B", terminal=True, children=[Footer("e", Complete())])])
    assert has(f, "unknown screen 'NOPE'")
    f = Flow([Screen("A", terminal=True, children=[Footer("x", Navigate("A"))])])
    assert has(f, "terminal screen")
    f = Flow([Screen("A", terminal=True, children=[Footer("x", Complete()),
                                                   EmbeddedLink("l", Navigate("ZZ"))])])
    assert has(f, "unknown screen 'ZZ'")


def test_routing_model_rules():
    assert not has(_two(routing_model={"A": ["B"], "B": []}), "routing_model")
    assert has(_two(routing_model={"A": ["C"]}), "unknown screen 'C'")
    assert has(_two(routing_model={"Z": []}), "unknown screen 'Z'")


def test_required_and_option_rules():
    def one(*children):
        return Flow([Screen("A", terminal=True, children=[*children, Footer("x", Complete())])])
    assert has(one(TextHeading("")), "missing required attribute 'text'")
    assert has(one(TextInput("", "n")), "'label'")
    assert has(one(Dropdown("L", "n", [])), "at least 1 option")
    assert has(one(Dropdown("L", "n", [Option("a", "A"), Option("a", "B")])), "duplicate option")
    assert has(one(RadioButtonsGroup("L", "n", [{"id": "a"}])), "'id' and 'title'")
    assert has(one(CheckboxGroup("L", "n", "oops")), "dynamic reference")
    assert not has(one(Dropdown("L", "n", [Option("a", "A"), Option("b", "B")])), "option")
    assert has(one(TextInput("L", "n", pattern="x")), "helper_text")
    assert not has(one(TextInput("L", "n", pattern="x", helper_text="h")), "helper_text")


def test_footer_caption_and_action_rules():
    def f(**kw):
        return Flow([Screen("A", terminal=True, children=[Footer("x", Complete(), **kw)])])
    assert has(f(center_caption="c", left_caption="l"), "center-caption")
    assert not f(left_caption="l", right_caption="r").validate()
    page = Flow([Screen("A", terminal=True, children=[
        DatePicker("d", "d", on_select_action=UpdateData({})), Footer("x", Complete())])])
    assert has(page, "not allowed")


def test_dynamic_reference_rules():
    def screen(data, *children):
        return Flow([Screen("A", terminal=True, data=data,
                            children=[*children, Footer("x", Complete())])])
    assert has(screen(None, TextBody(ref.data("x"))), "does not declare")
    assert not screen({"x": data_field("string", "v")}, TextBody(ref.data("x"))).validate()
    assert has(screen(None, TextBody(ref.form("nope"))), "named 'nope'")
    assert not screen(None, TextInput("L", "n"), TextBody(ref.form("n"))).validate()
    assert has(screen(None, TextBody(ref.screen("Q", "f"))), "unknown screen 'Q'")
    assert not screen(None, TextBody(ref.screen("A", "f"))).validate()
    ds = screen({"opts": data_field("array", [{"id": "1", "title": "t"}])},
                Dropdown("L", "n", ref.data("opts")))
    assert ds.validate() == []
    # nested in If / Switch
    nested = screen(None, If("true", [TextBody(ref.data("zz"))]))
    assert has(nested, "does not declare")


def test_assert_valid_raises_with_all_issues():
    with pytest.raises(ValueError) as e:
        Flow([]).assert_valid()
    assert "at least one screen" in str(e.value)
