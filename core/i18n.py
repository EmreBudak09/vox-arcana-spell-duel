"""Bilingual localization module (English / Turkish) for Vox Arcana."""

from __future__ import annotations

from typing import Any

SUPPORTED_LANGUAGES = ("en", "tr")

ELEMENT_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "All": "All",
        "Fire": "Fire",
        "Ice": "Ice",
        "Lightning": "Lightning",
        "Earth": "Earth",
        "Shadow": "Shadow",
    },
    "tr": {
        "All": "Tümü",
        "Fire": "Ateş",
        "Ice": "Buz",
        "Lightning": "Yıldırım",
        "Earth": "Toprak",
        "Shadow": "Gölge",
    },
}

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        # Window & Header
        "window_title": "Vox Arcana — Spellcasting Duel (Phase 2)",
        "app_title": "VOX ARCANA  ·  THE GRIMOIRE",
        "app_title_arena": "VOX ARCANA  ·  ARENA",
        "app_subtitle": "Offline Voice-Activated Spellcasting Duel — Phase 2: Grimoire & Live AR Arena",
        "mode_grimoire": "📖  Grimoire",
        "mode_arena": "🎥  Arena (Live AR)",
        "lang_toggle_tooltip": "Switch language between English and Turkish",
        # Voice status
        "voice_ready_pill": "● Offline Mic Ready (Vosk)",
        "voice_demo_pill": "● Demo Text Mode (No Vosk Model)",
        "voice_ready_detail": "Offline Mic Ready (Vosk: {name})",
        "voice_missing_sounddevice": (
            "Demo Text Mode: 'sounddevice' is not installed. "
            "Run 'pip install sounddevice' to enable microphone capture."
        ),
        "voice_missing_vosk": (
            "Demo Text Mode: 'vosk' is not installed. "
            "Run 'pip install vosk' and download a Vosk model to enable offline voice."
        ),
        "voice_missing_model": (
            "Demo Text Mode: Vosk model not found. "
            "Place a model in the 'models/' folder or type an incantation below."
        ),
        # Filter & Navigation
        "element_filter": "ELEMENT FILTER:",
        "prev_page": "←  Previous Page",
        "next_page": "Next Page  →",
        "page_indicator": "Spell {current} of {total}",
        "spell_kicker": "SPELL {current} OF {total}",
        # Left Page
        "type_attack": "⚔  ATTACK",
        "type_shield": "🛡  SHIELD",
        "pronunciation_header": "PHONETIC PRONUNCIATION GUIDE (EN)",
        "pronunciation_hint": (
            "Speak clearly and emphasize each syllable for the highest match confidence."
        ),
        "arcane_power": "ARCANE POWER",
        "power_unit": "{value} Power",
        "elemental_affinity": "ELEMENTAL AFFINITY",
        "strong_against": "STRONG AGAINST",
        "weak_against": "WEAK AGAINST",
        # Right Page
        "right_kicker": "LORE & INCANTATION TRIAL",
        "lore_header": "GRIMOIRE LORE (EN)",
        "difficulty": "DIFFICULTY:",
        "test_pronunciation_header": "TEST PRONUNCIATION",
        "test_btn_listen": "🎤  Test Pronunciation (Listen)",
        "test_btn_stop": "⏹  Listening... (Click to Stop)",
        "test_btn_text": "Test Pronunciation (Use Text Input)",
        "sim_placeholder": "Type or simulate spoken text (e.g. 'ignis maksma')...",
        "check_text_btn": "Check Text",
        "match_result_header": "MATCH RESULT",
        "badge_awaiting": "AWAITING INPUT",
        "badge_listening": "LISTENING...",
        "badge_pass": "✓  PASS",
        "badge_fail": "✗  FAIL",
        "badge_mic_error": "MIC ERROR",
        "recognized_label": 'Recognized: "{text}"',
        "recognized_empty": "Recognized: —",
        "hearing_label": 'Hearing: "{text}"',
        "distance_label": "Distance: {distance} / {allowed}",
        "distance_empty": "Distance: —",
        "confidence_label": "Confidence: {confidence:.1f}%",
        "confidence_empty": "Confidence: —",
        "awaiting_message": (
            "Press 'Test Pronunciation' or type an incantation above to test fuzzy matching."
        ),
        "listening_message": "Speak the spell incantation clearly into your microphone...",
        "no_model_hint": (
            "Vosk offline model is not installed. Type the spell name or phonetic reading "
            "in the box above and press Enter or 'Check Text'."
        ),
        # Match feedback messages
        "msg_no_input": "Please enter or speak a spell incantation first.",
        "msg_exact_match": "Flawless incantation! Exact match on '{phrase}'.",
        "msg_close_match": (
            "Spell accepted! Close match on '{phrase}' ({distance} edit(s), allowed ≤ {threshold})."
        ),
        "msg_wrong_spell": "That sounded like '{other}', not '{target}'.",
        "msg_too_far": (
            "Pronunciation too far from '{target}' (edit distance {distance}, max allowed {threshold})."
        ),
        "msg_arena_cast": "CAST! '{spell}' ({element}) — {confidence:.1f}% confidence.",
        "msg_arena_miss": "Fizzled! No matching spell for '{text}' (closest: '{closest}', dist {distance}/{threshold}).",
        # Arena mode
        "arena_camera_ready": "● Camera Live",
        "arena_camera_fallback": "● Fallback Canvas (No Webcam)",
        "arena_controls_title": "LIVE SPELLCASTING ARENA",
        "arena_cast_voice_btn": "🎤  Cast by Voice",
        "arena_cast_stop_btn": "⏹  Stop Listening",
        "arena_cast_text_btn": "Cast Spell",
        "arena_sim_placeholder": "Speak or type any spell (e.g. 'Ignis Maxima', 'Fulmen Ictus')...",
        "arena_quick_test": "QUICK EFFECT TEST:",
        "arena_retry_cam": "Retry Camera",
        "arena_last_cast": "LAST CAST",
        "arena_none": "None yet",
        "arena_element_label": "ELEMENT",
        "arena_confidence_label": "CONFIDENCE",
        "arena_effect_timer": "EFFECT TIMER",
        "arena_ready_prompt": "Cast any spell by voice, text, or quick-test buttons to unleash AR effects!",
        "arena_fallback_title": "ARENA FALLBACK CANVAS",
        "arena_fallback_sub": "No webcam detected — spell AR effects still run live here.",
        "arena_hud_cast": "SPELL: {name}",
        "arena_hud_element": "ELEMENT: {element}",
        "arena_hud_conf": "CONF: {conf:.1f}%",
        "arena_hud_timer": "FX: {remaining:.1f}s",
        # Phase 3: Vocal Intensity CNN & 2-Player Duel
        "arena_submode_free": "Free Cast (Practice)",
        "arena_submode_duel": "2-Player Duel",
        "vocal_power_title": "VOCAL POWER (CNN)",
        "vocal_tier_whisper": "WHISPER (0.7x)",
        "vocal_tier_normal": "NORMAL (1.0x)",
        "vocal_tier_roar": "ROAR / CRIT (1.5x)",
        "vocal_source_cnn": "PyTorch CNN",
        "vocal_source_hybrid_rms": "Hybrid RMS+Spectral",
        "vocal_source_text_hint": "Text Hint",
        "duel_p1_label": "PLAYER 1 (BLUE)",
        "duel_p2_label": "PLAYER 2 (RED)",
        "duel_hp_text": "{hp} / 100 HP",
        "duel_turn_badge": "TURN: P{player}",
        "duel_shield_active": "🛡 {element}",
        "duel_shield_none": "No Shield",
        "duel_incoming_alert": "INCOMING: {spell} (-{dmg} HP)",
        "duel_finish_banner": "⚡ FINISH / ULTI READY! Say 'Ignis Maxima Fulmen'!",
        "duel_new_btn": "↻  New Duel",
        "duel_ulti_btn": "⚡  Cast Ulti!",
        "duel_combat_log_title": "COMBAT LOG",
        "duel_victory_banner": "K.O.!  PLAYER {winner} WINS!",
        "duel_log_shield": "P{actor} raised {element} shield ({spell}) [{tier}]",
        "duel_log_attack": "P{actor} hit P{target} with {spell} (-{damage} HP, {tier} {mult})",
        "duel_log_attack_blocked": (
            "P{actor} hit P{target} with {spell} (-{damage} HP, shield absorbed {absorbed})"
        ),
        "duel_log_attack_ko": "K.O.! P{actor} defeated P{target} with {spell} (-{damage} HP)!",
        "duel_log_ulti_ko": (
            "ULTI K.O.! P{actor} unleashed 'Ignis Maxima Fulmen' (-{damage} HP)!"
        ),
        "duel_log_ulti_locked": "P{actor}: Ulti locked until opponent HP < {threshold}%.",
        "duel_log_match_over": "Duel already finished! Winner: P{winner}.",
        # Phase 4: SFX, Wizard Classes, Turn Timer, History/Leaderboard
        "sfx_on": "🔊 SFX",
        "sfx_off": "🔇 Muted",
        "sfx_toggle_tooltip": "Mute or unmute procedural sound effects",
        "history_btn": "🏆 History",
        "history_title": "Vox Arcana — Duel History & Leaderboard",
        "history_total_duels": "TOTAL DUELS: {count}",
        "history_max_roar": "HIGHEST ROAR: {score:.0%}",
        "history_top_element": "TOP ELEMENT: {element}",
        "history_empty": "No completed duels recorded yet. Finish a 2-Player Duel to appear here!",
        "history_clear_btn": "Clear History",
        "history_close_btn": "Close",
        "history_col_time": "Time",
        "history_col_winner": "Winner",
        "history_col_class": "Class",
        "history_col_loser_hp": "Loser HP",
        "history_col_turns": "Turns",
        "history_col_spell": "Top Spell",
        "history_col_roar": "Roar Score",
        "class_label_p1": "P1 Class:",
        "class_label_p2": "P2 Class:",
        "class_Pyromancer": "Pyromancer (+15% Fire)",
        "class_Cryomancer": "Cryomancer (+15% Ice)",
        "class_Stormcaller": "Stormcaller (+15% Lightning)",
        "class_Geomancer": "Geomancer (+15% Earth)",
        "class_Shadowmancer": "Shadowmancer (+15% Shadow)",
        "turn_timer_label": "TURN TIMER: {sec:.1f}s",
        "duel_log_timeout": "TIME UP! P{actor} fizzled (-{damage} HP backlash). Turn passes!",
        "duel_log_timeout_ko": "TIME UP! P{actor} collapsed from backlash (-{damage} HP). P{winner} wins!",
    },
    "tr": {
        # Window & Header
        "window_title": "Vox Arcana — Büyü Düellosu (Aşama 2)",
        "app_title": "VOX ARCANA  ·  BÜYÜ KİTABI",
        "app_title_arena": "VOX ARCANA  ·  ARENA",
        "app_subtitle": "Çevrimdışı Sesle Büyü Düellosu — Aşama 2: Grimoire & Canlı AR Arena",
        "mode_grimoire": "📖  Büyü Kitabı",
        "mode_arena": "🎥  Arena (Canlı AR)",
        "lang_toggle_tooltip": "Dili Türkçe ve İngilizce arasında değiştir",
        # Voice status
        "voice_ready_pill": "● Çevrimdışı Mikrofon Hazır (Vosk)",
        "voice_demo_pill": "● Demo Metin Modu (Vosk Modeli Yok)",
        "voice_ready_detail": "Çevrimdışı Mikrofon Hazır (Vosk: {name})",
        "voice_missing_sounddevice": (
            "Demo Metin Modu: 'sounddevice' kurulu değil. "
            "Mikrofon yakalama için 'pip install sounddevice' çalıştırın."
        ),
        "voice_missing_vosk": (
            "Demo Metin Modu: 'vosk' kurulu değil. "
            "Çevrimdışı ses için 'pip install vosk' kurun ve bir Vosk modeli indirin."
        ),
        "voice_missing_model": (
            "Demo Metin Modu: Vosk modeli bulunamadı. "
            "'models/' klasörüne model ekleyin veya aşağıya büyü yazarak test edin."
        ),
        # Filter & Navigation
        "element_filter": "ELEMENT FİLTRESİ:",
        "prev_page": "←  Önceki Sayfa",
        "next_page": "Sonraki Sayfa  →",
        "page_indicator": "Büyü {current} / {total}",
        "spell_kicker": "BÜYÜ {current} / {total}",
        # Left Page
        "type_attack": "⚔  SALDIRI",
        "type_shield": "🛡  KALKAN",
        "pronunciation_header": "FONETİK OKUNUŞ REHBERİ (TR)",
        "pronunciation_hint": (
            "En yüksek eşleşme güveni için her heceyi net ve belirgin şekilde söyleyin."
        ),
        "arcane_power": "BÜYÜ GÜCÜ",
        "power_unit": "{value} Güç",
        "elemental_affinity": "ELEMENT ETKİLEŞİMİ",
        "strong_against": "ÜSTÜN OLDUĞU",
        "weak_against": "ZAYIF OLDUĞU",
        # Right Page
        "right_kicker": "HİKÂYE & TELAFFUZ DENEMESİ",
        "lore_header": "BÜYÜ HİKÂYESİ (TR)",
        "difficulty": "ZORLUK:",
        "test_pronunciation_header": "TELAFFUZU TEST ET",
        "test_btn_listen": "🎤  Telaffuzu Test Et (Dinle)",
        "test_btn_stop": "⏹  Dinleniyor... (Durdurmak için tıkla)",
        "test_btn_text": "Telaffuzu Test Et (Metin Gir)",
        "sim_placeholder": "Konuşma metnini yazın veya simüle edin (örn. 'ignis maksma')...",
        "check_text_btn": "Kontrol Et",
        "match_result_header": "EŞLEŞME SONUCU",
        "badge_awaiting": "GİRDİ BEKLENİYOR",
        "badge_listening": "DİNLENİYOR...",
        "badge_pass": "✓  BAŞARILI",
        "badge_fail": "✗  BAŞARISIZ",
        "badge_mic_error": "MİKROFON HATASI",
        "recognized_label": 'Algılanan: "{text}"',
        "recognized_empty": "Algılanan: —",
        "hearing_label": 'Duyulan: "{text}"',
        "distance_label": "Mesafe: {distance} / {allowed}",
        "distance_empty": "Mesafe: —",
        "confidence_label": "Güven: %{confidence:.1f}",
        "confidence_empty": "Güven: —",
        "awaiting_message": (
            "Bulanık eşleşmeyi denemek için 'Telaffuzu Test Et'e basın veya yukarıya bir büyü yazın."
        ),
        "listening_message": "Büyü sözünü mikrofonunuza net bir şekilde söyleyin...",
        "no_model_hint": (
            "Vosk çevrimdışı modeli kurulu değil. Büyü adını veya okunuşunu yukarıdaki kutuya "
            "yazıp Enter'a veya 'Kontrol Et' butonuna basın."
        ),
        # Match feedback messages
        "msg_no_input": "Lütfen önce bir büyü sözü söyleyin veya yazın.",
        "msg_exact_match": "Kusursuz telaffuz! '{phrase}' ile tam eşleşme.",
        "msg_close_match": (
            "Büyü kabul edildi! '{phrase}' ile yakın eşleşme ({distance} fark, izin verilen ≤ {threshold})."
        ),
        "msg_wrong_spell": "Bu '{target}' değil, '{other}' büyüsüne benzedi.",
        "msg_too_far": (
            "Telaffuz '{target}' büyüsünden çok uzak (mesafe {distance}, en fazla {threshold})."
        ),
        "msg_arena_cast": "YAPILDI! '{spell}' ({element}) — %{confidence:.1f} güven.",
        "msg_arena_miss": "Büyü tutmadı! '{text}' eşleşmedi (en yakın: '{closest}', mesafe {distance}/{threshold}).",
        # Arena mode
        "arena_camera_ready": "● Kamera Aktif",
        "arena_camera_fallback": "● Yedek Tuval (Kamera Yok)",
        "arena_controls_title": "CANLI BÜYÜ ARENASI",
        "arena_cast_voice_btn": "🎤  Sesle Büyü Yap",
        "arena_cast_stop_btn": "⏹  Dinlemeyi Durdur",
        "arena_cast_text_btn": "Büyüyü Yap",
        "arena_sim_placeholder": "Herhangi bir büyü söyleyin veya yazın (örn. 'Ignis Maxima', 'Fulmen Ictus')...",
        "arena_quick_test": "HIZLI EFEKT TESTİ:",
        "arena_retry_cam": "Kamerayı Yenile",
        "arena_last_cast": "SON BÜYÜ",
        "arena_none": "Henüz yok",
        "arena_element_label": "ELEMENT",
        "arena_confidence_label": "GÜVEN",
        "arena_effect_timer": "EFEKT SÜRESİ",
        "arena_ready_prompt": "AR efektlerini tetiklemek için sesle, metinle veya hızlı test butonlarıyla büyü yapın!",
        "arena_fallback_title": "ARENA YEDEK TUVALİ",
        "arena_fallback_sub": "Kamera algılanmadı — AR büyü efektleri burada canlı çalışmaya devam eder.",
        "arena_hud_cast": "BÜYÜ: {name}",
        "arena_hud_element": "ELEMENT: {element}",
        "arena_hud_conf": "GÜVEN: %{conf:.1f}",
        "arena_hud_timer": "EFEKT: {remaining:.1f}sn",
        # Phase 3: Vocal Intensity CNN & 2-Player Duel
        "arena_submode_free": "Serbest Atış (Alıştırma)",
        "arena_submode_duel": "2 Oyunculu Düello",
        "vocal_power_title": "SES GÜCÜ (CNN)",
        "vocal_tier_whisper": "FISILTI (0.7x)",
        "vocal_tier_normal": "NORMAL (1.0x)",
        "vocal_tier_roar": "KÜKREME / KRİTİK (1.5x)",
        "vocal_source_cnn": "PyTorch CNN",
        "vocal_source_hybrid_rms": "Hibrit RMS+Spektral",
        "vocal_source_text_hint": "Metin İpucu",
        "duel_p1_label": "OYUNCU 1 (MAVİ)",
        "duel_p2_label": "OYUNCU 2 (KIRMIZI)",
        "duel_hp_text": "{hp} / 100 CAN",
        "duel_turn_badge": "SIRA: O{player}",
        "duel_shield_active": "🛡 {element}",
        "duel_shield_none": "Kalkan Yok",
        "duel_incoming_alert": "GELEN: {spell} (-{dmg} CAN)",
        "duel_finish_banner": "⚡ BİTİRİCİ / ULTİ HAZIR! 'Ignis Maxima Fulmen' de!",
        "duel_new_btn": "↻  Yeni Düello",
        "duel_ulti_btn": "⚡  Ulti At!",
        "duel_combat_log_title": "SAVAŞ GÜNLÜĞÜ",
        "duel_victory_banner": "K.O.!  OYUNCU {winner} KAZANDI!",
        "duel_log_shield": "O{actor}, {element} kalkanı açtı ({spell}) [{tier}]",
        "duel_log_attack": "O{actor}, O{target}'ye {spell} vurdu (-{damage} CAN, {tier} {mult})",
        "duel_log_attack_blocked": (
            "O{actor}, O{target}'ye {spell} vurdu (-{damage} CAN, kalkan {absorbed} emdi)"
        ),
        "duel_log_attack_ko": "K.O.! O{actor}, {spell} ile O{target}'yi yendi (-{damage} CAN)!",
        "duel_log_ulti_ko": (
            "ULTİ K.O.! O{actor}, 'Ignis Maxima Fulmen' ile bitirdi (-{damage} CAN)!"
        ),
        "duel_log_ulti_locked": "O{actor}: Rakip canı %{threshold} altına inmeden Ulti kilitli.",
        "duel_log_match_over": "Düello bitti! Kazanan: O{winner}.",
        # Phase 4: SFX, Wizard Classes, Turn Timer, History/Leaderboard
        "sfx_on": "🔊 Ses",
        "sfx_off": "🔇 Sessiz",
        "sfx_toggle_tooltip": "Ses efektlerini aç veya kapat",
        "history_btn": "🏆 Geçmiş",
        "history_title": "Vox Arcana — Düello Geçmişi & Liderlik Tablosu",
        "history_total_duels": "TOPLAM DÜELLO: {count}",
        "history_max_roar": "EN YÜKSEK KÜKREME: %{score:.0%}",
        "history_top_element": "EN ÇOK KULLANILAN: {element}",
        "history_empty": "Henüz tamamlanmış düello yok. Burada görünmek için bir 2 Oyunculu Düello bitirin!",
        "history_clear_btn": "Geçmişi Temizle",
        "history_close_btn": "Kapat",
        "history_col_time": "Tarih",
        "history_col_winner": "Kazanan",
        "history_col_class": "Sınıf",
        "history_col_loser_hp": "Rakip Can",
        "history_col_turns": "Tur",
        "history_col_spell": "En Çok Büyü",
        "history_col_roar": "Kükreme Puanı",
        "class_label_p1": "O1 Sınıf:",
        "class_label_p2": "O2 Sınıf:",
        "class_Pyromancer": "Ateş Büyücüsü (+%15 Ateş)",
        "class_Cryomancer": "Buz Büyücüsü (+%15 Buz)",
        "class_Stormcaller": "Fırtına Çağırıcı (+%15 Yıldırım)",
        "class_Geomancer": "Toprak Büyücüsü (+%15 Toprak)",
        "class_Shadowmancer": "Gölge Büyücüsü (+%15 Gölge)",
        "turn_timer_label": "TUR SÜRESİ: {sec:.1f}sn",
        "duel_log_timeout": "SÜRE DOLDU! O{actor} büyüyü kaçırdı (-{damage} CAN geri tepme). Sıra geçti!",
        "duel_log_timeout_ko": "SÜRE DOLDU! O{actor} geri tepmeden yenildi (-{damage} CAN). O{winner} kazandı!",
    },
}


