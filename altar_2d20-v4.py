import tkinter as tk
from tkinter import filedialog, messagebox
import random
import math
import os
import sys
import json
import ctypes

try:
    import pygame
    HAS_PYGAME = True
except ImportError:
    HAS_PYGAME = False

BG_VOID = "#0b0a0d"
OBSIDIAN = "#141218"
ASH_TEXT = "#c8c2bd"
MUTED_STONE = "#6b6470"
BLOOD_RED = "#590d14"
BLOOD_HOVER = "#7d111b"
CURSED_CRIMSON = "#e6192e"
SOUL_GOLD = "#d4af37"
GOLD_DARK = "#4a3808"
GOLD_HOVER = "#6e540d"
JADE_LIGHT = "#3fa37c"
JADE_DARK = "#123b2b"
JADE_HOVER = "#1b5740"
RUNE_PURPLE = "#5a4673"
IRON_BORDER = "#2a2630"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SCRIPT_DIR, "altar_config.json")

is_rolling = False
outcome_win = None
sound_enabled = True
sound_backend = None
current_track = None
mci_alias = "altar_bgm"


def load_saved_track():
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                path = data.get("track_path", "")
                if path and os.path.isfile(path):
                    return path
        except Exception:
            pass
    return None


def save_track_path(path):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump({"track_path": path}, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def find_default_track():
    saved = load_saved_track()
    if saved:
        return saved

    preferred = ["soundtrack.mp3", "soundtrack.wav", "soundtrack.ogg", "music.mp3", "bgm.mp3"]
    for name in preferred:
        p = os.path.join(SCRIPT_DIR, name)
        if os.path.isfile(p):
            return p

    audio_files = [
        os.path.join(SCRIPT_DIR, f)
        for f in os.listdir(SCRIPT_DIR)
        if f.lower().endswith((".mp3", ".wav", ".ogg"))
    ]
    if len(audio_files) == 1:
        return audio_files[0]
    return None


def mci_send(command):
    if sys.platform != "win32":
        return 1, "Not Windows"
    buf = ctypes.create_unicode_buffer(255)
    err = ctypes.windll.winmm.mciSendStringW(command, buf, 254, 0)
    if err != 0:
        err_buf = ctypes.create_unicode_buffer(255)
        ctypes.windll.winmm.mciGetErrorStringW(err, err_buf, 254)
        return err, err_buf.value
    return 0, buf.value


def stop_audio():
    global sound_backend
    if sound_backend == "pygame" and HAS_PYGAME:
        try:
            pygame.mixer.music.stop()
        except Exception:
            pass
    elif sound_backend == "winmm":
        mci_send(f"close {mci_alias}")
    sound_backend = None


def play_track(path, show_errors=True):
    global sound_backend, current_track, sound_enabled
    if not path or not os.path.isfile(path):
        return False

    stop_audio()
    errors = []

    if HAS_PYGAME:
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(0.75)
            pygame.mixer.music.play(-1)
            sound_backend = "pygame"
            current_track = path
            sound_enabled = True
            update_sound_ui()
            return True
        except Exception as e:
            errors.append(f"pygame: {e}")

    if sys.platform == "win32":
        mci_send(f"close {mci_alias}")
        err, msg = mci_send(f'open "{path}" alias {mci_alias}')
        if err == 0:
            err_play, msg_play = mci_send(f"play {mci_alias} repeat")
            if err_play == 0:
                sound_backend = "winmm"
                current_track = path
                sound_enabled = True
                update_sound_ui()
                return True
            errors.append(f"winmm play: {msg_play}")
        else:
            errors.append(f"winmm open: {msg}")

    if show_errors:
        messagebox.showerror(
            "Ошибка воспроизведения",
            f"Не удалось воспроизвести файл:\n{os.path.basename(path)}\n\n"
            + "\n".join(errors)
            + "\n\nПопробуйте переконвертировать файл в стандартный .mp3 или .wav."
        )
    return False


def choose_track():
    path = filedialog.askopenfilename(
        title="Выберите саундтрек для Алтаря",
        initialdir=SCRIPT_DIR,
        filetypes=[
            ("Аудиофайлы", "*.mp3 *.wav *.ogg *.flac"),
            ("Все файлы", "*.*"),
        ]
    )
    if path:
        if play_track(path, show_errors=True):
            save_track_path(path)
            status_label.config(text=f"Звучит: {os.path.basename(path)}", fg=ASH_TEXT)


def toggle_sound():
    global sound_enabled
    if not current_track or not os.path.isfile(current_track):
        choose_track()
        return

    if sound_enabled:
        if sound_backend == "pygame" and HAS_PYGAME:
            pygame.mixer.music.pause()
        elif sound_backend == "winmm":
            mci_send(f"pause {mci_alias}")
        sound_enabled = False
    else:
        if sound_backend == "pygame" and HAS_PYGAME:
            pygame.mixer.music.unpause()
        elif sound_backend == "winmm":
            mci_send(f"resume {mci_alias}")
        else:
            play_track(current_track, show_errors=True)
            return
        sound_enabled = True

    update_sound_ui()


def update_sound_ui():
    if not current_track:
        sound_btn.config(text="🔇 НЕТ ТРЕКА", fg=MUTED_STONE)
    elif sound_enabled:
        sound_btn.config(text="🔊 ЗВУК: ВКЛ", fg=SOUL_GOLD)
    else:
        sound_btn.config(text="🔇 ЗВУК: ВЫКЛ", fg=MUTED_STONE)


def show_outcome_screen(title, subtitle, details, accent_color, style="bad"):
    global outcome_win
    if outcome_win is not None and outcome_win.winfo_exists():
        outcome_win.destroy()

    outcome_win = tk.Toplevel(root)
    outcome_win.attributes("-fullscreen", True)
    outcome_win.attributes("-topmost", True)
    outcome_win.configure(bg="#060508")
    outcome_win.focus_force()

    def close_screen(event=None):
        global outcome_win
        if outcome_win is not None and outcome_win.winfo_exists():
            outcome_win.destroy()
            outcome_win = None

    themes = {
        "triumph": ("#33290e", "☀", "♛", "♛   БЛАГОСЛОВЕНИЕ СНИЗОШЛО   ♛", "☀ ПРИНЯТЬ ДАР СУДЬБЫ ☀", GOLD_DARK, GOLD_HOVER),
        "jade": ("#153629", "✦", "❖", "✦   СУДЬБА БЛАГОВОЛИТ   ✦", "✦ ПРОДОЛЖИТЬ ПУТЬ ✦", JADE_DARK, JADE_HOVER),
        "astral": ("#122b3b", "✧", "◈", "✧   ЗВЁЗДЫ ОСВЕТИЛИ ПУТЬ   ✧", "✧ ПРИНЯТЬ ЗНАМЕНИЕ ✧", "#123247", "#1b4a69"),
        "mystic": ("#261938", "❖", "⚶", "❖   ЗЕРКАЛО ВЕЧНОСТИ   ❖", "❖ ПРИНЯТЬ ОТРАЖЕНИЕ ❖", "#2b1c40", "#3f295e"),
        "omen": ("#33220d", "🕯", "♰", "🕯   ЗНАК ТЁМНОГО ПЛАМЕНИ   🕯", "🕯 ИСПЫТАТЬ СУДЬБУ 🕯", "#40290d", "#5e3c12"),
        "bad": ("#29090d", "☠", "♰", "♰   ПЕЧАТЬ РОКА СЛОМЛЕНА   ♰", "☠ ПРИНЯТЬ СВОЙ УДЕЛ ☠", BLOOD_RED, BLOOD_HOVER),
    }

    inner_border, top_sym, bot_sym, banner_text, btn_text, btn_bg, btn_hover = themes.get(style, themes["bad"])

    outer = tk.Frame(outcome_win, bg="#060508", highlightbackground=accent_color, highlightthickness=3)
    outer.pack(fill="both", expand=True, padx=30, pady=30)

    inner = tk.Frame(outer, bg="#060508", highlightbackground=inner_border, highlightthickness=1)
    inner.pack(fill="both", expand=True, padx=8, pady=8)

    top_bar = tk.Frame(inner, bg="#060508")
    top_bar.pack(fill="x", padx=25, pady=(20, 0))
    tk.Label(top_bar, text=f"╔══ {top_sym}", font=("Georgia", 18), bg="#060508", fg=accent_color).pack(side="left")
    tk.Label(top_bar, text=f"{top_sym} ══╗", font=("Georgia", 18), bg="#060508", fg=accent_color).pack(side="right")

    center_box = tk.Frame(inner, bg="#060508")
    center_box.pack(expand=True)

    tk.Label(
        center_box, text=banner_text,
        font=("Georgia", 14, "bold"), bg="#060508", fg=MUTED_STONE
    ).pack(pady=(0, 20))

    tk.Frame(center_box, height=2, width=580, bg=accent_color).pack(pady=10)

    tk.Label(
        center_box, text=title,
        font=("Georgia", 44, "bold"), bg="#060508", fg=accent_color
    ).pack(pady=15)

    tk.Frame(center_box, height=2, width=580, bg=accent_color).pack(pady=10)

    tk.Label(
        center_box, text=subtitle,
        font=("Georgia", 18, "italic"), bg="#060508", fg=ASH_TEXT
    ).pack(pady=(25, 10))

    tk.Label(
        center_box, text=details,
        font=("Georgia", 15, "bold"), bg="#060508", fg=accent_color
    ).pack(pady=(5, 45))

    close_btn = tk.Button(
        center_box, text=btn_text, command=close_screen,
        font=("Georgia", 14, "bold"), bg=btn_bg, fg=ASH_TEXT,
        activebackground=btn_hover, activeforeground="#ffffff",
        relief="ridge", bd=3, cursor="hand2", padx=35, pady=12
    )
    close_btn.pack()

    close_btn.bind("<Enter>", lambda e: close_btn.config(bg=btn_hover, fg="#ffffff"))
    close_btn.bind("<Leave>", lambda e: close_btn.config(bg=btn_bg, fg=ASH_TEXT))

    tk.Label(
        center_box, text="Нажми [ESC], [ПРОБЕЛ] или [ENTER], чтобы вернуться к алтарю",
        font=("Georgia", 10), bg="#060508", fg=MUTED_STONE
    ).pack(pady=(18, 0))

    bottom_bar = tk.Frame(inner, bg="#060508")
    bottom_bar.pack(fill="x", side="bottom", padx=25, pady=(0, 20))
    tk.Label(bottom_bar, text=f"╚══ {bot_sym}", font=("Georgia", 18), bg="#060508", fg=accent_color).pack(side="left")
    tk.Label(bottom_bar, text=f"{bot_sym} ══╝", font=("Georgia", 18), bg="#060508", fg=accent_color).pack(side="right")

    outcome_win.bind("<Escape>", close_screen)
    outcome_win.bind("<space>", close_screen)
    outcome_win.bind("<Return>", close_screen)


def draw_d20(canvas, text_id, poly_id, inner_id, lines, value, state="normal"):
    palette = {
        "crit": ("#241d0c", SOUL_GOLD, SOUL_GOLD, "#8c6d19"),
        "high": ("#0d241b", JADE_LIGHT, JADE_LIGHT, "#22634a"),
        "astral": ("#0c1e29", "#52b2e8", "#52b2e8", "#1e5170"),
        "mystic": ("#1b1229", "#a370db", "#a370db", "#472d66"),
        "omen": ("#24180a", "#e09638", "#e09638", "#6e4614"),
        "fail": ("#24080b", CURSED_CRIMSON, CURSED_CRIMSON, "#7a121c"),
        "rolling": ("#191521", RUNE_PURPLE, "#b39cd0", "#362a47"),
        "normal": (OBSIDIAN, IRON_BORDER, ASH_TEXT, "#1f1c24"),
    }
    fill_col, outline_col, text_col, inner_col = palette.get(state, palette["normal"])

    canvas.itemconfig(poly_id, fill=fill_col, outline=outline_col)
    canvas.itemconfig(inner_id, outline=inner_col)
    for line_id in lines:
        canvas.itemconfig(line_id, fill=inner_col)
    canvas.itemconfig(text_id, text=str(value), fill=text_col)


def start_roll(event=None):
    global is_rolling
    if is_rolling or (outcome_win is not None and outcome_win.winfo_exists()):
        return
    is_rolling = True
    roll_btn.config(state="disabled", text="♰ ТЬМА СГУЩАЕТСЯ... ♰", bg="#17141c", fg=MUTED_STONE)
    status_label.config(text="Шёпот бездны решает твой удел...", fg="#8a74a8")
    outer_frame.config(highlightbackground=RUNE_PURPLE)

    animate_roll(15)


def animate_roll(frames_left):
    if frames_left > 0:
        v1 = random.randint(1, 20)
        v2 = random.randint(1, 20)
        draw_d20(d1_canvas, d1_text, d1_poly, d1_inner, d1_lines, v1, "rolling")
        draw_d20(d2_canvas, d2_text, d2_poly, d2_inner, d2_lines, v2, "rolling")
        total_label.config(text="ПРИГОВОР: ...", fg=MUTED_STONE)

        delay = 35 + (15 - frames_left) * 14
        root.after(delay, animate_roll, frames_left - 1)
    else:
        finalize_roll()


def finalize_roll():
    global is_rolling
    d1 = random.randint(1, 20)
    d2 = random.randint(1, 20)
    total = d1 + d2

    crit_success = (d1 == 20 or d2 == 20)
    crit_fail = (d1 == 1 or d2 == 1)
    is_double = (d1 == d2)

    def get_die_state(val):
        if val == 20:
            return "crit"
        if val == 1 or total <= 8:
            return "fail"
        if is_double:
            return "mystic"
        if total == 13:
            return "omen"
        if total >= 35:
            return "astral"
        if total >= 29:
            return "high"
        return "normal"

    draw_d20(d1_canvas, d1_text, d1_poly, d1_inner, d1_lines, d1, get_die_state(d1))
    draw_d20(d2_canvas, d2_text, d2_poly, d2_inner, d2_lines, d2, get_die_state(d2))
    total_label.config(text=f"ПРИГОВОР: {total}", fg=ASH_TEXT)

    if crit_success and crit_fail:
        status_label.config(text="⚖ КРОВАВЫЙ БАЛАНС БЕЗДНЫ!", fg="#d97742")
        outer_frame.config(highlightbackground="#d97742")
        root.after(350, lambda: show_outcome_screen(
            "КРОВАВЫЙ БАЛАНС",
            "Даже великий триумф отравлен ядом единицы...",
            f"Кости: {d1} и {d2}  •  Приговор: {total}",
            "#d97742",
            style="bad"
        ))
    elif d1 == 1 and d2 == 1:
        status_label.config(text="☠ АБСОЛЮТНАЯ ПОГИБЕЛЬ ☠", fg=CURSED_CRIMSON)
        outer_frame.config(highlightbackground=CURSED_CRIMSON)
        root.after(350, lambda: show_outcome_screen(
            "ВЫ ПАЛИ ВО ТЬМУ",
            "Две единицы. Древние боги отвернулись от тебя навсегда.",
            f"Кости: {d1} и {d2}  •  Приговор: {total}",
            CURSED_CRIMSON,
            style="bad"
        ))
    elif d1 == 20 and d2 == 20:
        status_label.config(text="♛ АБСОЛЮТНЫЙ ТРИУМФ ♛", fg=SOUL_GOLD)
        outer_frame.config(highlightbackground=SOUL_GOLD)
        root.after(350, lambda: show_outcome_screen(
            "АБСОЛЮТНЫЙ ТРИУМФ",
            "Две двадцатки! Сама Вечность преклонила колено перед твоей волей.",
            f"Кости: {d1} и {d2}  •  Приговор: {total}",
            SOUL_GOLD,
            style="triumph"
        ))
    elif crit_fail:
        status_label.config(text="☠ ПРОКЛЯТИЕ КРОВАВОЙ ЛУНЫ ☠", fg=CURSED_CRIMSON)
        outer_frame.config(highlightbackground=CURSED_CRIMSON)
        root.after(350, lambda: show_outcome_screen(
            "КРИТИЧЕСКИЙ ПРОВАЛ",
            "Твой клинок сломался, а тени сомкнулись над головой.",
            f"Кости: {d1} и {d2}  •  Приговор: {total}",
            CURSED_CRIMSON,
            style="bad"
        ))
    elif crit_success:
        status_label.config(text="☀ БЛАГОСЛОВЕНИЕ ДРЕВНИХ БОГОВ ☀", fg=SOUL_GOLD)
        outer_frame.config(highlightbackground=SOUL_GOLD)
        root.after(350, lambda: show_outcome_screen(
            "КРИТИЧЕСКИЙ УСПЕХ",
            "Твой удар рассёк саму Тьму — боги направили твою руку.",
            f"Кости: {d1} и {d2}  •  Приговор: {total}",
            SOUL_GOLD,
            style="triumph"
        ))
    elif is_double:
        status_label.config(text="❖ ЗЕРКАЛЬНЫЙ ДУБЛЬ СУДЬБЫ ❖", fg="#a370db")
        outer_frame.config(highlightbackground="#a370db")
        root.after(350, lambda: show_outcome_screen(
            "ЗЕРКАЛЬНЫЙ ДУБЛЬ",
            "Две грани сошлись в едином отражении — грань между мирами истончилась.",
            f"Кости: {d1} и {d2}  •  Приговор: {total}",
            "#a370db",
            style="mystic"
        ))
    elif total >= 35:
        status_label.config(text="✧ НЕБЕСНОЕ ОЗАРЕНИЕ ✧", fg="#52b2e8")
        outer_frame.config(highlightbackground="#52b2e8")
        root.after(350, lambda: show_outcome_screen(
            "НЕБЕСНОЕ ОЗАРЕНИЕ",
            "Астральный свет пронзил мрак — редчайшее величие без единой двадцатки.",
            f"Кости: {d1} и {d2}  •  Приговор: {total}",
            "#52b2e8",
            style="astral"
        ))
    elif total >= 29:
        status_label.config(text="✦ БЛАГОСКЛОННОСТЬ СУДЬБЫ ✦", fg=JADE_LIGHT)
        outer_frame.config(highlightbackground=JADE_LIGHT)
        root.after(350, lambda: show_outcome_screen(
            "ДОСТОЙНАЯ ПОБЕДА",
            "Звёзды сошлись в твою пользу, и Бездна отступила.",
            f"Кости: {d1} и {d2}  •  Приговор: {total}",
            JADE_LIGHT,
            style="jade"
        ))
    elif total == 13:
        status_label.config(text="🕯 ЧЁРТОВА ДЮЖИНА 🕯", fg="#e09638")
        outer_frame.config(highlightbackground="#e09638")
        root.after(350, lambda: show_outcome_screen(
            "ЧЁРТОВА ДЮЖИНА",
            "Тринадцать... Свечи на алтаре задрожали от чужого дыхания.",
            f"Кости: {d1} и {d2}  •  Приговор: {total}",
            "#e09638",
            style="omen"
        ))
    elif total <= 8:
        status_label.config(text="🌑 ЖАЛКИЙ УДЕЛ СМЕРТНОГО 🌑", fg="#b82535")
        outer_frame.config(highlightbackground="#b82535")
        root.after(350, lambda: show_outcome_screen(
            "СУДЬБА ОТВЕРНУЛАСЬ",
            "Твоих сил оказалось ничтожно мало перед лицом Бездны.",
            f"Кости: {d1} и {d2}  •  Приговор: {total}",
            "#b82535",
            style="bad"
        ))
    else:
        status_label.config(text="Пепел осел. Смертный удел принят.", fg=MUTED_STONE)
        outer_frame.config(highlightbackground=IRON_BORDER)

    roll_btn.config(state="normal", text="🗡 ВОЗЗВАТЬ К РОКУ 🗡", bg=BLOOD_RED, fg=ASH_TEXT)
    is_rolling = False


def create_d20_widget(parent, label_text):
    wrapper = tk.Frame(parent, bg=BG_VOID)
    wrapper.pack(side="left", padx=16)

    tk.Label(wrapper, text=label_text, font=("Georgia", 8, "bold"), bg=BG_VOID, fg=MUTED_STONE).pack(pady=(0, 6))

    canvas = tk.Canvas(wrapper, width=130, height=130, bg=BG_VOID, highlightthickness=0)
    canvas.pack()

    cx, cy, r_outer, r_inner = 65, 65, 56, 26
    outer_pts = []
    inner_pts = []
    for i in range(6):
        angle = math.radians(60 * i - 90)
        outer_pts.extend([cx + r_outer * math.cos(angle), cy + r_outer * math.sin(angle)])
        inner_pts.extend([cx + r_inner * math.cos(angle), cy + r_inner * math.sin(angle)])

    poly_id = canvas.create_polygon(outer_pts, fill=OBSIDIAN, outline=IRON_BORDER, width=2)
    inner_id = canvas.create_polygon(inner_pts, fill="", outline="#1f1c24", width=1)

    lines = []
    for i in range(6):
        x1, y1 = outer_pts[i * 2], outer_pts[i * 2 + 1]
        x2, y2 = inner_pts[i * 2], inner_pts[i * 2 + 1]
        lines.append(canvas.create_line(x1, y1, x2, y2, fill="#1f1c24", width=1))

    text_id = canvas.create_text(cx, cy, text="20", font=("Georgia", 22, "bold"), fill=ASH_TEXT)
    return canvas, text_id, poly_id, inner_id, lines


def on_closing():
    stop_audio()
    if HAS_PYGAME:
        try:
            pygame.mixer.quit()
        except Exception:
            pass
    root.destroy()


root = tk.Tk()
root.title("Алтарь Рока — 2d20")
root.geometry("560x440")
root.minsize(500, 400)
root.configure(bg=BG_VOID)
root.protocol("WM_DELETE_WINDOW", on_closing)

outer_frame = tk.Frame(root, bg=BG_VOID, highlightbackground=IRON_BORDER, highlightthickness=2)
outer_frame.pack(fill="both", expand=True, padx=14, pady=14)

top_controls = tk.Frame(outer_frame, bg=BG_VOID)
top_controls.pack(fill="x", padx=12, pady=(10, 0))

pick_btn = tk.Button(
    top_controls, text="📂 ТРЕК", command=choose_track,
    font=("Georgia", 8, "bold"), bg=OBSIDIAN, fg=ASH_TEXT,
    activebackground="#221e29", activeforeground="#ffffff",
    relief="ridge", bd=1, cursor="hand2", padx=8, pady=3
)
pick_btn.pack(side="right", padx=(6, 0))

sound_btn = tk.Button(
    top_controls, text="🔇 НЕТ ТРЕКА", command=toggle_sound,
    font=("Georgia", 8, "bold"), bg=OBSIDIAN, fg=MUTED_STONE,
    activebackground="#221e29", activeforeground="#ffffff",
    relief="ridge", bd=1, cursor="hand2", padx=10, pady=3
)
sound_btn.pack(side="right")

tk.Label(
    outer_frame, text="♰   АЛТАРЬ ДВУХ КОСТЕЙ   ♰",
    font=("Georgia", 13, "bold"), bg=BG_VOID, fg=ASH_TEXT
).pack(pady=(6, 4))

status_label = tk.Label(
    outer_frame, text="Кости ждут твоего призыва.",
    font=("Georgia", 10, "italic"), bg=BG_VOID, fg=MUTED_STONE
)
status_label.pack(pady=(0, 14))

dice_row = tk.Frame(outer_frame, bg=BG_VOID)
dice_row.pack(pady=6)

d1_canvas, d1_text, d1_poly, d1_inner, d1_lines = create_d20_widget(dice_row, "КОСТЬ I")
d2_canvas, d2_text, d2_poly, d2_inner, d2_lines = create_d20_widget(dice_row, "КОСТЬ II")

total_label = tk.Label(
    outer_frame, text="ПРИГОВОР: —",
    font=("Georgia", 14, "bold"), bg=BG_VOID, fg=ASH_TEXT
)
total_label.pack(pady=(14, 14))

roll_btn = tk.Button(
    outer_frame, text="🗡 ВОЗЗВАТЬ К РОКУ 🗡", command=start_roll,
    font=("Georgia", 12, "bold"), bg=BLOOD_RED, fg=ASH_TEXT,
    activebackground=BLOOD_HOVER, activeforeground="#ffffff",
    relief="ridge", bd=3, cursor="hand2", padx=24, pady=10
)
roll_btn.pack()

roll_btn.bind("<Enter>", lambda e: roll_btn.config(bg=BLOOD_HOVER, fg="#ffffff") if roll_btn["state"] != "disabled" else None)
roll_btn.bind("<Leave>", lambda e: roll_btn.config(bg=BLOOD_RED, fg=ASH_TEXT) if roll_btn["state"] != "disabled" else None)
root.bind("<space>", start_roll)

initial_track = find_default_track()
if initial_track:
    if play_track(initial_track, show_errors=False):
        status_label.config(text=f"Звучит: {os.path.basename(initial_track)}", fg=ASH_TEXT)
else:
    update_sound_ui()

root.mainloop()
