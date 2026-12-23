"""Typed builder + local validator for WhatsApp Flow JSON.

Build a Flow in Python, then hand ``flow.to_dict()`` / ``flow.to_json()`` to
``wa.create_flow(...)`` / ``wa.update_flow_json(...)``::

    from whatsapp.flow_builder import Flow, Screen, TextHeading, Footer, Complete

    flow = Flow(screens=[Screen("HELLO", title="Hello", terminal=True, success=True,
                children=[TextHeading("Hi!"), Footer("Done", Complete())])])
    flow.assert_valid()

Output key names follow Meta's Flow JSON exactly (``on-click-action``, ``data-source``...);
snake_case attributes are mapped to hyphenated keys. ``None`` values are omitted. Every
component takes an ``extra`` dict merged into its output for attributes this module does not model.

REFERENCE: https://developers.facebook.com/docs/whatsapp/flows/reference/flowjson
           https://developers.facebook.com/docs/whatsapp/flows/reference/components
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, field, fields
from typing import Any, ClassVar

__all__ = [
    "DEFAULT_VERSION", "Flow", "Screen", "Form", "Option", "ref", "data_field",
    "Action", "Navigate", "Complete", "DataExchange", "UpdateData", "OpenUrl",
    "Component", "TextHeading", "TextSubheading", "TextBody", "TextCaption", "RichText",
    "TextInput", "TextArea", "Dropdown", "RadioButtonsGroup", "CheckboxGroup", "DatePicker",
    "CalendarPicker", "OptIn", "EmbeddedLink", "Image", "Footer", "If", "Switch", "Raw",
]

# Flows reference "Currently Supported Versions": 7.3 is listed as recommended for publishing.
DEFAULT_VERSION = "7.3"

_VERSION_RE = re.compile(r"^\d+\.\d+$")
_REF_RE = re.compile(r"\$\{(data|form|screen)\.([^}]+)\}")
_FULL_REF_RE = re.compile(r"^\$\{[^}]+\}$")
MAX_COMPONENTS_PER_SCREEN = 50  # components reference: "maximum number of components per screen is 50"


def _ser(value: Any) -> Any:
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, (list, tuple)):
        return [_ser(v) for v in value]
    if isinstance(value, dict):
        return {k: _ser(v) for k, v in value.items()}
    return value


def _key(name: str) -> str:
    return name.rstrip("_").replace("_", "-")


class ref:
    """Dynamic data references (flowjson reference, "dynamic properties")."""

    @staticmethod
    def data(name: str) -> str:
        return "${data." + name + "}"

    @staticmethod
    def form(field_name: str) -> str:
        return "${form." + field_name + "}"

    @staticmethod
    def screen(screen_id: str, field_name: str, *, storage: str = "form") -> str:
        """Global reference ``${screen.<id>.(form|data).<field>}`` (Flow JSON 4.0+)."""
        if storage not in ("form", "data"):
            raise ValueError("storage must be 'form' or 'data'")
        return "${screen." + f"{screen_id}.{storage}.{field_name}" + "}"


def data_field(type_: str, example: Any, **schema: Any) -> dict[str, Any]:
    """A screen ``data`` entry (JSON Schema + the mandatory ``__example__``)."""
    return {"type": type_, **schema, "__example__": example}


# ----------------------------------------------------------------------------- actions


@dataclass
class Action:
    name: ClassVar[str]

    def _body(self) -> dict[str, Any]:
        return {}

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, **self._body()}


@dataclass
class Navigate(Action):
    next_screen: str
    payload: dict[str, Any] | None = None
    name: ClassVar[str] = "navigate"

    def _body(self) -> dict[str, Any]:
        return {"next": {"type": "screen", "name": self.next_screen},
                "payload": _ser(self.payload or {})}


@dataclass
class Complete(Action):
    payload: dict[str, Any] | None = None
    name: ClassVar[str] = "complete"

    def _body(self) -> dict[str, Any]:
        return {"payload": _ser(self.payload or {})}


@dataclass
class DataExchange(Action):
    payload: dict[str, Any] | None = None
    name: ClassVar[str] = "data_exchange"

    def _body(self) -> dict[str, Any]:
        return {"payload": _ser(self.payload or {})}


@dataclass
class UpdateData(Action):
    """Flow JSON 6.0+."""

    payload: dict[str, Any]
    name: ClassVar[str] = "update_data"

    def _body(self) -> dict[str, Any]:
        return {"payload": _ser(self.payload)}


@dataclass
class OpenUrl(Action):
    """Flow JSON 6.0+. Accepts only ``url`` (no payload)."""

    url: str
    name: ClassVar[str] = "open_url"

    def _body(self) -> dict[str, Any]:
        return {"url": self.url}


# --------------------------------------------------------------------------- components


@dataclass
class Option:
    """One ``data-source`` item of Dropdown / RadioButtonsGroup / CheckboxGroup."""

    id: str
    title: str
    description: str | None = None
    metadata: str | None = None
    enabled: bool | None = None
    image: str | None = None
    alt_text: str | None = None
    color: str | None = None
    on_select_action: Action | None = None
    on_unselect_action: Action | None = None

    def to_dict(self) -> dict[str, Any]:
        return {_key(f.name): _ser(getattr(self, f.name)) for f in fields(self)
                if getattr(self, f.name) is not None}


@dataclass
class Component:
    """Base class: every dataclass field except ``extra`` becomes a hyphenated JSON key."""

    type: ClassVar[str]
    _REQUIRED: ClassVar[tuple[str, ...]] = ()
    extra: dict[str, Any] = field(default_factory=dict, kw_only=True)

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"type": self.type}
        for f in fields(self):
            if f.name == "extra":
                continue
            value = getattr(self, f.name)
            if value is not None:
                out[_key(f.name)] = _ser(value)
        out.update(_ser(self.extra))
        return out


@dataclass
class TextHeading(Component):
    text: str
    visible: bool | str | None = None
    type: ClassVar[str] = "TextHeading"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("text",)


@dataclass
class TextSubheading(Component):
    text: str
    visible: bool | str | None = None
    type: ClassVar[str] = "TextSubheading"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("text",)


@dataclass
class TextBody(Component):
    text: str | list[str]
    font_weight: str | None = None  # bold | italic | bold_italic | normal
    strikethrough: bool | str | None = None
    visible: bool | str | None = None
    markdown: bool | None = None  # Flow JSON 5.1+
    type: ClassVar[str] = "TextBody"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("text",)


@dataclass
class TextCaption(Component):
    text: str | list[str]
    visible: bool | str | None = None
    markdown: bool | None = None  # Flow JSON 5.1+
    type: ClassVar[str] = "TextCaption"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("text",)


@dataclass
class RichText(Component):
    """Flow JSON 5.1+. ``text`` is markdown (string or list of lines)."""

    text: str | list[str]
    visible: bool | str | None = None
    type: ClassVar[str] = "RichText"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("text",)


@dataclass
class TextInput(Component):
    label: str
    name: str
    input_type: str | None = None  # text|number|email|password|passcode|phone
    pattern: str | None = None  # 6.2+; helper_text mandatory with it
    required: bool | str | None = None
    min_chars: int | str | None = None
    max_chars: int | str | None = None
    helper_text: str | None = None
    init_value: str | None = None  # outside Form only
    error_message: str | None = None
    visible: bool | str | None = None
    enabled: bool | str | None = None
    type: ClassVar[str] = "TextInput"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("label", "name")


@dataclass
class TextArea(Component):
    label: str
    name: str
    required: bool | str | None = None
    max_length: int | str | None = None
    helper_text: str | None = None
    init_value: str | None = None
    error_message: str | None = None
    visible: bool | str | None = None
    enabled: bool | str | None = None
    type: ClassVar[str] = "TextArea"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("label", "name")


@dataclass
class Dropdown(Component):
    label: str
    name: str
    data_source: list[Option | dict[str, Any]] | str
    required: bool | str | None = None
    enabled: bool | str | None = None
    visible: bool | str | None = None
    init_value: str | None = None
    error_message: str | None = None
    on_select_action: Action | None = None
    type: ClassVar[str] = "Dropdown"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("label", "name", "data_source")


@dataclass
class RadioButtonsGroup(Component):
    label: str
    name: str
    data_source: list[Option | dict[str, Any]] | str
    description: str | None = None
    required: bool | str | None = None
    enabled: bool | str | None = None
    visible: bool | str | None = None
    media_size: str | None = None  # 5.0+: regular | large
    init_value: str | None = None
    error_message: str | None = None
    on_select_action: Action | None = None
    type: ClassVar[str] = "RadioButtonsGroup"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("label", "name", "data_source")


@dataclass
class CheckboxGroup(Component):
    label: str
    name: str
    data_source: list[Option | dict[str, Any]] | str
    description: str | None = None
    min_selected_items: int | str | None = None
    max_selected_items: int | str | None = None
    required: bool | str | None = None
    enabled: bool | str | None = None
    visible: bool | str | None = None
    media_size: str | None = None
    init_value: list[str] | str | None = None
    error_message: str | None = None
    on_select_action: Action | None = None
    type: ClassVar[str] = "CheckboxGroup"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("label", "name", "data_source")


@dataclass
class DatePicker(Component):
    label: str
    name: str
    min_date: str | None = None
    max_date: str | None = None
    unavailable_dates: list[str] | str | None = None
    required: bool | str | None = None
    visible: bool | str | None = None
    helper_text: str | None = None
    enabled: bool | str | None = None
    init_value: str | None = None
    error_message: str | None = None
    on_select_action: Action | None = None  # only data_exchange
    type: ClassVar[str] = "DatePicker"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("label", "name")


@dataclass
class CalendarPicker(Component):
    """``label`` / ``helper_text`` / ``required`` / ``init_value`` are dicts with
    ``start-date`` / ``end-date`` in ``mode="range"`` (see the docs' range example)."""

    name: str
    label: str | dict[str, str] | None = None
    title: str | None = None
    description: str | None = None
    helper_text: str | dict[str, str] | None = None
    required: bool | dict[str, bool] | str | None = None
    mode: str | None = None  # single | range
    min_date: str | None = None
    max_date: str | None = None
    unavailable_dates: list[str] | str | None = None
    include_days: list[str] | str | None = None
    min_days: int | None = None
    max_days: int | None = None
    init_value: str | dict[str, str] | None = None
    error_message: str | dict[str, str] | None = None
    visible: bool | str | None = None
    enabled: bool | str | None = None
    on_select_action: Action | None = None
    type: ClassVar[str] = "CalendarPicker"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("name",)


@dataclass
class OptIn(Component):
    label: str
    name: str
    required: bool | str | None = None
    init_value: bool | str | None = None
    visible: bool | str | None = None
    on_click_action: Action | None = None  # "Read more": data_exchange | navigate | open_url
    type: ClassVar[str] = "OptIn"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("label", "name")


@dataclass
class EmbeddedLink(Component):
    text: str
    on_click_action: Action
    visible: bool | str | None = None
    type: ClassVar[str] = "EmbeddedLink"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("text", "on_click_action")


@dataclass
class Image(Component):
    src: str  # base64 image or ${data.x}
    width: int | str | None = None
    height: int | str | None = None
    scale_type: str | None = None  # cover | contain
    aspect_ratio: int | float | str | None = None
    alt_text: str | None = None
    type: ClassVar[str] = "Image"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("src",)


@dataclass
class Footer(Component):
    label: str
    on_click_action: Action
    left_caption: str | None = None
    center_caption: str | None = None
    right_caption: str | None = None
    enabled: bool | str | None = None
    type: ClassVar[str] = "Footer"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("label", "on_click_action")


@dataclass
class Form(Component):
    name: str
    children: list[Component] = field(default_factory=list)
    init_values: dict[str, Any] | str | None = None
    error_messages: dict[str, Any] | str | None = None
    type: ClassVar[str] = "Form"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("name",)


@dataclass
class If(Component):
    """Conditional rendering (Flow JSON 4.0+)."""

    condition: str
    then: list[Component]
    else_: list[Component] | None = None
    type: ClassVar[str] = "If"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("condition", "then")


@dataclass
class Switch(Component):
    """Conditional rendering (Flow JSON 4.0+)."""

    value: str
    cases: dict[str, list[Component]]
    type: ClassVar[str] = "Switch"
    _REQUIRED: ClassVar[tuple[str, ...]] = ("value", "cases")


@dataclass
class Raw(Component):
    """Escape hatch for components not modelled here (NavigationList, ChipsSelector,
    ImageCarousel, media upload...): emits ``{"type": component_type, **props}``."""

    component_type: str
    props: dict[str, Any] = field(default_factory=dict)

    @property
    def type(self) -> str:  # type: ignore[override]
        return self.component_type

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.component_type, **_ser(self.props), **_ser(self.extra)}


