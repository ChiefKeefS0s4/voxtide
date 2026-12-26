"""Your phone as a remote control: the page with the code, and what a console does for a phone. The service itself is remote.py."""
import re
import sys
import threading
import time
import tkinter as tk
import webbrowser
from datetime import datetime

import installer
import lang
import neon
import phone_options
import phone_pages
import qr
import remote
import system
import trust
import version
from lang import t

LINES = 400  # What a phone gets to read when it opens a console.
PEOPLE = {"allow": ("allowed", True), "disallow": ("allowed", False), "op": ("op", True), "deop": ("op", False), "ban": ("banned", True), "pardon": ("banned", False)}


class PhonePage:
    """Mixed into both windows. They bring root, stage, say(), post(), show_page() and rail."""

    phone_line, phone_devices, phone_offer, phone_code, phone_view = None, (), None, None, None

    def watch_phone(self, hello=None):
        """Called once when the window is up."""
        self.phone_line = remote.Line(lambda message: self.post(lambda: self.phone_hears(message)), hello)

    def phone_hears(self, message):
        if "devices" in message:
            self.phone_devices = message["devices"]
            self.show_devices()
        if "offer" in message:
            self.phone_offer = message["offer"], message["until"]
            self.show_code()
        if "paired" in message:
            self.say(f"{message['paired']} can control your servers now.", neon.LIME)
            self.phone_offer = None
            self.show_code()
        if "line" in message:
            self.phone_offer = None
            self.show_code()
        if "trouble" in message and self.phone_open():
            self.say("Voxtide could not start the connection for your phone. A virus scanner may have stopped it. Turn it off and on again.", neon.RED, seconds=9)

    def phone_open(self):
        return self.phone_view is not None and bool(self.phone_view.winfo_exists())

    # The page

    def draw_phone(self, page, back=False):
        self.phone_view = page = neon.scroller(page)
        page.grid_columnconfigure(0, weight=1)
        now = remote.settings()
        top = tk.Frame(page, bg=neon.BG)
        top.grid(row=0, column=0, sticky="ew")
        neon.words(top, "Your phone", 28, bold=True).pack(side="left", padx=8)
        if back:
            neon.push(top, "Back", self.close_phone, "quiet", 80, 42).pack(side="right")
        neon.push(top, "Get the app", lambda: webbrowser.open(f"{version.PAGE}/blob/main/docs/{'de' if lang.NOW == 'de' else 'en'}/phone.md"), "secondary", 120, 42).pack(side="right", padx=(8, 0))
        neon.words(page, "Start and stop your servers, read the console and help your players, from the sofa or from anywhere. The app runs on iPhone and iPad.", 14, neon.TEXT_SOFT, fit=True).grid(
            row=1, column=0, sticky="ew", padx=10, pady=(4, 10))
        self.phone_on = tk.BooleanVar(value=now["on"])
        neon.LitTile(page, "Control from your phone", "Voxtide stays ready in the background, even when its windows are closed.", self.phone_on, self.switch_phone).grid(row=2, column=0, sticky="ew")
        self.phone_code = self.phone_rows = None
        if not now["on"]:
            can = neon.Rows(page, height=70)
            can.grid(row=3, column=0, sticky="ew", pady=(12, 0))
            can.configure(height=round((70 * 3 + 2) * neon.scale_of(self.root)))
            can.set([neon.Row("Start, stop and restart", "Even when the window of a server is closed.", symbol="power"), neon.Row("Read the console live", "Send commands and back up the world.", symbol="terminal"),
                     neon.Row("Help your players", "See who is online. Kick, ban and allow with a tap.", symbol="users")])
            safe = [t("Only devices that scanned your code can connect, and the connection is encrypted.")]
            if system.WINDOWS:
                safe.append(t("Windows may ask once whether Voxtide can use your network. Allow it, or your phone cannot find this PC."))
            neon.words(page, " ".join(safe), 13, neon.TEXT_SOFT, fit=True).grid(row=4, column=0, sticky="ew", padx=10, pady=(12, 0))
            return
        both = tk.Frame(page, bg=neon.BG)
        both.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        both.grid_columnconfigure(1, weight=1)
        self.phone_code = tk.Frame(both, bg=neon.BG, width=round(270 * neon.scale_of(self.root)))
        self.phone_code.grid(row=0, column=0, sticky="n", padx=(8, 22))
        side = tk.Frame(both, bg=neon.BG)
        side.grid(row=0, column=1, sticky="nsew")
        side.grid_columnconfigure(0, weight=1)
        neon.words(side, "Paired devices", 18, bold=True).grid(row=0, column=0, sticky="w", padx=8)
        self.phone_rows = neon.Rows(side, on_button=self.forget_phone, height=64, raw=True, empty="None yet. Open Voxtide on your iPhone or iPad and scan the code.")
        self.phone_rows.grid(row=1, column=0, sticky="ew", pady=(6, 14))
        neon.words(side, "When you are not at home", 18, bold=True).grid(row=2, column=0, sticky="w", padx=8)
        neon.words(side, f"At home your phone finds this PC by itself. For everywhere else, make a TCP tunnel to 127.0.0.1:{now['port']} in Playit and paste the address it gives you.", 13, neon.TEXT_SOFT,
                   fit=True).grid(row=3, column=0, sticky="ew", padx=8, pady=(4, 8))
        line = tk.Frame(side, bg=neon.BG)
        line.grid(row=4, column=0, sticky="ew", padx=4)
        self.outside_entry = neon.field(line, hint="Paste the public address here", size=14, height=42)
        self.outside_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.outside_entry.insert(0, now["outside"])
        self.outside_entry.bind("<Return>", lambda event: self.save_outside())
        neon.push(line, "Save", self.save_outside, "primary", 80, 42).pack(side="left", padx=(0, 6))
        neon.push(line, "Open tunnels", lambda: webbrowser.open("https://playit.gg/account/tunnels"), "quiet", 116, 42).pack(side="left")
        if installer.can_wake():
            self.phone_wakes = tk.BooleanVar(value=installer.wakes())
            neon.LitTile(page, "Ready after a restart", "Voxtide listens for your phone as soon as you sign in to Windows. No window opens.", self.phone_wakes, self.switch_wake).grid(row=4, column=0, sticky="ew", pady=(12, 0))
        self.show_devices()
        self.show_code()

    def redraw_phone(self):
        """Overridden where the page lies somewhere else."""
        self.built.discard("Phone")
        self.show_page("Phone")

    def switch_phone(self):
        on = self.phone_on.get()
        try:
            remote.change(on=on)
        except OSError as error:
            self.say(trust.explain(error), neon.RED)
            return
        self.phone_offer = None
        if on:
            self.phone_line.look()
        else:
            self.phone_line.send(do="quit")
        self.redraw_phone()

    def switch_wake(self):
        try:
            installer.wake(self.phone_wakes.get())
        except OSError as error:
            self.phone_wakes.set(installer.wakes())
            self.say(trust.explain(error), neon.RED)

    def show_code(self):
        """The code to scan, or what is missing for it."""
        if not self.phone_open() or self.phone_code is None or not self.phone_code.winfo_exists():
            return
        for child in self.phone_code.winfo_children():
            child.destroy()
        s = neon.scale_of(self.root)
        wide = round(250 * s)
        if self.phone_offer and time.time() < self.phone_offer[1]:
            offer, until = self.phone_offer
            self.phone_photo = neon.photo(qr.picture(offer, round(wide * neon.K)))
            label = tk.Label(self.phone_code, image=self.phone_photo, bd=0, bg="#FFFFFF", highlightthickness=round(2 * s), highlightbackground=neon.CYAN)
            label.pack()
            neon.words(self.phone_code, f"Scan this with the Voxtide app. It works once, until {datetime.fromtimestamp(until):%H:%M}.", 13, neon.TEXT_SOFT, wrap=wide).pack(anchor="w", pady=(8, 6))
            line = tk.Frame(self.phone_code, bg=neon.BG)
            line.pack(anchor="w")
            neon.push(line, "Copy as link", lambda: self.copy_offer(offer), "secondary", 116).pack(side="left", padx=(0, 6))
            neon.push(line, "New code", self.ask_offer, "quiet", 96).pack(side="left")
            self.root.after(max(1000, round((until - time.time()) * 1000) + 500), lambda: self.phone_offer and self.phone_offer[0] == offer and self.show_code())
        elif not self.phone_line.stands:
            neon.words(self.phone_code, "Getting the connection ready…", 14, neon.TEXT_SOFT, wrap=wide).pack(anchor="w", pady=20)
        elif self.phone_devices or self.phone_offer:
            neon.push(self.phone_code, "Pair a device", self.ask_offer, "primary", 150, 46).pack(anchor="w", pady=4)
        elif self.stage.current == "Phone":
            self.ask_offer()

    def ask_offer(self):
        self.phone_line.send(do="offer")

    def copy_offer(self, offer):
        self.root.clipboard_clear()
        self.root.clipboard_append(offer)
        self.say("Copied. Open the link on your own iPhone or iPad, and send it to nobody else. Whoever has it can control your servers.", neon.AMBER, seconds=9)

    def show_devices(self):
        if not self.phone_open() or self.phone_rows is None or not self.phone_rows.winfo_exists():
            return
        rows = []
        for device in self.phone_devices:
            seen = t("Connected now") if device["here"] else t(f"Last here on {lang.day(datetime.fromtimestamp(device['seen']))}") if device["seen"] else ""
            rows.append(neon.Row(device["name"], "  ·  ".join(filter(None, (device["model"], seen))), symbol="smartphone", button=t("Remove"), kind="quiet", color=neon.LIME if device["here"] else "", data=device))
        self.phone_rows.configure(height=round((64 * max(1, min(4, len(rows))) + 2) * neon.scale_of(self.root)))
        self.phone_rows.set(rows, keep=True)

    def forget_phone(self, row):
        if neon.ask(self.root, f"Remove {row.title}?", "It can no longer control your servers. To use it again, scan a new code.", ("Remove", "Cancel"), kind="danger") == 0:
            self.phone_line.send(do="forget", device=row.data["id"])

    def save_outside(self):
        address = re.sub(r"^\w+://", "", self.outside_entry.get().strip()).rstrip("/")
        if address and not re.fullmatch(r"[\w.-]+(:\d{1,5})?", address):
            self.say("That does not look like an address. It is something like name.playit.gg:12345.", neon.RED)
            return
        try:
            remote.change(outside=address)
        except OSError as error:
            self.say(trust.explain(error), neon.RED)
            return
        self.phone_offer = None
        self.show_code()
        self.say("Saved. A paired phone learns the address the next time it connects at home." if address else "Address removed.", neon.LIME, seconds=7)