class I18n:
    """Simple stateful localization helper supporting dynamic TR / EN switching."""

    def __init__(self, lang: str = "en") -> None:
        self.lang = lang if lang in SUPPORTED_LANGUAGES else "en"

    def set_lang(self, lang: str) -> None:
        if lang in SUPPORTED_LANGUAGES:
            self.lang = lang

    def toggle(self) -> str:
        self.lang = "tr" if self.lang == "en" else "en"
        return self.lang

    def t(self, key: str, **kwargs: Any) -> str:
        table = TRANSLATIONS.get(self.lang, TRANSLATIONS["en"])
        template = table.get(key, TRANSLATIONS["en"].get(key, key))
        if kwargs:
            return template.format(**kwargs)
        return template

    def element_name(self, element: str) -> str:
        return ELEMENT_LABELS.get(self.lang, ELEMENT_LABELS["en"]).get(element, element)

    def spell_description(self, spell: dict[str, Any]) -> str:
        if self.lang == "en":
            return spell.get("description_en") or spell.get("description_tr", "")
        return spell.get("description_tr") or spell.get("description_en", "")

    def spell_pronunciation(self, spell: dict[str, Any]) -> str:
        if self.lang == "en":
            return spell.get("pronunciation_en") or spell.get("pronunciation_tr", "")
        return spell.get("pronunciation_tr") or spell.get("pronunciation_en", "")

    def class_label(self, wizard_class: str) -> str:
        return self.t(f"class_{wizard_class}")
