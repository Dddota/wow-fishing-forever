"""Setup tab: prerequisites, keys, time limit, audio settings."""

from __future__ import annotations

from typing import Any

from wowfish.capture import linux_hyprland
from wowfish.gui.presenter import Presenter

CHECKLIST = (
    "开始前，先在游戏里做好这几件事：\n"
    "\n"
    "1. 站在水边，把「钓鱼」技能放到动作条上（就是下面的抛竿键）\n"
    "2. 把「与目标互动」绑到交互键 —— 选项 > 按键设置 > 选中目标\n"
    "3. 打开「自动拾取」—— 选项 > 控制\n"
    "4. 聊天框敲一次 /console SoftTargetIconGameObject 1，鱼漂上会出现金色齿轮\n"
    "5. 把「环境音」和「音乐」调到 0，方便听清水花声\n"
    "6. 可选：做个带 /quit 的宏放到动作条，填进「退出键」，到点自动关游戏\n"
    "\n"
    "配好之后，到「钓鱼」页点「开始」。"
)
LURE_HINT = (
    "可选。一个给鱼竿上饵的宏，形如 /use 闪光鱼饵 加 /use 16。抛竿前按一次，"
    "鱼饵用完了再按。留空就不上饵。"
)

HELP_WRAP_PX = 460


def background_help(hyprland: bool) -> str:
    """What the "?" beside the background-fishing checkbox says; Hyprland gets its catch."""
    text = (
        "打开后，你用别的窗口时它也继续钓。它听到水花会把游戏切到前台，按交互键，等自动"
        "拾取，再抛竿，然后把焦点还给你刚才那个窗口。每条鱼要占几秒，这几秒里你打进去的"
        "字会跑到游戏里。\n\n"
        "游戏声音设置里要打开「后台播放声音」，否则它听不到水花；游戏窗口要一直开着，"
        "也不能被别的窗口盖住。\n\n"
        "关掉这一项时，只要游戏不是当前窗口，它就暂停。"
    )
    if hyprland:
        text += (
            "\n\n在 Hyprland 上，以原生 Wayland 窗口运行的游戏还必须留在可见的工作区上、"
            "不能被别的窗口盖住：在那里它只能读屏幕。跑在 Xwayland 下的游戏可以被盖住。"
        )
    return text


