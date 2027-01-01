"""Light/parchment high-contrast Grimoire QSS theme and element palette."""

from __future__ import annotations

ELEMENT_COLORS: dict[str, dict[str, str]] = {
    "Fire": {
        "primary": "#B83227",
        "dark": "#8F2219",
        "soft": "#FBEAE7",
        "border": "#D98279",
        "latin": "Ignis",
    },
    "Ice": {
        "primary": "#1B6B93",
        "dark": "#124C6A",
        "soft": "#E8F4FA",
        "border": "#7EB4CE",
        "latin": "Glacies",
    },
    "Lightning": {
        "primary": "#9A6B00",
        "dark": "#734F00",
        "soft": "#FCF4DC",
        "border": "#D4B15C",
        "latin": "Fulmen",
    },
    "Earth": {
        "primary": "#386B3B",
        "dark": "#264B28",
        "soft": "#EAF4EA",
        "border": "#88B58A",
        "latin": "Terra",
    },
    "Shadow": {
        "primary": "#512F73",
        "dark": "#3A2054",
        "soft": "#F1EAF8",
        "border": "#A589C4",
        "latin": "Umbra",
    },
}

DEFAULT_ELEMENT_STYLE = {
    "primary": "#5C432E",
    "dark": "#3E2C1E",
    "soft": "#EFE6D4",
    "border": "#C7B293",
    "latin": "Arcana",
}


def get_element_style(element: str) -> dict[str, str]:
    """Return color palette dictionary for the given element name."""
    return ELEMENT_COLORS.get(element, DEFAULT_ELEMENT_STYLE)


