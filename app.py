"""Standalone bilingual opt-in PC workload/AI-process candidate viewer."""
from __future__ import annotations

import queue
import tkinter as tk
from tkinter import messagebox, ttk
from pathlib import Path

from pc_load import LocalMonitor, delete_history, history_path, save_history
from telemetry_plot import draw_telemetry
from alert_ui import AlertPanel
from process_control import request_graceful_close
from dark_theme import BG, BORDER, CARD, SOFT, MUTED, PURPLE, CYAN, TEXT, apply_theme, dark_text, header, metric

STRINGS = {
    "ja": {
        "title": "AI PC 負荷モニター（ローカル）", "start": "計測開始", "stop": "停止",
        "save": "履歴を保存", "delete": "保存履歴を削除", "toggle": "English",
        "overview": "PC負荷", "process": "ローカルAI候補", "history": "CPU / RAM 履歴",
        "process_head": "実行中プロセス（AI関連候補の表示。推論中との断定ではありません）",
        "candidate_only": "候補のみ",
        "process_hint": "対象を選択して終了要求。強制終了はしません。",
        "close_app": "選択アプリに終了を依頼", "close_confirm": "選択したアプリに終了を依頼しますか？未保存の作業がある場合、アプリ側で保存確認が表示されることがあります。",
        "close_result": "終了要求の結果",
        "cpu": "CPU使用率", "ram": "メモリ使用率", "disk": "ディスク使用率",
        "gpu": "GPU使用率", "temp": "CPU温度", "unavailable": "取得不可",
        "alert_warning": "注意中", "alert_critical": "重大警告",
        "off": "停止中（自動収集なし）", "on": "監視中（2秒ごと）",
        "hint": "候補はプロセス名のみから推定されます。AI推論中との断定はできません。\n"
                "PC負荷が高くてもAI使用とは判定しません。ネットワーク通信なし。",
        "nothing": "該当プロセス名は見つかりません（AI不使用の証明ではありません）。",
        "saved": "ローカルに履歴を保存しました", "deleted": "保存履歴を削除しました",
        "error": "エラー", "count": "記録数",
    },
    "en": {
        "title": "AI PC Load Monitor (local only)", "start": "Start monitoring", "stop": "Stop",
        "save": "Save history", "delete": "Delete saved history", "toggle": "日本語",
        "overview": "PC load", "process": "Local AI candidates", "history": "CPU / RAM history",
        "process_head": "Running processes (AI-related candidates are not proof of inference)",
        "candidate_only": "Candidate only",
        "process_hint": "Select an app and request a graceful close. Never force-killed.",
        "close_app": "Request app close", "close_confirm": "Ask the selected app to close? If work is unsaved, the app may ask whether to save it.",
        "close_result": "Close request result",
        "cpu": "CPU usage", "ram": "RAM usage", "disk": "Disk usage",
        "gpu": "GPU usage", "temp": "CPU temperature", "unavailable": "Unavailable",
        "alert_warning": "WARNING", "alert_critical": "CRITICAL",
        "off": "Stopped (no automatic collection)", "on": "Monitoring (every 2 seconds)",
        "hint": "Candidates are matched by process name, NOT proof that AI inference is running.\n"
                "High load never implies AI usage. No network traffic.",
        "nothing": "No known process names observed (does not prove AI is absent).",
        "saved": "History saved locally", "deleted": "Saved history deleted",
        "error": "Error", "count": "Samples",
    },
}


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        apply_theme(root, accent=PURPLE)
        self.lang = "ja"
        self.monitor = LocalMonitor(Path.home(), interval=2)
        self.pending: queue.Queue[dict] = queue.Queue()
        self.monitor.on_sample = self.pending.put
        self.last = None
        root.geometry("980x700")
        root.minsize(760, 540)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.hero_title, self.hero_subtitle = header(
            root, "●  LOCAL AI / OBSERVABILITY", "AI WORKLOAD MONITOR",
            "ローカルAI候補とPC負荷を、あなたの管理下で。", right="LOCAL  •  PRIVATE")
        self.bar = ttk.Frame(root, style="Toolbar.TFrame", padding=(14, 10))
        self.bar.pack(fill="x")
        self.buttons = {}
        for key, action in (("start", self.start), ("stop", self.stop),
                            ("save", self.save), ("delete", self.delete)):
            button = ttk.Button(self.bar, command=action, style=("Primary.TButton" if key == "start" else "Quiet.TButton" if key == "delete" else "TButton"))
            button.pack(side="left", padx=4)
            self.buttons[key] = button
        self.buttons["toggle"] = ttk.Button(self.bar, command=self.change_language, style="Quiet.TButton")
        self.buttons["toggle"].pack(side="right", padx=4)

        self.state = tk.StringVar()
        ttk.Label(root, textvariable=self.state, style="Status.TLabel", padding=(19, 4)).pack(anchor="w")
        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill="both", expand=True, padx=12, pady=8)
        self.pages = {key: ttk.Frame(self.tabs, style="Panel.TFrame", padding=15)
                      for key in ("overview", "process", "history")}
        for page in self.pages.values():
            self.tabs.add(page)
        self.alert_text = tk.StringVar(value="")
        ttk.Label(root, textvariable=self.alert_text, style="Status.TLabel",
                  padding=(19, 1)).pack(anchor="w", before=self.tabs)
        self.alert_panel = AlertPanel(root, self.tabs, "AI_PC_Monitor",
                                      lambda: self.lang, accent=PURPLE,
                                      on_status=self.alert_text.set,
                                      on_processes=lambda: self.tabs.select(self.pages["process"]))
        self.value_labels = {}
        self.name_labels = {}
        self.metric_cards = {}
        self.metric_base_value_styles = {}
        cards = ttk.Frame(self.pages["overview"], style="Panel.TFrame")
        cards.pack(fill="both", expand=True)
        for col in range(3):
            cards.columnconfigure(col, weight=1, uniform="metrics")
        for idx, key in enumerate(("cpu", "ram", "gpu", "disk", "temp", "count")):
            tile, name, value = metric(cards, key, accent=key in {"cpu", "gpu", "count"})
            tile.grid(row=idx // 3, column=idx % 3, sticky="nsew", padx=5, pady=5)
            self.name_labels[key] = name
            self.value_labels[key] = value
            self.metric_cards[key] = tile
            self.metric_base_value_styles[key] = ("AccentValue.TLabel"
                                                   if key in {"cpu", "gpu", "count"}
                                                   else "Value.TLabel")
        self.live_chart = tk.Canvas(self.pages["overview"], height=155,
                                    background=SOFT, highlightthickness=1,
                                    highlightbackground=BORDER)
        self.live_chart.pack(fill="x", pady=(11, 0))
        self.live_chart.bind("<Configure>", lambda event: self.draw_live_chart())
        self.notice = ttk.Label(self.pages["overview"], wraplength=800,
                                justify="left", style="PanelText.TLabel")
        self.notice.pack(anchor="w", pady=(12, 0))
        self.process_head = ttk.Label(self.pages["process"], style="PanelText.TLabel")
        self.process_head.pack(anchor="w", pady=(2, 8))
        process_holder = ttk.Frame(self.pages["process"], style="Panel.TFrame")
        process_holder.pack(fill="both", expand=True)
        self.candidates = ttk.Treeview(process_holder,
            columns=("pid", "memory", "name", "status"), show="headings",
            height=6, selectmode="browse")
        for column, label, width in (("pid", "PID", 80), ("memory", "RAM (MiB)", 120),
                                     ("name", "Process", 300), ("status", "Status", 190)):
            self.candidates.heading(column, text=label)
            self.candidates.column(column, width=width,
                                   anchor="e" if column in {"pid", "memory"} else "w")
        process_scroll = ttk.Scrollbar(process_holder, orient="vertical",
                                       command=self.candidates.yview)
        self.candidates.configure(yscrollcommand=process_scroll.set)
        self.candidates.pack(side="left", fill="both", expand=True)
        process_scroll.pack(side="right", fill="y")
        self.process_hint = ttk.Label(self.pages["process"], style="PanelText.TLabel")
        self.process_hint.pack(anchor="w", pady=(6, 4))
        self.close_process_button = ttk.Button(self.pages["process"],
            command=self.close_selected_process, style="Quiet.TButton")
        self.close_process_button.pack(anchor="e")
        self.chart = tk.Canvas(self.pages["history"], background=SOFT,
                               highlightthickness=1, highlightbackground=BORDER)
        self.chart.pack(fill="both", expand=True)
        self.chart.bind("<Configure>", lambda e: self.draw_chart())
        self.translate()
        root.after(250, self.poll)

    def w(self, key):
        return STRINGS[self.lang][key]

    def translate(self):
        self.root.title(self.w("title"))
        self.hero_subtitle.configure(text=("ローカルAI候補とPC負荷を、あなたの管理下で。" if self.lang == "ja" else "Spot AI-related candidates. Keep control local."))
        for key, button in self.buttons.items():
            button.configure(text=self.w(key))
        for key, page in self.pages.items():
            self.tabs.tab(page, text=self.w(key))
        for key, name in self.name_labels.items():
            name.configure(text=self.w(key))
        self.candidates.heading("pid", text="PID")
        self.candidates.heading("memory", text=("メモリ (MiB)" if self.lang == "ja" else "RAM (MiB)"))
        self.candidates.heading("name", text=("プロセス名" if self.lang == "ja" else "Process"))
        self.candidates.heading("status", text=("AI関連候補" if self.lang == "ja" else "AI status"))
        self.notice.configure(text=self.w("hint"))
        self.process_head.configure(text=self.w("process_head"))
        self.process_hint.configure(text=self.w("process_hint"))
        self.close_process_button.configure(text=self.w("close_app"))
        self.alert_panel.refresh_locale()
        self.refresh()

    def change_language(self):
        self.lang = "en" if self.lang == "ja" else "ja"
        self.translate()

    def start(self):
        self.alert_panel.engine.clear_runtime()
        self.monitor.start()
        self.refresh()

    def stop(self):
        self.monitor.stop()
        self.alert_panel.engine.clear_runtime()
        self.refresh()

    def refresh(self):
        active = bool(self.monitor.worker and self.monitor.worker.is_alive())
        self.state.set(self.w("on") if active else self.w("off"))
        self.buttons["start"].configure(state="disabled" if active else "normal")
        self.buttons["stop"].configure(state="normal" if active else "disabled")
        d = self.last or {}
        for key, field in (("cpu", "cpu_percent"), ("ram", "ram_percent"),
                           ("disk", "disk_percent"), ("gpu", "gpu_percent")):
            value = d.get(field)
            self.value_labels[key].configure(
                text=(f"{value:.1f} %" if isinstance(value, (float, int))
                      else self.w("unavailable")))
        self.value_labels["temp"].configure(text=self.w("unavailable"))
        self.value_labels["count"].configure(text=str(len(self.monitor.history)))
        self.update_alert_visuals()
        detected = {item.get("pid") for item in d.get("local_ai_related_process_candidates", [])}
        selected = self.candidates.selection()
        keep = selected[0] if selected else None
        self.candidates.delete(*self.candidates.get_children())
        for index, process in enumerate(d.get("top_processes", [])):
            pid, created = process.get("pid"), process.get("create_time")
            if pid is None or int(pid) <= 4 or created is None:
                continue
            mib = (process.get("memory_bytes") or 0) / 1048576
            status = self.w("candidate_only") if pid in detected else "—"
            self.candidates.insert("", "end", iid=f"{pid}-{int(float(created) * 1000)}",
                values=(pid, f"{mib:.1f}", process.get("name", ""), status),
                tags=(f"{pid}|{created}|{process.get('name', '')}",))
        if keep and self.candidates.exists(keep):
            self.candidates.selection_set(keep)
        self.draw_chart()
        self.draw_live_chart()

    def update_alert_visuals(self):
        severities = self.alert_panel.active_metric_severities()
        for key, card in self.metric_cards.items():
            caption = self.name_labels[key]
            value = self.value_labels[key]
            level = severities.get(key)
            if level not in {"warning", "critical"}:
                card.configure(style="Card.TFrame")
                caption.configure(text=self.w(key), style="Caption.TLabel")
                value.configure(style=self.metric_base_value_styles[key])
                continue
            label = self.w("alert_warning" if level == "warning" else "alert_critical")
            card.configure(style=f"{level.title()}.Card.TFrame")
            caption.configure(text=f"{self.w(key)}  •  {label}",
                              style=f"{level.title()}.Caption.TLabel")
            value.configure(style=f"{level.title()}.Value.TLabel")

    def close_selected_process(self):
        selected = self.candidates.selection()
        if not selected:
            return
        row = self.candidates.item(selected[0])
        pid, created, name = row["tags"][0].split("|", 2)
        if not messagebox.askyesno(self.w("close_result"),
                                   f"{name} (PID {pid})\n\n{self.w('close_confirm')}", parent=self.root):
            return
        status, detail = request_graceful_close(int(pid), name, float(created))
        if status == "closed":
            self.candidates.delete(selected[0])
        messagebox.showinfo(self.w("close_result"), detail, parent=self.root)

    def draw_live_chart(self):
        draw_telemetry(self.live_chart, self.monitor.history,
                       empty_label=("計測開始後に推移を表示します" if self.lang == "ja"
                                    else "Start monitoring to see the trend"))

    def draw_chart(self):
        self.chart.delete("all")
        width = max(self.chart.winfo_width(), 100)
        height = max(self.chart.winfo_height(), 100)
        left, top, right, bottom = 50, 18, width - 20, height - 35
        self.chart.create_rectangle(left, top, right, bottom, outline=BORDER)
        for level in (25, 50, 75):
            y = bottom - (bottom - top) * level / 100
            self.chart.create_line(left, y, right, y, fill=BORDER, dash=(3, 7))
        history = list(self.monitor.history)[-120:]
        if not history:
            return
        for field, color in (("cpu_percent", CYAN), ("ram_percent", PURPLE)):
            pts = []
            for idx, sample in enumerate(history):
                val = sample.get(field)
                if isinstance(val, (int, float)):
                    x = left + (right - left) * idx / max(1, len(history) - 1)
                    y = bottom - (bottom - top) * max(0, min(100, val)) / 100
                    pts.extend((x, y))
            if len(pts) >= 4:
                self.chart.create_line(*pts, fill=color, width=2)
            elif len(pts) == 2:
                self.chart.create_oval(pts[0] - 2, pts[1] - 2, pts[0] + 2, pts[1] + 2,
                                       fill=color)
        self.chart.create_text(left + 80, height - 15, text="CPU", fill=CYAN)
        self.chart.create_text(left + 170, height - 15, text="RAM", fill=PURPLE)
        self.chart.create_text(left - 20, top, text="100%", fill=MUTED)
        self.chart.create_text(left - 20, bottom, text="0%", fill=MUTED)

    def poll(self):
        changed = False
        try:
            while True:
                self.last = self.pending.get_nowait()
                if self.monitor.worker and self.monitor.worker.is_alive():
                    self.alert_panel.on_sample(self.last)
                changed = True
        except queue.Empty:
            pass
        if changed:
            self.refresh()
        if self.monitor.errors:
            self.stop()
            messagebox.showerror(self.w("error"), self.monitor.errors.popleft())
        self.root.after(250, self.poll)

    def save(self):
        try:
            path = save_history(list(self.monitor.history))
            messagebox.showinfo(self.w("save"), self.w("saved") + "\n" + str(path))
        except (OSError, ValueError) as exc:
            messagebox.showerror(self.w("error"), str(exc))

    def delete(self):
        try:
            delete_history()
            messagebox.showinfo(self.w("delete"), self.w("deleted"))
        except (OSError, ValueError) as exc:
            messagebox.showerror(self.w("error"), str(exc))

    def close(self):
        self.monitor.stop()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
