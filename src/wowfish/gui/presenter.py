"""Turns engine events into the words the console prints and the GUI shows, and owns the
engine thread. No Tk here."""

from __future__ import annotations

import queue
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

from loguru import logger

from wowfish.audio import AudioUnavailable
from wowfish import state
from wowfish.config import Config, load_config, save_config
from wowfish.engine import events as ev
from wowfish.engine.state import State
from wowfish.engine.thread import EngineThread
from wowfish.input import keys
from wowfish.vision.region import FULL, Region

PREVIEW_S = 0.2  # the Fish tab's live picture: five a second

# The state names the engine uses, in the words the GUI shows.
_STATE_CN = {
    "IDLE": "空闲",
    "CASTING": "抛竿",
    "WAIT_BITE": "等咬钩",
    "INTERACT": "收杆",
    "PAUSED": "暂停",
    "STOPPED": "已停止",
}


def state_label(name: str) -> str:
    return _STATE_CN.get(name, name)


# The audio clips the detector listens for, named as the game's own sounds.
_CLIP_CN = {
    "fishingbobber_1": "水花1",
    "fishingbobber_2": "水花2",
    "fishingbobber_3": "水花3",
    "fishbite": "咬钩声",
}


def clip_label(name: str) -> str:
    return _CLIP_CN.get(name, name)


def describe(event: ev.Event) -> str:
    """One line per event; the console and the GUI say the same thing."""
    match event:
        case ev.StateChanged(did=did, next=nxt):
            return f"{did}。{nxt}。"
        case ev.IconFound(score=score, where=(x, y)):
            return f"找到齿轮图标（{x}, {y}），分数 {score:.2f}"
        case ev.Calibrated(size=size, score=score):
            return f"量到齿轮图标 {size} px（分数 {score:.2f}）"
        case ev.IconLost():
            return "丢失齿轮图标"
        case ev.BiteHeard(clip=clip, score=score):
            return f"听到水花声（{score:.2f}，{clip_label(clip)}）"
        case ev.KeyPressed(key=key, why="cast"):
            return f"按 {key} 抛竿"
        case ev.KeyPressed(key=key, why="jump"):
            return f"按 {key} 跳一下"
        case ev.KeyPressed(key=key, why="quit"):
            return f"按 {key} 关闭游戏"
        case ev.KeyPressed(key=key, why="lure"):
            return f"按 {key} 上鱼饵"
        case ev.KeyPressed(key=key):
            return f"按 {key} 收杆"
        case ev.Caught():
            return "钓到了，鱼漂不见了"
        case ev.Timeout(what="icon", after_s=s, detail=detail) if detail:
            return f"{s:g} 秒内没找到齿轮图标：{detail}；重新抛竿"
        case ev.Timeout(what="icon", after_s=s):
            return f"{s:g} 秒内没找到齿轮图标；重新抛竿"
        case ev.Timeout(what="bite", after_s=s, detail=detail) if detail:
            return f"{s:g} 秒内没听到水花声；{detail}；重新抛竿"
        case ev.Timeout(what="bite", after_s=s):
            return f"{s:g} 秒内没听到水花声；重新抛竿"
        case ev.Listening(best_clip=clip, best_score=score, threshold=threshold):
            which = f"（{clip_label(clip)}）" if clip else ""  # no clip: everything so far was silence
            return f"目前最佳匹配 {max(score, 0.0):.2f}{which}；阈值 {threshold:.2f}"
        case ev.Timeout(after_s=s):
            return f"按了交互键 {s:g} 秒后鱼漂还在；重新抛竿"
        case ev.Paused(reason=reason):
            return f"暂停：{reason}"
        case ev.Resumed():
            return "继续"
        case ev.Stats():
            return event.as_line()
        case ev.Error(message=message):
            return f"出错：{message}"
        case ev.Stopped(reason=reason):
            return f"已停止（{reason}）"
    return type(event).__name__


@dataclass
class ScoreTrace:
    """One cast's per-clip scores for the Scores graph, from the bobber found to bite/timeout."""

    t0: float = 0.0  # engine time the bobber was found; the graph's x is t - t0
    points: list[tuple[float, dict[str, float]]] = field(default_factory=list)  # (t, peaks)
    threshold: float | None = None  # what the running detector compares against
    bite: tuple[float, str, float] | None = None  # (t, clip, score) when the bot heard it
    timed_out: bool = False
    version: int = 0  # bumped on every change, so the graph redraws only when needed


@dataclass
class View:
    state: str
    did: str
    next: str
    stats: str
    preview: ev.Preview | None  # the newest live picture; None before the first
    running: bool
    new_lines: list[str] = field(default_factory=list)
    trace: ScoreTrace = field(default_factory=ScoreTrace)