class PhoneConsole(PhonePage, phone_options.PhoneOptions, phone_pages.PhonePages):
    """What only the console of a server can do for a phone."""

    phone_reads, phone_state, phone_told, notes_open = False, None, 0.0, False

    def open_phone(self):
        self.toast.hide()
        self.redraw_phone()

    def redraw_phone(self):
        page = self.stage.pages["Phone"]
        for child in page.winfo_children():
            child.destroy()
        inner = tk.Frame(page, bg=neon.BG)
        inner.pack(fill="both", expand=True, padx=(22, 20), pady=(6, 14))
        self.draw_phone(inner, back=True)
        self.stage.show("Phone")
        self.show_code()

    def close_phone(self):
        self.show_page(self.rail.choice)

    def phone_hears(self, message):
        super().phone_hears(message)
        if "line" in message:
            self.phone_reads, self.phone_state = False, None
        if message.get("watch") is False:
            self.phone_reads = False
        if "ask" in message:
            try:
                answer = self.grant(message)
            except Exception as error:  # A phone never brings a console down.
                neon.log(error)
                answer = "failed"
            if callable(answer):  # It reads many files or asks the internet, so the window goes on moving meanwhile.
                threading.Thread(target=self.answer_later, args=(message["ask"], answer), daemon=True).start()
                return
            self.answer_phone(message["ask"], answer)
            self.tell_phone(True)

    def answer_phone(self, number, answer):
        self.phone_line.send(reply=number, **(answer if isinstance(answer, dict) else dict(ok=not answer, code=answer)))

    def answer_later(self, number, work):
        try:
            answer = work()
        except Exception as error:
            neon.log(error)
            answer = "failed"
        self.answer_phone(number, answer)

    def grant(self, wish):
        """Do what the phone asks. Returns why not, as a word the phone has a sentence for, or nothing."""
        if wish.get("lang") in lang.NAMES:
            self.phone_lang = wish["lang"]
        do, busy = wish["do"], self.checking or self.backing_up or self.installing_mods
        if do == "history":
            self.phone_reads = True
            return dict(ok=True, lines=self.phone_lines(self.console_lines[-LINES:]))
        if do == "start":
            if self.process is not None:
                return ""
            if busy:
                return "busy"
            reason = remote.obstacle(self.folder)
            if not reason:
                self.root.after(1, self.start_server)
            return reason
        if do == "backup":
            if busy or self._shutdown_process is not None:
                return "busy"
            self.root.after(1, lambda: self.backup(sure=True))
            return ""
        if do == "player":
            return self.grant_player(wish)
        if do in remote.OPTIONS:
            return self.grant_option(wish)
        if self.process is None:
            return "off"
        if do == "stop":
            self.resume = False
            if self._shutdown_process is None:
                self.stop_server()
        elif do == "restart":
            self.restart_server()
        elif do == "kill":
            self.force_stop()
        elif do == "command":
            command = wish.get("text", "").lstrip("/").strip()
            return "" if command and self.dispatch_server_command(command) else "off"
        else:
            return "unknown"
        return ""

    def grant_player(self, wish):
        name, what = wish.get("name", ""), wish.get("what", "")
        if not re.fullmatch(r"[\w.*]{1,20}", name):
            return "name"
        if what == "kick":
            if not self.ready:
                return "off"
            self.dispatch_server_command(f"kick {name} {wish.get('text', '')}".strip())
        elif what in PEOPLE:
            if self.process is not None and not self.ready:
                return "busy"
            self.set_player(name, *PEOPLE[what])
        else:
            return "unknown"
        return ""

    def phone_lines(self, lines):
        return [[self.line_kind(line), t(line.strip()) if line.startswith("Press Start") else line.rstrip()[:1200]] for line in lines if line.strip()]

    def pass_lines(self, lines, fresh=False):
        """The phone reads along."""
        if self.phone_reads and self.phone_line:
            lines = self.phone_lines(self.console_lines[-LINES:] if fresh else lines)
            self.phone_line.send(**{"history" if fresh else "lines": lines})

    def tell_phone(self, now=False):
        """How the server is doing. Sent when something changes, and every few seconds while it runs."""
        if not self.phone_line or not self.phone_line.stands:
            return
        self.follow_wish()
        running = self.process is not None and self.server_started_at is not None
        state = dict(state=self.status_var.get().replace("UPDATING", "CHECKING"), players=sorted(self.online), port=self.active_port or self.get_server_port(), backup=self.backing_up,
                     slots=self.number_of("max-players", 20), most=int(self.max_ram_var.get() or 0) if self.max_ram_var.get().isdigit() else 0,
                     address=self.playit_address_var.get().strip(), near=self.lan[:1], trouble=[lang.into(self.phone_lang or lang.NOW, cause) for cause in self.causes[:3]] if self.status_var.get() == "FAILED" else [],
                     waits=self.waits, news=self.phone_news, does=["options", "pages"])
        if state != self.phone_state or now or running and time.time() - self.phone_told > 4:
            self.phone_state, self.phone_told = state, time.time()
            self.phone_line.send(state=dict(state, up=int(time.time() - self.server_started_at) if running else 0, used=system.used_by(self.process) if running else 0))

    def number_of(self, key, usual):
        value = self.read_property_value(key, str(usual)) or ""
        return int(value) if value.isdigit() else usual
