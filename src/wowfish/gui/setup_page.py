"""Setup tab: prerequisites, keys, time limit, audio settings."""

from __future__ import annotations

from typing import Any

from wowfish.capture import linux_hyprland
from wowfish.gui.presenter import Presenter

CHECKLIST = (
    "开始前，先在游戏里做好这几件事：\n"
    "  1. 站在水边，把「钓鱼」技能放到一个动作条按键上（就是下面的抛竿键）。\n"
    "  2. 把「与目标互动」绑到这个交互键（选项 > 按键设置 > 选中目标）。\n"
    "  3. 打开「自动拾取」（选项 > 控制）。\n"
    "  4. 聊天框输入一次 /console SoftTargetIconGameObject 1（鱼漂上会出现金色齿轮）。\n"
    "  5. 把「环境音」和「音乐」调到 0，方便听清水花声。\n"
    "  6. 可选：做一个含 /quit 的宏放到动作条上，把那个键填进「退出键」；\n"
    "     下面的时间到了之后，它会按这个键关闭游戏。\n"
    "然后到「钓鱼」页点开始。下面的设置都不是必须先配的。"
)
LURE_HINT = (
    "可选。一个类似 /use 闪光鱼饵 + /use 16 的宏，作用是给鱼竿上饵；第一次抛竿前按一次，"
    "之后鱼饵用完了再按。留空 = 不上饵。"
)

HELP_WRAP_PX = 420