# ----------------------------------------------------------------------- screen and flow


@dataclass
class Screen:
    id: str
    title: str | None = None
    children: list[Component] = field(default_factory=list)
    terminal: bool = False
    success: bool | None = None
    data: dict[str, Any] | None = None
    refresh_on_back: bool | None = None
    sensitive: list[str] | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"id": self.id}
        if self.title is not None:
            out["title"] = self.title
        if self.terminal:
            out["terminal"] = True
        for key in ("success", "refresh_on_back", "sensitive", "data"):
            value = getattr(self, key)
            if value is not None:
                out[key] = _ser(value)
        out["layout"] = {"type": "SingleColumnLayout", "children": _ser(self.children)}
        out.update(_ser(self.extra))
        return out


@dataclass
class Flow:
    screens: list[Screen] = field(default_factory=list)
    version: str = DEFAULT_VERSION
    data_api_version: str | None = None
    routing_model: dict[str, list[str]] | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"version": self.version}
        if self.data_api_version is not None:
            out["data_api_version"] = self.data_api_version
        if self.routing_model is not None:
            out["routing_model"] = {k: list(v) for k, v in self.routing_model.items()}
        out["screens"] = [s.to_dict() for s in self.screens]
        return out

    def to_json(self, indent: int | None = None) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    def validate(self) -> list[str]:
        """Local checks (each traceable to the Flow JSON / Components reference).
        Returns the issues found; empty list = nothing detected. Not a substitute for Meta's
        server-side validation (see ``validation_errors`` on the created flow)."""
        return _validate(self)

    def assert_valid(self) -> Flow:
        issues = self.validate()
        if issues:
            raise ValueError("invalid Flow:\n- " + "\n- ".join(issues))
        return self