class SetupPage:
    def __init__(self, parent: Any, presenter: Presenter) -> None:
        import ttkbootstrap as tb
        from ttkbootstrap.widgets import ToolTip

        self.p = presenter
        self.frame = tb.Frame(parent, padding=12)
        f = self.frame

        intro = tb.Label(f, text=CHECKLIST, justify="left", anchor="w")
        intro.pack(fill="x", pady=(0, 12))
        f.bind(
            "<Configure>",
            lambda e, w=intro: w.configure(wraplength=max(e.width - 28, 320)),
        )

        # -- keys ---------------------------------------------------------------------------
        keys = self._group(f, "按键")
        row = tb.Frame(keys)
        row.pack(fill="x")
        tb.Label(row, text="抛竿键").pack(side="left")
        self.cast = tb.Entry(row, width=6)
        self.cast.insert(0, presenter.cfg.game.cast_key)
        self.cast.pack(side="left", padx=(6, 18))
        tb.Label(row, text="交互键").pack(side="left")
        self.interact = tb.Entry(row, width=6)
        self.interact.insert(0, presenter.cfg.game.interact_key)
        self.interact.pack(side="left", padx=(6, 18))
        tb.Label(row, text="退出键").pack(side="left")
        self.quit = tb.Entry(row, width=6)
        self.quit.insert(0, presenter.cfg.game.quit_key)
        self.quit.pack(side="left", padx=(6, 18))
        tb.Button(row, text="保存按键", command=self._save_keys, bootstyle="secondary").pack(
            side="left"
        )
        self.keys_note = tb.Label(row, text="", bootstyle="success")
        self.keys_note.pack(side="left", padx=8)

        lure_row = tb.Frame(keys)
        lure_row.pack(fill="x", pady=(8, 0))
        tb.Label(lure_row, text="鱼饵键").pack(side="left")
        self.lure = tb.Entry(lure_row, width=6)
        self.lure.insert(0, presenter.cfg.game.lure_key)
        self.lure.pack(side="left", padx=6)
        self._note(keys, LURE_HINT)

        # -- time limit ---------------------------------------------------------------------
        limit = self._group(f, "时间限制")
        row = tb.Frame(limit)
        row.pack(fill="x")
        tb.Label(row, text="钓").pack(side="left")
        self.minutes = tb.Spinbox(row, from_=0, to=1440, increment=15, width=6)
        self.minutes.set(presenter.cfg.game.session_minutes)
        self.minutes.pack(side="left", padx=6)
        self.minutes.bind("<Return>", lambda _e: self._save_limit())
        tb.Label(row, text="分钟后停止").pack(side="left")
        tb.Button(row, text="保存", command=self._save_limit, bootstyle="secondary").pack(
            side="left", padx=6
        )
        self.limit_note = tb.Label(row, text="", bootstyle="success")
        self.limit_note.pack(side="left", padx=6)
        self._note(limit, "填 0 表示不限时，跑到你手动停止为止。")

        # -- timeouts -----------------------------------------------------------------------
        timeouts = self._group(f, "超时（秒）")
        row = tb.Frame(timeouts)
        row.pack(fill="x")
        tb.Label(row, text="等齿轮").pack(side="left")
        self.icon_timeout = tb.Entry(row, width=5)
        self.icon_timeout.insert(0, f"{presenter.cfg.run.icon_timeout_s:g}")
        self.icon_timeout.pack(side="left", padx=(6, 20))
        tb.Label(row, text="等咬钩").pack(side="left")
        self.cast_timeout = tb.Entry(row, width=5)
        self.cast_timeout.insert(0, f"{presenter.cfg.run.cast_timeout_s:g}")
        self.cast_timeout.pack(side="left", padx=(6, 20))
        tb.Label(row, text="等收杆").pack(side="left")
        self.loot_timeout = tb.Entry(row, width=5)
        self.loot_timeout.insert(0, f"{presenter.cfg.run.loot_timeout_s:g}")
        self.loot_timeout.pack(side="left", padx=(6, 20))
        tb.Button(row, text="保存", command=self._save_timeouts, bootstyle="secondary").pack(
            side="left"
        )
        self.timeout_note = tb.Label(row, text="", bootstyle="secondary")
        self.timeout_note.pack(side="left", padx=8)
        self._note(
            timeouts,
            "等齿轮：抛竿后多久内要看到金色齿轮。等咬钩：多久没听到水花就重抛，"
            "要大于你一条鱼的最长等待，建议 45～60。等收杆：按了交互键后，鱼漂多久没消失算失手。",
        )

        # -- background fishing -------------------------------------------------------------
        background = self._group(f, "后台钓鱼")
        row = tb.Frame(background)
        row.pack(fill="x")
        self.background = tb.BooleanVar(value=presenter.cfg.run.background)
        tb.Checkbutton(
            row,
            text="我用别的窗口时也继续钓（每条鱼会抢几秒焦点）",
            variable=self.background,
            command=self._save_background,
        ).pack(side="left")
        help_icon = tb.Label(row, text="?", bootstyle="inverse-info", padding=(6, 0))
        help_icon.pack(side="left", padx=8)
        wrap = round(HELP_WRAP_PX * max(1.0, parent.winfo_fpixels("1i") / 96))  # wider on HiDPI
        ToolTip(help_icon, text=background_help(linux_hyprland()), wraplength=wrap)
        self.background_note = tb.Label(row, text="", bootstyle="secondary")
        self.background_note.pack(side="left", padx=6)

        # -- beep ---------------------------------------------------------------------------
        beep = self._group(f, "提示音")
        row = tb.Frame(beep)
        row.pack(fill="x")
        self.focus_beep = tb.BooleanVar(value=presenter.cfg.run.focus_beep)
        tb.Checkbutton(
            row,
            text="它抢焦点的瞬间响一声，提醒这几秒别打字",
            variable=self.focus_beep,
            command=self._save_beep,
        ).pack(side="left")
        self.beep_note = tb.Label(row, text="", bootstyle="secondary")
        self.beep_note.pack(side="left", padx=8)
        self._note(beep, "只在后台钓鱼时才会响。")

        # -- audio --------------------------------------------------------------------------
        audio = self._group(f, "音频（它听到的声音）")
        self.devices = presenter.audio_devices()
        if presenter.audio_follows_window:
            self.device = None
            self._note(audio, "它只听你选的那个游戏窗口的声音，别的软件不会干扰。")
        else:  # macOS: an input device carries the game's sound
            names = [d.name for d in self.devices]
            row = tb.Frame(audio)
            row.pack(fill="x")
            self.device = tb.Combobox(row, values=names, state="readonly", width=40)
            current = presenter.cfg.audio.device
            pick = next(
                (i for i, d in enumerate(self.devices) if current and current in (d.id, d.name)),
                None,
            )
            if pick is None:
                default = presenter.default_device()
                pick = self.devices.index(default) if default in self.devices else None
            if pick is not None:
                self.device.current(pick)
            self.device.pack(side="left")
            tb.Button(
                row, text="使用这个设备", command=self._save_device, bootstyle="secondary"
            ).pack(side="left", padx=6)
            self.device_note = tb.Label(row, text="", bootstyle="secondary")
            self.device_note.pack(side="left", padx=6)
            self._note(audio, "游戏声音所送往的输入设备。")

        row = tb.Frame(audio)
        row.pack(fill="x", pady=(8, 0))
        tb.Label(row, text="咬钩阈值").pack(side="left")
        self.bite = tb.Entry(row, width=6)
        self.bite.insert(0, f"{presenter.cfg.audio.bite_threshold:.2f}")
        self.bite.pack(side="left", padx=6)
        self.bite.bind("<Return>", lambda _e: self._save_bite())
        tb.Button(row, text="保存", command=self._save_bite, bootstyle="success").pack(side="left")
        self.bite_note = tb.Label(row, text="", bootstyle="secondary")
        self.bite_note.pack(side="left", padx=8)
        self._note(audio, "水花声要达到这个分数才算咬钩。听漏了就调低到 0.5 左右；误触发就调高。")

    # -- layout helpers ----------------------------------------------------------------------

    def _group(self, parent: Any, title: str) -> Any:
        import ttkbootstrap as tb

        frame = tb.Labelframe(parent, text=title, padding=(12, 8))
        frame.pack(fill="x", pady=(0, 10))
        return frame

    def _note(self, parent: Any, text: str) -> Any:
        import ttkbootstrap as tb

        label = tb.Label(parent, text=text, bootstyle="secondary", justify="left", anchor="w")
        label.pack(fill="x", pady=(4, 0))
        parent.bind(
            "<Configure>",
            lambda e, lbl=label: lbl.configure(wraplength=max(e.width - 28, 260)),
        )
        return label

    # -- actions ----------------------------------------------------------------------------

    def _save_keys(self) -> None:
        try:
            self.p.save_keys(self.cast.get(), self.interact.get(), self.quit.get(), self.lure.get())
            self.keys_note.configure(text="已保存", bootstyle="success")
        except ValueError as e:
            self.keys_note.configure(text=str(e), bootstyle="danger")

    def _save_title(self) -> None:
        try:
            name = self.p.save_window_title(self.title_entry.get())
        except ValueError as e:
            self.title_note.configure(text=str(e), bootstyle="danger")
            return
        self.frame.winfo_toplevel().title(name)
        self.title_note.configure(text=f"已改成「{name}」", bootstyle="success")

    def _pick_from_desktop(self) -> None:
        """Offer the desktop shortcuts as window names; picking one saves it straight away."""
        import tkinter as tk

        import ttkbootstrap as tb

        from wowfish.shortcuts import desktop_names

        names = desktop_names()
        if not names:
            self.title_note.configure(text="桌面上没找到快捷方式", bootstyle="danger")
            return

        top = tk.Toplevel(self.frame)
        top.title("从桌面选一个名字")
        top.transient(self.frame.winfo_toplevel())
        top.geometry("380x460")
        tb.Label(top, text="选一个你电脑上真有的软件名：", padding=(10, 8)).pack(anchor="w")

        body = tb.Frame(top, padding=(10, 0))
        body.pack(fill="both", expand=True)
        bar = tb.Scrollbar(body)
        bar.pack(side="right", fill="y")
        listing = tk.Listbox(body, yscrollcommand=bar.set, activestyle="none")
        listing.pack(side="left", fill="both", expand=True)
        bar.configure(command=listing.yview)
        for name in names:
            listing.insert("end", name)
        listing.selection_set(0)

        def take() -> None:
            picked = listing.curselection()
            if not picked:
                return
            self.title_entry.delete(0, "end")
            self.title_entry.insert(0, names[picked[0]])
            top.destroy()
            self._save_title()

        buttons = tb.Frame(top, padding=10)
        buttons.pack(fill="x")
        tb.Button(buttons, text="用这个", command=take, bootstyle="success").pack(side="right")
        tb.Button(buttons, text="取消", command=top.destroy, bootstyle="secondary").pack(
            side="right", padx=6
        )
        listing.bind("<Double-Button-1>", lambda _e: take())
        top.bind("<Return>", lambda _e: take())
        top.bind("<Escape>", lambda _e: top.destroy())

    def _save_limit(self) -> None:
        try:
            self.p.save_session_minutes(int(self.minutes.get()))
        except ValueError:
            self.limit_note.configure(text="请输入整数分钟", bootstyle="danger")
            return
        quit_key = self.p.cfg.game.quit_key
        then = f"；到点按 {quit_key} 关游戏" if quit_key else ""
        self.limit_note.configure(text=f"已保存{then}", bootstyle="success")

    def _save_timeouts(self) -> None:
        try:
            icon, cast, loot = self.p.save_timeouts(
                self.icon_timeout.get(), self.cast_timeout.get(), self.loot_timeout.get()
            )
        except ValueError as e:
            self.timeout_note.configure(text=str(e), bootstyle="danger")
            return
        self.timeout_note.configure(
            text=f"已保存 {icon:g} / {cast:g} / {loot:g} 秒", bootstyle="success"
        )

    def _save_background(self) -> None:
        on = bool(self.background.get())
        self.p.save_background(on)
        self.background_note.configure(
            text=f"已{'开启' if on else '关闭'}，下次开始生效", bootstyle="secondary"
        )

    def _save_beep(self) -> None:
        on = bool(self.focus_beep.get())
        self.p.save_focus_beep(on)
        self.beep_note.configure(
            text=f"已{'开启' if on else '关闭'}，下次开始生效", bootstyle="secondary"
        )

    def _save_device(self) -> None:
        i = self.device.current()
        if 0 <= i < len(self.devices):
            name = self.devices[i].id
            self.p.save_audio_device(name)
            self.device_note.configure(text=f"已保存 {name}", bootstyle="success")

    def _save_bite(self) -> None:
        try:
            saved = self.p.save_bite_threshold(self.bite.get())
        except ValueError as e:
            self.bite_note.configure(text=str(e), bootstyle="danger")
            return
        self.bite_note.configure(text=f"已保存 {saved:.2f}，下次开始生效", bootstyle="success")
