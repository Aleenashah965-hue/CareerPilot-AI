"""A tiny stand-in for the `streamlit` and `altair` packages so the view code can be exercised without a browser.

It records messages, lets a test pre-fill widget values (`inputs`) and press buttons (`clicks`), and turns
st.rerun / st.stop / st.switch_page into exceptions so tests can assert on them. It checks OUR logic
(no NameError, correct workflow calls, correct redirects) - it does not render anything.
"""
import sys
import types


class Stop(Exception):
    pass


class Rerun(Exception):
    pass


class Switch(Exception):
    def __init__(self, page):
        super().__init__(page)
        self.page = page


class State(dict):
    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError as exc:
            raise AttributeError(name) from exc

    def __setattr__(self, name, value):
        self[name] = value


class Anything:
    """Absorbs any attribute access / call (used for altair)."""
    def __getattr__(self, name):
        return Anything()

    def __call__(self, *args, **kwargs):
        return Anything()


class Ctx:
    """Context manager that forwards widget calls (columns, containers, popovers...) to the fake module."""
    def __init__(self, st):
        self._st = st

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def __getattr__(self, name):
        return getattr(self._st, name)


class UploadedFile:
    def __init__(self, name, data):
        self.name, self._data = name, data

    def getvalue(self):
        return self._data


class Page:
    def __init__(self, func, title=None, icon=None, url_path=None, default=False):
        self.func, self.title, self.url_path, self.default = func, title, url_path, default


class Navigation:
    def __init__(self, sections):
        self.pages = [p for pages in (sections.values() if isinstance(sections, dict) else [sections]) for p in pages]

    def run(self):
        page = next((p for p in self.pages if p.default), self.pages[0])
        page.func()


class FakeStreamlit(types.ModuleType):
    def __init__(self):
        super().__init__("streamlit")
        self.reset()

    def reset(self):
        self.session_state = State()
        self.messages = []          # (kind, text)
        self.inputs = {}            # widget label -> value returned by the widget
        self.clicks = set()         # button labels (or keys) that are "pressed"
        self.sidebar = Ctx(self)

    # --- messages
    def _msg(kind):
        def fn(self, text="", *a, **k):
            self.messages.append((kind, str(text)))
            return Ctx(self)
        return fn
    success, error, warning, info = _msg("success"), _msg("error"), _msg("warning"), _msg("info")

    def texts(self, kind=None):
        return [t for k, t in self.messages if kind in (None, k)]

    # --- plain output (absorbed)
    def _noop(self, *a, **k):
        return Ctx(self)
    markdown = write = caption = subheader = title = header = code = divider = toast = altair_chart = metric = \
        progress = set_page_config = text = _noop

    # --- layout
    def columns(self, spec, **k):
        return [Ctx(self) for _ in range(spec if isinstance(spec, int) else len(spec))]

    def tabs(self, labels):
        return [Ctx(self) for _ in labels]

    def container(self, *a, **k):
        return Ctx(self)
    expander = popover = form = spinner = container

    # --- widgets
    def button(self, label, key=None, disabled=False, **k):
        return (not disabled) and (label in self.clicks or (key is not None and key in self.clicks))
    form_submit_button = button

    def _value(self, label, key, default):
        if label in self.inputs:
            value = self.inputs[label]
        elif key is not None and key in self.session_state:
            value = self.session_state[key]
        else:
            value = default
        if key is not None:
            self.session_state[key] = value
        return value

    def text_input(self, label, value="", key=None, **k):
        return self._value(label, key, value)
    text_area = text_input

    def number_input(self, label, min_value=None, max_value=None, value=0, key=None, **k):
        return self._value(label, key, value)

    def checkbox(self, label, value=False, key=None, **k):
        return self._value(label, key, value)

    def selectbox(self, label, options, index=0, format_func=str, key=None, **k):
        options = list(options)
        default = options[index] if options else None
        return self._value(label, key, default)
    radio = selectbox

    def file_uploader(self, label, **k):
        return self.inputs.get(label)

    # --- control flow
    def rerun(self):
        raise Rerun()

    def stop(self):
        raise Stop()

    def switch_page(self, page):
        raise Switch(page)

    # --- app plumbing
    def cache_resource(self, func=None, **k):
        return func if func else (lambda f: f)

    Page = staticmethod(Page)

    def navigation(self, sections, **k):
        return Navigation(sections)


def install():
    """Put the fakes into sys.modules; returns a function that restores the previous state."""
    saved = {name: sys.modules.get(name) for name in ("streamlit", "altair")}
    purge = [m for m in sys.modules if m == "app" or m.startswith(("views", "core.ui"))]
    saved_mods = {m: sys.modules.pop(m) for m in purge}
    fake = FakeStreamlit()
    sys.modules["streamlit"] = fake
    sys.modules["altair"] = Anything()

    def restore():
        for name, mod in saved.items():
            if mod is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = mod
        for m in [m for m in sys.modules if m == "app" or m.startswith(("views", "core.ui"))]:
            sys.modules.pop(m)
        sys.modules.update(saved_mods)
    return fake, restore