# -------------------------------------------------------------------------- validation


def _children(comp: Component) -> Iterator[Component]:
    if isinstance(comp, Form):
        yield from comp.children
    elif isinstance(comp, If):
        yield from comp.then
        yield from comp.else_ or []
    elif isinstance(comp, Switch):
        for branch in comp.cases.values():
            yield from branch


def _walk(comps: list[Component]) -> Iterator[Component]:
    for c in comps:
        yield c
        yield from _walk(list(_children(c)))


def _actions(comp: Component) -> Iterator[tuple[str, Action]]:
    for f in fields(comp):
        value = getattr(comp, f.name)
        if isinstance(value, Action):
            yield f.name, value
        elif f.name == "data_source" and isinstance(value, list):
            for opt in value:
                if isinstance(opt, Option):
                    for a in (opt.on_select_action, opt.on_unselect_action):
                        if a is not None:
                            yield f.name, a


# components reference: allowed actions per component
_ALLOWED_ACTIONS: dict[str, set[str]] = {
    "OptIn": {"data_exchange", "navigate", "open_url"},
    "EmbeddedLink": {"data_exchange", "navigate", "open_url"},
    "DatePicker": {"data_exchange"},
    "CheckboxGroup": {"data_exchange", "update_data"},
}


def _validate(flow: Flow) -> list[str]:
    issues: list[str] = []
    if not isinstance(flow.version, str) or not _VERSION_RE.match(flow.version):
        issues.append(f"version {flow.version!r} must look like '7.3'")
    if not flow.screens:
        issues.append("a Flow needs at least one screen")  # flowjson: required `screens`
    ids = [s.id for s in flow.screens]
    seen: set[str] = set()
    for sid in ids:
        if sid in seen:
            issues.append(f"duplicate screen id {sid!r}")  # flowjson: id is a unique identifier
        seen.add(sid)
    if "SUCCESS" in seen:
        issues.append("'SUCCESS' is a reserved keyword and cannot be a screen id")  # flowjson
    if flow.screens and not any(s.terminal for s in flow.screens):
        issues.append("no terminal screen: a Flow needs at least one terminal=True screen")
    if flow.routing_model is not None:  # flowjson: routing model maps screen ids to screen ids
        for src, targets in flow.routing_model.items():
            if src not in seen:
                issues.append(f"routing_model references unknown screen {src!r}")
            for t in targets:
                if t not in seen:
                    issues.append(f"routing_model {src!r} -> unknown screen {t!r}")
    for screen in flow.screens:
        issues.extend(_validate_screen(screen, seen))
    return issues