def background_help(hyprland: bool) -> str:
    """What the "?" beside the background-fishing checkbox says; Hyprland gets its catch."""
    text = (
        "打开后你去用别的窗口，它也能继续钓。它听到水花声会把游戏切到最前面，按交互键，"
        "等自动拾取，再抛竿，然后把焦点还给你刚才那个窗口。每条鱼要花几秒钟；这段时间里"
        "你打进去的字会跑到游戏里去。\n\n"
        "游戏声音设置里要打开「后台播放声音」，否则它听不到水花声。游戏窗口要一直开着"
        "（不能最小化）。\n\n"
        "关掉这个选项时，只要游戏不是当前窗口，它就暂停。"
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
        self.frame = tb.Frame(parent, padding=10)
        f = self.frame
        tb.Label(f, text=CHECKLIST, justify="left").pack(anchor="w", pady=(0, 10))

        keys_row = tb.Labelframe(f, text="按键", padding=8)
        keys_row.pack(fill="x", pady=4)
        tb.Label(keys_row, text="抛竿键").grid(row=0, column=0, sticky="w")
        self.cast = tb.Entry(keys_row, width=8)
        self.cast.insert(0, presenter.cfg.game.cast_key)
        self.cast.grid(row=0, column=1, padx=6)
        tb.Label(keys_row, text="交互键").grid(row=0, column=2, sticky="w")
        self.interact = tb.Entry(keys_row, width=8)
        self.interact.insert(0, presenter.cfg.game.interact_key)
        self.interact.grid(row=0, column=3, padx=6)
        tb.Label(keys_row, text="退出键").grid(row=0, column=4, sticky="w")
        self.quit = tb.Entry(keys_row, width=8)
        self.quit.insert(0, presenter.cfg.game.quit_key)
        self.quit.grid(row=0, column=5, padx=6)
        tb.Button(keys_row, text="保存按键", command=self._save_keys, bootstyle="secondary").grid(
            row=0, column=6, padx=6
        )
        self.keys_note = tb.Label(keys_row, text="")
        self.keys_note.grid(row=0, column=7, sticky="w")
        tb.Label(keys_row, text="鱼饵键").grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.lure = tb.Entry(keys_row, width=8)
        self.lure.insert(0, presenter.cfg.game.lure_key)
        self.lure.grid(row=1, column=1, padx=6, pady=(6, 0))
        tb.Label(keys_row, text=LURE_HINT, wraplength=420, justify="left").grid(
            row=1, column=2, columnspan=6, sticky="w", pady=(6, 0)
        )

        window_row = tb.Labelframe(f, text="窗口", padding=8)
        window_row.pack(fill="x", pady=4)
        tb.Label(window_row, text="窗口名称").pack(side="left")
        self.title_entry = tb.Entry(window_row, width=22)
        self.title_entry.insert(0, presenter.cfg.game.window_title)
        self.title_entry.pack(side="left", padx=6)
        self.title_entry.bind("<Return>", lambda _e: self._save_title())
        tb.Button(window_row, text="保存", command=self._save_title, bootstyle="secondary").pack(
            side="left"
        )
        self.title_note = tb.Label(window_row, text="任务栏和 Alt-Tab 里显示的名字，改完立即生效。")
        self.title_note.pack(side="left", padx=6)

        limit = tb.Labelframe(f, text="时间限制", padding=8)
        limit.pack(fill="x", pady=4)
        tb.Label(limit, text="钓").pack(side="left")
        self.minutes = tb.Spinbox(limit, from_=0, to=1440, increment=15, width=5)
        self.minutes.set(presenter.cfg.game.session_minutes)
        self.minutes.pack(side="left", padx=6)
        self.minutes.bind("<Return>", lambda _e: self._save_limit())
        tb.Label(limit, text="分钟后停止（0 = 不限）").pack(side="left")
        tb.Button(limit, text="保存", command=self._save_limit, bootstyle="secondary").pack(
            side="left", padx=6
        )
        self.limit_note = tb.Label(limit, text="")
        self.limit_note.pack(side="left")

        background = tb.Labelframe(f, text="后台钓鱼", padding=8)
        background.pack(fill="x", pady=4)
        self.background = tb.BooleanVar(value=presenter.cfg.run.background)
        tb.Checkbutton(
            background,
            text="我用别的窗口时也继续钓（每条鱼会抢几秒焦点）",
            variable=self.background,
            command=self._save_background,
        ).pack(side="left")
        help_icon = tb.Label(background, text="?", bootstyle="inverse-info", padding=(6, 0))
        help_icon.pack(side="left", padx=8)
        wrap = round(HELP_WRAP_PX * max(1.0, parent.winfo_fpixels("1i") / 96))  # wider on HiDPI
        ToolTip(help_icon, text=background_help(linux_hyprland()), wraplength=wrap)
        self.background_note = tb.Label(background, text="")
        self.background_note.pack(side="left")

        audio = tb.Labelframe(f, text="音频（它听到的声音）", padding=8)
        audio.pack(fill="x", pady=4)
        self.devices = presenter.audio_devices()
        if presenter.audio_follows_window:
            self.device = None
            tb.Label(audio, text="它只听你选的那个游戏窗口的声音，别的软件的动静干扰不到。").grid(
                row=0, column=0, columnspan=4, sticky="w"
            )
        else:  # macOS: an input device carries the game's sound
            names = [d.name for d in self.devices]
            self.device = tb.Combobox(audio, values=names, state="readonly", width=48)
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
            self.device.grid(row=0, column=0, columnspan=3, sticky="w")
            tb.Button(
                audio, text="使用这个设备", command=self._save_device, bootstyle="secondary"
            ).grid(row=0, column=3, padx=6)
            self.device_note = tb.Label(audio, text="游戏声音所送往的输入设备。")
            self.device_note.grid(row=1, column=0, columnspan=4, sticky="w", pady=(4, 0))
        bite_row = tb.Frame(audio)
        bite_row.grid(row=3, column=0, columnspan=4, sticky="w", pady=(8, 0))
        tb.Label(bite_row, text="咬钩阈值").pack(side="left")
        self.bite = tb.Entry(bite_row, width=6)
        self.bite.insert(0, f"{presenter.cfg.audio.bite_threshold:.2f}")
        self.bite.pack(side="left", padx=6)
        self.bite.bind("<Return>", lambda _e: self._save_bite())
        tb.Button(bite_row, text="保存", command=self._save_bite, bootstyle="success").pack(
            side="left"
        )
        self.bite_note = tb.Label(
            bite_row, text="水花声至少要达到这个分数才算咬钩；听漏了就调低。"
        )
        self.bite_note.pack(side="left", padx=6)

    # -- actions ----------------------------------------------------------------------------

    def _save_keys(self) -> None:
        try:
            self.p.save_keys(self.cast.get(), self.interact.get(), self.quit.get(), self.lure.get())
            self.keys_note.configure(text="已保存")
        except ValueError as e:
            self.keys_note.configure(text=str(e))

    def _save_title(self) -> None:
        try:
            name = self.p.save_window_title(self.title_entry.get())
        except ValueError as e:
            self.title_note.configure(text=str(e))
            return
        self.frame.winfo_toplevel().title(name)
        self.title_note.configure(text=f"已改成「{name}」")

    def _save_limit(self) -> None:
        try:
            self.p.save_session_minutes(int(self.minutes.get()))
        except ValueError:
            self.limit_note.configure(text="请输入整数分钟，0 表示不限")
            return
        quit_key = self.p.cfg.game.quit_key
        then = f"；到点后它会按 {quit_key} 关闭游戏" if quit_key else ""
        self.limit_note.configure(text=f"已保存；下次开始生效{then}")

    def _save_device(self) -> None:
        i = self.device.current()
        if 0 <= i < len(self.devices):
            name = self.devices[i].id
            self.p.save_audio_device(name)
            self.device_note.configure(text=f"已保存 {name}；下次开始生效")

    def _save_background(self) -> None:
        on = bool(self.background.get())
        self.p.save_background(on)
        self.background_note.configure(
            text=f"已{'开启' if on else '关闭'}；下次开始生效"
        )

    def _save_bite(self) -> None:
        try:
            saved = self.p.save_bite_threshold(self.bite.get())
        except ValueError as e:
            self.bite_note.configure(text=str(e))
            return
        self.bite_note.configure(text=f"已保存 {saved:.2f}；下次开始生效")
