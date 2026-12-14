import ctypes
import json
import os
import re
import subprocess
import sys
import tkinter as tk
from tkinter import ttk, messagebox

APP_NAME = "DNS Changer"
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "dns_config.json")

DNS_PRESETS = {
    "Cloudflare": ("1.1.1.1", "1.0.0.1"),
    "Google": ("8.8.8.8", "8.8.4.4"),
    "Quad9": ("9.9.9.9", "149.112.112.112"),
    "AdGuard": ("94.140.14.14", "94.140.15.15"),
    "OpenDNS": ("208.67.222.222", "208.67.220.220"),
}


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def run_as_admin():
    if is_admin():
        return
    params = " ".join(f'"{arg}"' for arg in sys.argv)
    try:
        ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, params, None, 1
        )
    except Exception as e:
        messagebox.showerror(APP_NAME, f"Administrator permission was not granted.\n\n{e}")
    sys.exit(0)


def run_command(args):
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=subprocess.CREATE_NO_WINDOW
    )


def get_adapters():
    # netsh is built into Windows and does not require third-party packages.
    result = run_command(["netsh", "interface", "show", "interface"])
    adapters = []

    for line in result.stdout.splitlines():
        line = line.strip()
        if not line or line.lower().startswith("admin state"):
            continue
        if set(line) <= {"-"}:
            continue

        # Columns are separated by variable whitespace.
        parts = re.split(r"\s{2,}", line)
        if len(parts) >= 4:
            admin_state, state, interface_type, name = parts[0:4]
            if name and name.lower() not in ("interface name",):
                adapters.append({
                    "name": name.strip(),
                    "state": state.strip(),
                    "type": interface_type.strip(),
                    "admin": admin_state.strip(),
                })

    # Fallback parser for unusual localized output.
    if not adapters:
        result = run_command(["powershell", "-NoProfile", "-Command",
                              "Get-NetAdapter | Select-Object -ExpandProperty Name"])
        for line in result.stdout.splitlines():
            name = line.strip()
            if name:
                adapters.append({"name": name, "state": "", "type": "", "admin": ""})

    return adapters


def valid_ipv4(value):
    parts = value.strip().split(".")
    if len(parts) != 4:
        return False
    try:
        return all(0 <= int(x) <= 255 for x in parts)
    except ValueError:
        return False


def get_dns(adapter):
    # PowerShell gives reliable DNS server information on modern Windows.
    ps = (
        "Get-DnsClientServerAddress -InterfaceAlias "
        + "'" + adapter.replace("'", "''") + "' -AddressFamily IPv4 "
        "| Select-Object -ExpandProperty ServerAddresses"
    )
    result = run_command(["powershell", "-NoProfile", "-Command", ps])
    values = [x.strip() for x in result.stdout.splitlines() if valid_ipv4(x.strip())]
    return values


class DNSChangerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("620x500")
        self.resizable(False, False)
        self.configure(bg="#101114")

        self.adapters = []
        self.adapter_names = []

        self.preset_var = tk.StringVar(value="Cloudflare")
        self.primary_var = tk.StringVar(value="1.1.1.1")
        self.secondary_var = tk.StringVar(value="1.0.0.1")
        self.adapter_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready")

        self.setup_style()
        self.build_ui()
        self.refresh_adapters()

    def setup_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "TCombobox",
            fieldbackground="#1a1c21",
            background="#1a1c21",
            foreground="#ffffff",
            arrowcolor="#ffffff",
            bordercolor="#33363d",
            lightcolor="#33363d",
            darkcolor="#33363d",
            padding=8
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", "#1a1c21")],
            foreground=[("readonly", "#ffffff")]
        )

    def label(self, parent, text, size=10, bold=False):
        return tk.Label(
            parent, text=text, bg="#101114", fg="#d9dce3",
            font=("Segoe UI", size, "bold" if bold else "normal")
        )

    def build_ui(self):
        tk.Label(
            self, text="DNS CHANGER", bg="#101114", fg="#ffffff",
            font=("Segoe UI", 22, "bold")
        ).pack(pady=(25, 2))

        tk.Label(
            self, text="Windows IPv4 DNS Manager", bg="#101114", fg="#858b98",
            font=("Segoe UI", 10)
        ).pack(pady=(0, 22))

        card = tk.Frame(self, bg="#17191e", highlightbackground="#292c33",
                        highlightthickness=1)
        card.pack(fill="both", expand=True, padx=28, pady=(0, 24))

        self.label(card, "NETWORK ADAPTER", bold=True).pack(anchor="w", padx=22, pady=(20, 6))

        row = tk.Frame(card, bg="#17191e")
        row.pack(fill="x", padx=22)

        self.adapter_combo = ttk.Combobox(
            row, textvariable=self.adapter_var, state="readonly", width=48
        )
        self.adapter_combo.pack(side="left", fill="x", expand=True)
        self.adapter_combo.bind("<<ComboboxSelected>>", self.on_adapter_changed)

        tk.Button(
            row, text="↻", command=self.refresh_adapters,
            bg="#252830", fg="#ffffff", activebackground="#30343d",
            activeforeground="#ffffff", relief="flat", font=("Segoe UI", 12, "bold"),
            width=4, cursor="hand2"
        ).pack(side="left", padx=(8, 0))

        self.label(card, "DNS PRESET", bold=True).pack(anchor="w", padx=22, pady=(18, 6))

        self.preset_combo = ttk.Combobox(
            card, textvariable=self.preset_var,
            values=list(DNS_PRESETS.keys()) + ["Custom"],
            state="readonly", width=48
        )
        self.preset_combo.pack(fill="x", padx=22)
        self.preset_combo.bind("<<ComboboxSelected>>", self.on_preset_changed)

        dns_frame = tk.Frame(card, bg="#17191e")
        dns_frame.pack(fill="x", padx=22, pady=(18, 0))

        for col, title in enumerate(("PRIMARY DNS", "SECONDARY DNS")):
            tk.Label(
                dns_frame, text=title, bg="#17191e", fg="#858b98",
                font=("Segoe UI", 8, "bold")
            ).grid(row=0, column=col, sticky="w", padx=(0 if col == 0 else 10, 0))

        self.primary_entry = tk.Entry(
            dns_frame, textvariable=self.primary_var, bg="#1a1c21", fg="#ffffff",
            insertbackground="#ffffff", relief="flat", font=("Consolas", 11)
        )
        self.primary_entry.grid(row=1, column=0, sticky="ew", pady=(5, 0))

        self.secondary_entry = tk.Entry(
            dns_frame, textvariable=self.secondary_var, bg="#1a1c21", fg="#ffffff",
            insertbackground="#ffffff", relief="flat", font=("Consolas", 11)
        )
        self.secondary_entry.grid(row=1, column=1, sticky="ew", padx=(10, 0), pady=(5, 0))

        dns_frame.columnconfigure(0, weight=1)
        dns_frame.columnconfigure(1, weight=1)

        tk.Label(
            card, text="CURRENT DNS", bg="#17191e", fg="#858b98",
            font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", padx=22, pady=(18, 4))

        self.current_label = tk.Label(
            card, text="Select an adapter", bg="#17191e", fg="#bfc4cf",
            font=("Consolas", 9), anchor="w"
        )
        self.current_label.pack(fill="x", padx=22)

        buttons = tk.Frame(card, bg="#17191e")
        buttons.pack(fill="x", padx=22, pady=(18, 8))

        tk.Button(
            buttons, text="APPLY DNS", command=self.apply_dns,
            bg="#ffffff", fg="#101114", activebackground="#dddddd",
            relief="flat", font=("Segoe UI", 10, "bold"), cursor="hand2",
            padx=18, pady=9
        ).pack(side="left")

        tk.Button(
            buttons, text="RESET TO AUTOMATIC", command=self.reset_dns,
            bg="#252830", fg="#ffffff", activebackground="#30343d",
            activeforeground="#ffffff", relief="flat",
            font=("Segoe UI", 10, "bold"), cursor="hand2",
            padx=15, pady=9
        ).pack(side="left", padx=(10, 0))

        tk.Label(
            card, textvariable=self.status_var, bg="#17191e", fg="#858b98",
            font=("Segoe UI", 9)
        ).pack(anchor="w", padx=22, pady=(4, 18))

    def refresh_adapters(self):
        self.adapters = get_adapters()
        self.adapter_names = [a["name"] for a in self.adapters]
        self.adapter_combo["values"] = self.adapter_names

        if self.adapter_names:
            # Prefer a connected adapter.
            selected = next(
                (a["name"] for a in self.adapters
                 if a["state"].lower() in ("connected", "up")),
                self.adapter_names[0]
            )
            self.adapter_var.set(selected)
            self.on_adapter_changed()
            self.status_var.set(f"Found {len(self.adapter_names)} network adapter(s).")
        else:
            self.adapter_var.set("")
            self.current_label.config(text="No network adapter found.")
            self.status_var.set("No network adapter found.")

    def on_adapter_changed(self, event=None):
        adapter = self.adapter_var.get()
        if not adapter:
            return
        dns = get_dns(adapter)
        self.current_label.config(
            text=", ".join(dns) if dns else "Automatic / DNS not detected"
        )

    def on_preset_changed(self, event=None):
        preset = self.preset_var.get()
        if preset in DNS_PRESETS:
            self.primary_var.set(DNS_PRESETS[preset][0])
            self.secondary_var.set(DNS_PRESETS[preset][1])

    def validate(self):
        p = self.primary_var.get().strip()
        s = self.secondary_var.get().strip()
        if not valid_ipv4(p):
            messagebox.showwarning(APP_NAME, "Primary DNS is not a valid IPv4 address.")
            return None
        if s and not valid_ipv4(s):
            messagebox.showwarning(APP_NAME, "Secondary DNS is not a valid IPv4 address.")
            return None
        return p, s

    def apply_dns(self):
        adapter = self.adapter_var.get()
        if not adapter:
            messagebox.showwarning(APP_NAME, "Please select a network adapter.")
            return

        values = self.validate()
        if not values:
            return

        primary, secondary = values
        r1 = run_command([
            "netsh", "interface", "ipv4", "set", "dnsservers",
            f"name={adapter}", "static", primary, "primary", "no"
        ])

        if r1.returncode != 0:
            messagebox.showerror(
                APP_NAME,
                "Could not set the primary DNS.\n\n" + (r1.stderr or r1.stdout)
            )
            return

        if secondary:
            r2 = run_command([
                "netsh", "interface", "ipv4", "add", "dnsservers",
                f"name={adapter}", secondary, "index=2", "no"
            ])
            if r2.returncode != 0:
                messagebox.showerror(
                    APP_NAME,
                    "Primary DNS was set, but secondary DNS could not be added.\n\n"
                    + (r2.stderr or r2.stdout)
                )
                self.on_adapter_changed()
                return

        self.on_adapter_changed()
        self.status_var.set(f"DNS applied: {primary}" + (f" / {secondary}" if secondary else ""))
        messagebox.showinfo(APP_NAME, "DNS settings applied successfully.")

    def reset_dns(self):
        adapter = self.adapter_var.get()
        if not adapter:
            messagebox.showwarning(APP_NAME, "Please select a network adapter.")
            return

        r = run_command([
            "netsh", "interface", "ipv4", "set", "dnsservers",
            f"name={adapter}", "dhcp"
        ])

        if r.returncode != 0:
            messagebox.showerror(
                APP_NAME,
                "Could not reset DNS to automatic.\n\n" + (r.stderr or r.stdout)
            )
            return

        self.on_adapter_changed()
        self.status_var.set("DNS reset to automatic (DHCP).")
        messagebox.showinfo(APP_NAME, "DNS has been reset to automatic (DHCP).")


if __name__ == "__main__":
    run_as_admin()
    app = DNSChangerApp()
    app.mainloop()