def _validate_screen(screen: Screen, screen_ids: set[str]) -> list[str]:
    where = f"screen {screen.id!r}"
    out: list[str] = []
    comps = list(_walk(screen.children))
    if len(comps) > MAX_COMPONENTS_PER_SCREEN:
        out.append(f"{where}: {len(comps)} components, maximum is {MAX_COMPONENTS_PER_SCREEN}")
    if screen.success is not None and not screen.terminal:
        out.append(f"{where}: 'success' is only applicable on terminal screens")  # flowjson
    if screen.terminal and not any(isinstance(c, Footer) for c in comps):
        out.append(f"{where}: terminal screens must have a Footer")  # flowjson: mandatory
    for key, schema in (screen.data or {}).items():  # flowjson: __example__ is mandatory
        if isinstance(schema, dict) and "__example__" not in schema:
            out.append(f"{where}: data field {key!r} is missing '__example__'")
    declared = set(screen.data or {})
    form_names = {c.name for c in comps if hasattr(c, "name") and isinstance(c.name, str)}
    for comp in comps:
        out.extend(_validate_component(comp, where, screen, screen_ids))
        blob = json.dumps(comp.to_dict(), ensure_ascii=False)
        for kind, rest in _REF_RE.findall(blob):
            first = rest.split(".")[0]
            if kind == "data" and first not in declared:
                out.append(f"{where}: {comp.type} uses ${{data.{first}}} but the screen's "
                           "`data` does not declare it")
            elif kind == "form" and first not in form_names:
                out.append(f"{where}: {comp.type} uses ${{form.{first}}} but no component "
                           f"on this screen is named {first!r}")
            elif kind == "screen" and first not in screen_ids:
                out.append(f"{where}: {comp.type} references unknown screen {first!r}")
    return out