class Presenter:
    def __init__(
        self,
        *,
        build_engine: Callable[..., Any] | None = None,
    ) -> None:
        from wowfish.audio.devices import audio_follows_window
        from wowfish.engine.engine import build_engine as real_build

        self._build_engine = build_engine or real_build
        self.audio_follows_window: bool = audio_follows_window()

        self.cfg: Config = load_config()[0]
        self._failures: queue.Queue[str] = queue.Queue()  # what Start could not do
        self._thread: EngineThread | None = None
        self.state = State.IDLE.name
        self.did = "还没开始"
        self.next = "人在水边就点「开始」"
        self.stats = ev.Stats(0.0).as_line()
        self.preview: ev.Preview | None = None
        self._before_pause: tuple[str, str, str] | None = None
        self.trace = ScoreTrace()
        # Where the bot looks for the gear. Dragged on the live picture, and remembered across
        # sessions so a run does not have to be re-outlined every time.
        self.zone: Region = state.last_zone() or FULL

    # -- config -----------------------------------------------------------------------------

    def reload(self) -> None:
        self.cfg = load_config()[0]

    def save_keys(
        self, cast_key: str, interact_key: str, quit_key: str = "", lure_key: str = ""
    ) -> None:
        cast, interact = keys.normalize_key(cast_key), keys.normalize_key(interact_key)
        quit_, lure = keys.normalize_key(quit_key), keys.normalize_key(lure_key)  # "" = none
        for name in (cast, interact, *(k for k in (quit_, lure) if k)):
            if not keys.is_supported_key(name):
                raise ValueError(
                    f"不支持的按键 {name!r}：只能用字母、数字、F1-F12 或 space"
                )
        self.reload()
        game = replace(
            self.cfg.game, cast_key=cast, interact_key=interact, quit_key=quit_, lure_key=lure
        )
        save_config(replace(self.cfg, game=game))
        self.reload()

    def save_title_rotate(self, mode: str) -> None:
        """How the window title changes ("", "startup", "weekly"); used from the next launch."""
        self.reload()
        if mode != self.cfg.game.title_rotate:
            save_config(replace(self.cfg, game=replace(self.cfg.game, title_rotate=mode)))
            self.reload()

    def save_timeouts(self, icon: str, cast: str, loot: str) -> tuple[float, float, float]:
        """Check and save the three waits (seconds); the bot uses them from the next Start."""
        try:
            icon_s, cast_s, loot_s = float(icon), float(cast), float(loot)
        except ValueError:
            raise ValueError("超时必须填数字，单位是秒") from None
        for name, value in (("等齿轮", icon_s), ("等咬钩", cast_s), ("等收杆", loot_s)):
            if value <= 0:
                raise ValueError(f"{name}的时间必须大于 0")
        self.reload()
        run = replace(
            self.cfg.run,
            icon_timeout_s=icon_s,
            cast_timeout_s=cast_s,
            loot_timeout_s=loot_s,
        )
        if run != self.cfg.run:
            save_config(replace(self.cfg, run=run))
            self.reload()
        return icon_s, cast_s, loot_s

    def save_window_title(self, title: str) -> str:
        """Save the window's own title and return it, so the caller can retitle the window."""
        name = title.strip()
        if not name:
            raise ValueError("窗口名称不能为空")
        if len(name) > 80:
            raise ValueError("窗口名称最多 80 个字")
        self.reload()
        if name != self.cfg.game.window_title:
            save_config(replace(self.cfg, game=replace(self.cfg.game, window_title=name)))
            self.reload()
        return name

    def save_session_minutes(self, minutes: int) -> None:
        if minutes < 0:
            raise ValueError("时间限制只能是 0（不限）或更多分钟")
        self.reload()
        if minutes != self.cfg.game.session_minutes:  # saving rewrites the file; skip if unchanged
            save_config(replace(self.cfg, game=replace(self.cfg.game, session_minutes=minutes)))
            self.reload()

    def save_background(self, on: bool) -> None:
        """Whether the bot fishes while another window has focus; used from the next Start."""
        self.reload()
        if on != self.cfg.run.background:
            save_config(replace(self.cfg, run=replace(self.cfg.run, background=on)))
            self.reload()

    def save_focus_beep(self, on: bool) -> None:
        """Whether a short cue plays when focus is borrowed; used from the next Start."""
        self.reload()
        if on != self.cfg.run.focus_beep:
            save_config(replace(self.cfg, run=replace(self.cfg.run, focus_beep=on)))
            self.reload()

    def audio_devices(self) -> list[Any]:
        """macOS cannot capture one app, so there it is the input devices, BlackHole first
        (default). Elsewhere the bot hears the picked window's app and there is nothing to choose.
        """
        from wowfish.audio.devices import list_loopback_devices

        if self.audio_follows_window:
            return []
        try:
            return list_loopback_devices()
        except AudioUnavailable:
            return []

    def default_device(self) -> Any | None:
        """The device to preselect: a virtual one, or none at all. Never the microphone."""
        return next((d for d in self.audio_devices() if d.is_default), None)

    def save_audio_device(self, device: str) -> None:
        """macOS: the input device the game's sound is routed into ("" = BlackHole or the like)."""
        save_config(replace(self.cfg, audio=replace(self.cfg.audio, device=device)))
        self.reload()

    def save_bite_threshold(self, value: str) -> float:
        """Check and save the bite threshold typed on the Setup tab; the bot uses it from the
        next Start. Raises ValueError with a plain message when it is not a number in (0, 1]."""
        try:
            threshold = float(value)
        except ValueError:
            raise ValueError(f"{value.strip() or '空'}不是数字") from None
        if not 0.0 < threshold <= 1.0:
            raise ValueError("必须大于 0，且不超过 1")
        self.reload()
        save_config(replace(self.cfg, audio=replace(self.cfg.audio, bite_threshold=threshold)))
        self.reload()
        return threshold

    def prerequisites(self, request: bool = False) -> list[str]:
        """What blocks Start before a window is picked, in plain words; empty when the bot can
        run. Start passes `request`; the check when the window opens does not."""
        from wowfish.audio.devices import mac_device_name
        from wowfish.engine.engine import preflight_problems

        reasons = preflight_problems(request)
        if not self.audio_follows_window:
            try:
                mac_device_name(self.cfg.audio.device)
            except AudioUnavailable as e:
                reasons.append(str(e))
        return reasons

    # -- the bot ----------------------------------------------------------------------------

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def find_last_window(self) -> Any | None:
        """The window used last time, if it is open now; None means ask the user instead."""
        from wowfish.capture.choices import window_choices

        title, app = state.last_window()
        if not title:
            return None
        try:
            choices = window_choices()
        except Exception:
            return None
        for choice in choices:
            if choice.window.title == title and (not app or choice.app == app):
                return choice.window
        for choice in choices:
            if choice.window.title == title:
                return choice.window
        if app:
            for choice in choices:
                if choice.app == app:
                    return choice.window
        return None

    def start(self, window: Any) -> None:
        if self.running:
            return
        from wowfish import logfile

        logfile.open_()  # one log file per run, so a session's noise does not pile up
        self.reload()
        try:
            engine = self._build_engine(self.cfg, window, preview_s=PREVIEW_S, zone=self.zone)
        except Exception as e:
            self._failures.put(f"无法开始：{e}")
            return
        self._thread = EngineThread(engine)
        self._thread.start()
        from wowfish.capture.choices import app_name

        state.remember_window(window.title, app_name(window))
        self.state = State.IDLE.name
        self.did = "已开始"
        self.next = "准备抛竿"

    def stop(self) -> None:
        if self._thread is not None:
            self._thread.stop()

    def set_zone(self, zone: Region) -> None:
        """Look for the gear only inside `zone`; a running bot uses it from its next look."""
        self.zone = zone
        state.remember_zone(zone)
        if self._thread is not None:
            self._thread.engine.set_zone(zone)

    def shutdown(self) -> None:
        if self._thread is not None:
            self._thread.stop(timeout=3.0)
            self._thread = None

    def poll(self) -> View:
        lines: list[str] = []
        if self._thread is not None:
            q = self._thread.events
            while True:
                try:
                    event = q.get_nowait()
                except queue.Empty:
                    break
                if isinstance(event, ev.Scores):  # the graph's feed: not a log line
                    self._add_scores(event)
                    continue
                lines.append(describe(event))
                logger.debug(lines[-1])
                self._apply(event)
            newest = getattr(self._thread.engine, "preview", None)  # the live picture's slot
            if newest is not None:
                self.preview = newest
            if not self._thread.is_alive() and q.empty():
                self._thread = None
        if self.preview is not None and self.preview.scan is not None and not self.running:
            self.preview = replace(self.preview, scan=None)  # stopped mid-scan: no bar left up
        while True:
            try:
                lines.append(self._failures.get_nowait())
            except queue.Empty:
                break
        return View(
            state_label(self.state), self.did, self.next, self.stats, self.preview,
            self.running, lines, self.trace,
        )  # fmt: skip

    def _add_scores(self, event: ev.Scores) -> None:
        self.trace.points.append((event.t, event.peaks))
        self.trace.threshold = event.threshold
        self.trace.version += 1

    def _apply(self, event: ev.Event) -> None:
        match event:
            case ev.StateChanged(state=state, did=did, next=nxt):
                self.state, self.did, self.next = state.name, did, nxt
            case ev.IconFound():
                self.trace = ScoreTrace(
                    t0=event.t, threshold=self.trace.threshold, version=self.trace.version + 1
                )
            case ev.BiteHeard(clip=clip, score=score):
                self.trace.bite = (event.t, clip, score)
                self.trace.version += 1
            case ev.Timeout(what="bite"):
                self.trace.timed_out = True
                self.trace.version += 1
            case ev.Stats():
                self.stats = event.as_line()
            case ev.Paused(reason=reason):
                self._before_pause = (self.state, self.did, self.next)
                self.state, self.did, self.next = State.PAUSED.name, f"暂停：{reason}", "等待"
            case ev.Resumed(state=state):
                if self._before_pause is not None and self._before_pause[0] == state.name:
                    self.state, self.did, self.next = self._before_pause
                else:
                    self.state, self.did, self.next = state.name, "已继续", "继续钓"
                self._before_pause = None
            case ev.Stopped(reason=reason):
                self.state, self.did, self.next = State.STOPPED.name, f"已停止（{reason}）", "空闲"
            case ev.Error(message=message):
                self.did = f"出错：{message}"
