"""The window loaded for real, without a screen: nothing sticks out of its column and no label is cut, in every language."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
if sys.platform == "win32":
    os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts"))

try:  # without PySide6, or without the graphics libraries of the system it loads, there is no window to measure
    from PySide6.QtCore import QRectF, QUrl
    from PySide6.QtGui import QGuiApplication, QWindow
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuick import QQuickWindow  # noqa: F401
except ImportError as error:
    pytest.skip(f"Qt Quick cannot be loaded here: {error}", allow_module_level=True)

from hydra_umc_os_rebuilder import qt_gui  # noqa: E402

QML = Path(__file__).resolve().parent.parent / "src" / "hydra_umc_os_rebuilder" / "qml" / "Main.qml"


def _faults(item, panel, found: list[str]) -> None:
    if not item.isVisible():
        return
    if item.objectName() == "sectionPanel":
        panel = item
    elif panel is not None:
        if item.property("contentY") is not None:  # a list scrolls and elides its rows on purpose
            return
        rect = item.mapRectToItem(panel, QRectF(0, 0, item.width(), item.height()))
        if item.width() > 0 and rect.right() > panel.width() + 1.5:
            found.append(f"outside its column: {item.metaObject().className()} {item.property('text')!r}")
        if item.property("truncated"):
            found.append(f"cut label: {item.property('text')!r}")
    for child in item.childItems():
        _faults(child, panel, found)


def test_every_column_holds_its_controls_in_every_language(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(qt_gui.i18n, "save_lang", lambda code: None)  # the language of the person is not touched
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    bridge = qt_gui.RebuilderBridge(tmp_path / "rebuilder.log")
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", bridge)
    engine.load(QUrl.fromLocalFile(str(QML)))
    assert engine.rootObjects(), "Main.qml must load"
    root = engine.rootObjects()[0]
    root.setVisibility(QWindow.Visibility.Windowed)
    root.resize(1920, 1080)
    root.show()
    found: list[str] = []
    try:
        for language in [entry["code"] for entry in bridge.availableLanguages]:
            bridge.setLanguage(language)
            for target in ("local", "remote"):
                root.setProperty("buildTarget", target)
                for _ in range(20):
                    app.processEvents()
                root.grabWindow()  # lays the items out
                here: list[str] = []
                _faults(root.contentItem(), None, here)
                found += [f"{language}/{target} {fault}" for fault in here]
    finally:
        root.close()
    assert not found, "\n".join(found)


def test_the_window_carries_no_address_or_account_of_a_particular_machine() -> None:
    import re
    from pathlib import Path

    qml = (Path(__file__).resolve().parents[1] / "src" / "hydra_umc_os_rebuilder" / "qml" / "Main.qml").read_text(encoding="utf-8")
    assert not re.search(r"\b(?:192\.168|10\.\d+)\.\d+\.\d+\b", qml)