def _validate_component(
    comp: Component, where: str, screen: Screen, screen_ids: set[str]
) -> list[str]:
    out: list[str] = []
    label = f"{where}: {comp.type}"
    for attr in comp._REQUIRED:
        value = getattr(comp, attr, None)
        if value is None or value == "" or value == [] or value == {}:
            if isinstance(comp, (Form, If, Switch)) and attr in ("children", "then"):
                continue
            out.append(f"{label}: missing required attribute {attr!r}")
    for attr, action in _actions(comp):
        allowed = _ALLOWED_ACTIONS.get(comp.type)
        if allowed is not None and action.name not in allowed:
            out.append(f"{label}: action {action.name!r} not allowed on {attr!r}")
        if isinstance(action, Navigate):
            if not action.next_screen:
                out.append(f"{label}: navigate needs a next screen")
            elif action.next_screen not in screen_ids:
                out.append(f"{label}: navigate to unknown screen {action.next_screen!r}")
            if screen.terminal and isinstance(comp, Footer):
                out.append(f"{label}: navigate on the Footer of a terminal screen prevents the "
                           "Flow from terminating")  # actions reference
    if isinstance(comp, Footer):
        c = (comp.left_caption, comp.center_caption, comp.right_caption)
        if comp.center_caption is not None and (c[0] is not None or c[2] is not None):
            out.append(f"{label}: center-caption cannot be combined with left/right captions")
    if isinstance(comp, TextInput) and comp.pattern is not None and not comp.helper_text:
        out.append(f"{label}: helper_text is mandatory when pattern is set")  # components 6.2
    ds = getattr(comp, "data_source", None)
    if isinstance(ds, str):
        if not _FULL_REF_RE.match(ds):
            out.append(f"{label}: data_source string must be a dynamic reference like '${{data.x}}'")
    elif isinstance(ds, list):
        opt_ids: list[Any] = []
        for opt in ds:
            d = opt.to_dict() if isinstance(opt, Option) else opt
            if not isinstance(d, dict) or not d.get("id") or not d.get("title"):
                out.append(f"{label}: every option needs 'id' and 'title'")
            else:
                opt_ids.append(d["id"])
        dup = sorted({i for i in opt_ids if opt_ids.count(i) > 1}, key=str)
        if dup:
            out.append(f"{label}: duplicate option ids {dup}")
        if not ds:
            out.append(f"{label}: data_source needs at least 1 option")  # components: min 1
    return out