GRIMOIRE_QSS = """
QMainWindow, QWidget#CentralCanvas {
    background-color: #E7DCC6;
    color: #2B1D12;
    font-family: "Segoe UI", "Noto Sans", sans-serif;
}

/* Header & Filter Bar */
QLabel#AppTitle {
    color: #2B1D12;
    font-family: "Georgia", "Palatino Linotype", serif;
    font-size: 26px;
    font-weight: bold;
    letter-spacing: 2px;
}

QLabel#AppSubtitle {
    color: #5C432E;
    font-size: 12px;
    font-style: italic;
}

QLabel#VoiceStatusPill {
    padding: 5px 12px;
    border-radius: 12px;
    font-size: 11px;
    font-weight: bold;
    border: 1px solid #C4A97E;
    background-color: #FAF3E3;
    color: #4A3423;
}

QPushButton#FilterBtn {
    background-color: #F6EFE0;
    color: #3B2819;
    border: 1.5px solid #BFA47B;
    border-radius: 8px;
    padding: 7px 15px;
    font-size: 12px;
    font-weight: bold;
}

QPushButton#FilterBtn:hover {
    background-color: #EFE3CA;
    border-color: #8C6239;
}

QPushButton#FilterBtn:checked {
    background-color: #3D2718;
    color: #FAF4E6;
    border-color: #2B1D12;
}

/* Open Book Frame */
QFrame#BookCover {
    background-color: #7A5230;
    border: 3px solid #4A301A;
    border-radius: 16px;
    padding: 8px;
}

QFrame#BookInner {
    background-color: #D5C1A1;
    border-radius: 11px;
}

QFrame#LeftPage {
    background-color: #FBF6EA;
    border: 1px solid #CBB692;
    border-top-left-radius: 10px;
    border-bottom-left-radius: 10px;
    border-top-right-radius: 2px;
    border-bottom-right-radius: 2px;
}

QFrame#RightPage {
    background-color: #F8F1E1;
    border: 1px solid #CBB692;
    border-top-right-radius: 10px;
    border-bottom-right-radius: 10px;
    border-top-left-radius: 2px;
    border-bottom-left-radius: 2px;
}

QFrame#BookSpine {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 #C8B28E,
        stop:0.5 #8A6848,
        stop:1 #C8B28E
    );
    min-width: 10px;
    max-width: 10px;
}

/* Page Typography */
QLabel#PageKicker {
    color: #75583D;
    font-size: 11px;
    font-weight: bold;
    letter-spacing: 1.5px;
}

QLabel#SpellTitle {
    color: #23160D;
    font-family: "Georgia", "Palatino Linotype", serif;
    font-size: 30px;
    font-weight: bold;
}

QLabel#SectionLabel {
    color: #5C432E;
    font-size: 11px;
    font-weight: bold;
    letter-spacing: 1.2px;
}

QFrame#PronunciationBox {
    background-color: #F2E7CE;
    border: 2px solid #C59B43;
    border-radius: 12px;
}

QLabel#PronunciationText {
    color: #241509;
    font-family: "Georgia", "Palatino Linotype", serif;
    font-size: 27px;
    font-weight: bold;
}

QLabel#PronunciationHint {
    color: #6B4F35;
    font-size: 11px;
}

QLabel#TypeBadge {
    padding: 5px 12px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: bold;
    border: 1.5px solid #9E7B47;
    background-color: #EFE4CD;
    color: #2B1D12;
}

QProgressBar#PowerBar {
    border: 1.5px solid #A88C64;
    border-radius: 8px;
    background-color: #EAE0CA;
    text-align: center;
    color: #1F140B;
    font-size: 12px;
    font-weight: bold;
    min-height: 24px;
    max-height: 24px;
}

QFrame#LoreBox {
    background-color: #F3EAD6;
    border: 1px solid #CEB896;
    border-left: 4px solid #A67C2E;
    border-radius: 8px;
}

QLabel#LoreText {
    color: #2B1D12;
    font-family: "Georgia", "Palatino Linotype", serif;
    font-size: 15px;
    line-height: 1.45;
}

QLabel#DifficultyStars {
    color: #B57B00;
    font-size: 22px;
    font-weight: bold;
    letter-spacing: 3px;
}

QLabel#DifficultyValue {
    color: #5C432E;
    font-size: 13px;
    font-weight: bold;
}

/* Interactive Test Panel */
QFrame#TestPanel {
    background-color: #EFE6D1;
    border: 1.5px solid #C2A981;
    border-radius: 12px;
}

QLineEdit#SimulatedInput {
    background-color: #FFFDF8;
    color: #23160D;
    border: 1.5px solid #A88A5E;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
}

QLineEdit#SimulatedInput:focus {
    border: 2px solid #8A5A1A;
    background-color: #FFFFFF;
}

QPushButton#TestPronunciationBtn {
    background-color: #8F2D1E;
    color: #FFFBF2;
    border: 2px solid #631B10;
    border-radius: 9px;
    padding: 10px 18px;
    font-size: 14px;
    font-weight: bold;
}

QPushButton#TestPronunciationBtn:hover {
    background-color: #A83826;
}

QPushButton#TestPronunciationBtn:pressed {
    background-color: #702014;
}

QPushButton#TestPronunciationBtn:disabled {
    background-color: #B8A58E;
    border-color: #9A8873;
    color: #F4EDE0;
}

QPushButton#CheckTextBtn {
    background-color: #3D2718;
    color: #FAF4E6;
    border: 1.5px solid #24160C;
    border-radius: 8px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: bold;
}

QPushButton#CheckTextBtn:hover {
    background-color: #543722;
}

QFrame#ResultCard {
    background-color: #FAF5E8;
    border: 1.5px solid #C7B08A;
    border-radius: 9px;
}

QLabel#ResultMessage {
    color: #2B1D12;
    font-size: 12px;
    font-weight: 500;
}

QLabel#MetricValue {
    color: #23160D;
    font-size: 13px;
    font-weight: bold;
}

QLabel#NoticeBanner {
    color: #5E4323;
    font-size: 11px;
    background-color: #F8EED3;
    border: 1px dashed #C7A561;
    border-radius: 6px;
    padding: 6px 8px;
}

/* Navigation Footer */
QPushButton#NavBtn {
    background-color: #F6EFE0;
    color: #2B1D12;
    border: 2px solid #9E7C4F;
    border-radius: 9px;
    padding: 9px 20px;
    font-size: 13px;
    font-weight: bold;
    min-width: 150px;
}

QPushButton#NavBtn:hover {
    background-color: #EBDDBF;
    border-color: #6B4922;
}

QPushButton#NavBtn:disabled {
    background-color: #EDE6D8;
    color: #9E8D78;
    border-color: #CFC0A8;
}

QLabel#PageIndicator {
    color: #3D2718;
    font-family: "Georgia", "Palatino Linotype", serif;
    font-size: 14px;
    font-weight: bold;
}

/* Mode Switcher & Language Toggle */
QPushButton#ModeBtn {
    background-color: #F6EFE0;
    color: #3B2819;
    border: 1.5px solid #B59569;
    border-radius: 8px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: bold;
}

QPushButton#ModeBtn:hover {
    background-color: #EFE1C3;
    border-color: #7D562C;
}

QPushButton#ModeBtn:checked {
    background-color: #8F2D1E;
    color: #FFFBF2;
    border-color: #631B10;
}

QPushButton#LangToggleBtn {
    background-color: #3D2718;
    color: #FAF4E6;
    border: 1.5px solid #23150B;
    border-radius: 8px;
    padding: 7px 13px;
    font-size: 12px;
    font-weight: bold;
    letter-spacing: 0.8px;
    min-width: 78px;
}

QPushButton#LangToggleBtn:hover {
    background-color: #563823;
}

/* Arena Mode */
QFrame#ArenaFrame {
    background-color: #261A12;
    border: 3px solid #6E4A2C;
    border-radius: 14px;
    padding: 6px;
}

QLabel#ArenaVideo {
    background-color: #141117;
    border-radius: 9px;
    color: #E8DEC8;
    font-size: 14px;
    font-weight: bold;
}

QFrame#ArenaControlPanel {
    background-color: #F6EFE0;
    border: 2px solid #BFA47B;
    border-radius: 12px;
}

QFrame#ArenaHudCard {
    background-color: #FBF6EA;
    border: 1.5px solid #C5AD86;
    border-radius: 9px;
}

QLabel#ArenaHudValue {
    color: #23160D;
    font-family: "Georgia", "Palatino Linotype", serif;
    font-size: 16px;
    font-weight: bold;
}

QPushButton#QuickFxBtn {
    background-color: #FBF6EA;
    color: #2B1D12;
    border: 1.5px solid #BFA47B;
    border-radius: 7px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: bold;
}

QPushButton#QuickFxBtn:hover {
    background-color: #EFE2C6;
}

/* Phase 3: Duel Mode & Vocal CNN */
QFrame#DuelBar {
    background-color: #F6EFE0;
    border: 2px solid #B59569;
    border-radius: 10px;
}

QProgressBar#P1HpBar {
    border: 1.5px solid #1C4F82;
    border-radius: 7px;
    background-color: #E3ECF5;
    text-align: center;
    color: #0E2A47;
    font-size: 11px;
    font-weight: bold;
    min-height: 20px;
    max-height: 20px;
}
QProgressBar#P1HpBar::chunk {
    background-color: #2166AC;
    border-radius: 5px;
}

QProgressBar#P2HpBar {
    border: 1.5px solid #8F2219;
    border-radius: 7px;
    background-color: #F7E4E2;
    text-align: center;
    color: #4D110C;
    font-size: 11px;
    font-weight: bold;
    min-height: 20px;
    max-height: 20px;
}
QProgressBar#P2HpBar::chunk {
    background-color: #C0392B;
    border-radius: 5px;
}

QProgressBar#VocalBar {
    border: 1.5px solid #9E7C4F;
    border-radius: 6px;
    background-color: #EAE0CA;
    text-align: center;
    color: #1F140B;
    font-size: 11px;
    font-weight: bold;
    min-height: 18px;
    max-height: 18px;
}

QLabel#FinishBanner {
    background-color: #B57B00;
    color: #FFFFFF;
    border: 2px solid #754E00;
    border-radius: 8px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: bold;
    letter-spacing: 0.6px;
}

QLabel#TurnBadge {
    background-color: #3D2718;
    color: #FAF4E6;
    border-radius: 7px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: bold;
}

QPlainTextEdit#CombatLog {
    background-color: #FBF6EA;
    color: #2B1D12;
    border: 1.5px solid #C5AD86;
    border-radius: 8px;
    font-size: 11px;
    font-family: "Consolas", "Segoe UI", monospace;
    padding: 4px;
}

/* Phase 4: Turn Timer, Class Selectors, History Dialog */
QProgressBar#TurnTimerBar {
    border: 1.5px solid #9E7C4F;
    border-radius: 6px;
    background-color: #EAE0CA;
    text-align: center;
    color: #1F140B;
    font-size: 11px;
    font-weight: bold;
    min-height: 16px;
    max-height: 16px;
}
QProgressBar#TurnTimerBar::chunk {
    background-color: #B57B00;
    border-radius: 4px;
}

QComboBox#ClassCombo {
    background-color: #FFFDF8;
    color: #23160D;
    border: 1.5px solid #A88A5E;
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: bold;
    min-width: 155px;
}
QComboBox#ClassCombo:focus {
    border: 2px solid #8A5A1A;
}

QDialog#HistoryDialog {
    background-color: #E7DCC6;
    color: #2B1D12;
}

QTableWidget#HistoryTable {
    background-color: #FBF6EA;
    color: #23160D;
    gridline-color: #D5C1A1;
    border: 1.5px solid #B59569;
    border-radius: 8px;
    font-size: 12px;
}
QHeaderView::section {
    background-color: #3D2718;
    color: #FAF4E6;
    padding: 6px;
    border: 1px solid #23150B;
    font-weight: bold;
    font-size: 11px;
}
"""
