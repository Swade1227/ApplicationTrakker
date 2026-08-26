#!/usr/bin/env python3
"""
Job Application Tracker
Run with: python3 job_tracker.py
Data saved to ~/job_tracker_data.json
"""

import tkinter as tk
from tkinter import messagebox
import json
import os
from datetime import datetime

DATA_FILE = os.path.expanduser("~/job_tracker_data.json")

TAGS = ["Interviewed", "Applied", "Rejected"]

STATUS_CONFIG = {
    "Interviewed": {"bg": "#F59E0B", "fg": "#FFFFFF"},
    "Applied":     {"bg": "#3B82F6", "fg": "#FFFFFF"},
    "Rejected":    {"bg": "#EF4444", "fg": "#FFFFFF"},
}

PALETTE = {
    "bg":        "#F8F9FA",
    "card":      "#FFFFFF",
    "border":    "#E2E8F0",
    "text":      "#1E293B",
    "subtext":   "#64748B",
    "hover":     "#F1F5F9",
    "selected":  "#EFF6FF",
    "accent":    "#3B82F6",
    "statusbar": "#1E293B",
    "sidebar":   "#1E293B",
}


def migrate_entry(entry):
    """Migrate old single 'status' string to a 'tags' list."""
    if "tags" not in entry:
        old = entry.get("status", "")
        if old in ("Interested", "Interviewed"):
            old = "Interviewed"
        entry["tags"] = [old] if old in STATUS_CONFIG else []
    return entry


def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r") as f:
                raw = json.load(f)
            return [migrate_entry(e) for e in raw]
        except (json.JSONDecodeError, IOError):
            return []
    return []


def save_data(entries):
    with open(DATA_FILE, "w") as f:
        json.dump(entries, f, indent=2)


def parse_date_input(raw):
    """Try several formats. Returns (display_str, sort_str) or raises ValueError."""
    raw = raw.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%B %d, %Y", "%b %d, %Y", "%m-%d-%Y"):
        try:
            dt = datetime.strptime(raw, fmt)
            return dt.strftime("%b %d, %Y"), dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    raise ValueError(f"Unrecognised date: {raw}")


class DateEntry(tk.Frame):
    """A simple date entry widget with MM / DD / YYYY spinners."""

    def __init__(self, parent, initial_date=None, **kwargs):
        super().__init__(parent, bg=PALETTE["card"], **kwargs)

        now = datetime.now()
        if initial_date:
            try:
                dt = datetime.strptime(initial_date, "%Y-%m-%d")
            except ValueError:
                dt = now
        else:
            dt = now

        vcmd_2 = (self.register(lambda s: len(s) <= 2 and (s == "" or s.isdigit())), "%P")
        vcmd_4 = (self.register(lambda s: len(s) <= 4 and (s == "" or s.isdigit())), "%P")

        def spinner(width, from_, to, init, vcmd):
            var = tk.StringVar(value=str(init).zfill(width))
            sb = tk.Spinbox(self, from_=from_, to=to, textvariable=var,
                            width=width, font=("SF Pro Text", 12),
                            relief="flat", bd=0, bg="white", fg=PALETTE["text"],
                            insertbackground=PALETTE["text"],
                            highlightbackground=PALETTE["border"],
                            highlightthickness=1, highlightcolor=PALETTE["accent"],
                            validate="key", validatecommand=vcmd,
                            buttonbackground=PALETTE["border"], wrap=True)
            sb.pack(side="left")
            return var

        self.month_var = spinner(2, 1, 12, dt.month, vcmd_2)
        tk.Label(self, text="/", bg=PALETTE["card"], fg=PALETTE["subtext"],
                 font=("SF Pro Text", 13)).pack(side="left", padx=2)
        self.day_var = spinner(2, 1, 31, dt.day, vcmd_2)
        tk.Label(self, text="/", bg=PALETTE["card"], fg=PALETTE["subtext"],
                 font=("SF Pro Text", 13)).pack(side="left", padx=2)
        self.year_var = spinner(4, 2000, 2099, dt.year, vcmd_4)

    def get(self):
        """Return (display_str, sort_str) or raise ValueError."""
        raw = f"{self.month_var.get()}/{self.day_var.get()}/{self.year_var.get()}"
        return parse_date_input(raw)


class JobTrackerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Job Tracker")
        self.root.geometry("980x680")
        self.root.minsize(800, 520)
        self.root.configure(bg=PALETTE["bg"])

        self.entries = load_data()
        self.filter_tag = None
        self.selected_id = None
        self.mode = "empty"
        self.editing_id = None

        self._build_static_ui()
        self._refresh_list()
        self._update_status_bar()
        self._render_right_panel()

    # STATIC UI

    def _build_static_ui(self):
        toolbar = tk.Frame(self.root, bg=PALETTE["sidebar"], height=52)
        toolbar.pack(fill="x", side="top")
        toolbar.pack_propagate(False)

        tk.Label(toolbar, text="Job Tracker", bg=PALETTE["sidebar"],
                 fg="#FFFFFF", font=("SF Pro Display", 15, "bold")
                 ).place(relx=0.5, rely=0.5, anchor="center")

        new_btn = tk.Label(toolbar, text="+ New Entry", bg="#16A34A", fg="white",
                           font=("SF Pro Text", 12, "bold"), padx=12, pady=6,
                           cursor="pointinghand")
        new_btn.pack(side="right", padx=(0, 14), pady=10)
        new_btn.bind("<Button-1>", lambda e: self._start_new_entry())

        exit_btn = tk.Label(toolbar, text="Exit", bg="#DC2626", fg="white",
                            font=("SF Pro Text", 12, "bold"), padx=12, pady=6,
                            cursor="pointinghand")
        exit_btn.pack(side="left", padx=(8, 0), pady=10)
        exit_btn.bind("<Button-1>", lambda e: self.root.quit())

        filter_bar = tk.Frame(self.root, bg=PALETTE["bg"])
        filter_bar.pack(fill="x", padx=16, pady=8)

        self.filter_btns = {}
        filters = [("All", None)] + [(t, t) for t in TAGS]
        for label, val in filters:
            btn = tk.Button(filter_bar, text=label,
                            command=lambda v=val: self._set_filter(v),
                            font=("SF Pro Text", 11), relief="flat",
                            padx=12, pady=4, bd=0, cursor="pointinghand")
            btn.pack(side="left", padx=2)
            self.filter_btns[val] = btn
        self._style_filter_btns()

        main = tk.Frame(self.root, bg=PALETTE["bg"])
        main.pack(fill="both", expand=True, padx=16)

        list_frame = tk.Frame(main, bg=PALETTE["bg"], width=360)
        list_frame.pack(side="left", fill="y", padx=(0, 10))
        list_frame.pack_propagate(False)

        self.list_canvas = tk.Canvas(list_frame, bg=PALETTE["bg"],
                                     highlightthickness=0, bd=0)
        scrollbar = tk.Scrollbar(list_frame, orient="vertical",
                                 command=self.list_canvas.yview)
        self.list_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.list_canvas.pack(side="left", fill="both", expand=True)

        self.list_inner = tk.Frame(self.list_canvas, bg=PALETTE["bg"])
        self.list_window = self.list_canvas.create_window(
            (0, 0), window=self.list_inner, anchor="nw")
        self.list_inner.bind("<Configure>", lambda e: self.list_canvas.configure(
            scrollregion=self.list_canvas.bbox("all")))
        self.list_canvas.bind("<Configure>", lambda e: self.list_canvas.itemconfig(
            self.list_window, width=e.width))
        self.list_canvas.bind_all("<MouseWheel>", lambda e: self.list_canvas.yview_scroll(
            int(-1 * (e.delta / 120)), "units"))

        self.right_panel = tk.Frame(main, bg=PALETTE["card"], relief="flat",
                                    highlightbackground=PALETTE["border"],
                                    highlightthickness=1)
        self.right_panel.pack(side="left", fill="both", expand=True)

        status_bar = tk.Frame(self.root, bg=PALETTE["statusbar"], height=30)
        status_bar.pack(fill="x", side="bottom")
        status_bar.pack_propagate(False)
        self.status_label = tk.Label(status_bar, text="", bg=PALETTE["statusbar"],
                                     fg="#94A3B8", font=("SF Mono", 10))
        self.status_label.pack(side="left", padx=14, pady=5)

    # LEFT LIST

    def _refresh_list(self):
        for w in self.list_inner.winfo_children():
            w.destroy()

        filtered = [e for e in self.entries
                    if self.filter_tag is None or self.filter_tag in e.get("tags", [])]
        # Sort newest first by date_sort (YYYY-MM-DD), fallback to empty string
        filtered.sort(key=lambda e: e.get("date_sort", ""), reverse=True)

        if not filtered:
            tk.Label(self.list_inner, text="No entries yet.\nClick '+ New Entry' to start.",
                     bg=PALETTE["bg"], fg=PALETTE["subtext"],
                     font=("SF Pro Text", 12), justify="center").pack(pady=40)
            return

        # Group by month/year header
        last_month = None
        for entry in filtered:
            sort_key = entry.get("date_sort", "")
            try:
                month_label = datetime.strptime(sort_key, "%Y-%m-%d").strftime("%B %Y")
            except ValueError:
                month_label = "Unknown Date"

            if month_label != last_month:
                tk.Label(self.list_inner, text=month_label, bg=PALETTE["bg"],
                         fg=PALETTE["subtext"], font=("SF Pro Text", 10, "bold"),
                         anchor="w").pack(fill="x", padx=4, pady=(10, 2))
                last_month = month_label

            self._build_list_card(entry)

    def _build_list_card(self, entry):
        eid = entry["id"]
        is_sel = (eid == self.selected_id)
        card_bg = PALETTE["selected"] if is_sel else PALETTE["card"]

        card = tk.Frame(self.list_inner, bg=card_bg, pady=10, padx=12,
                        cursor="pointinghand",
                        highlightbackground=PALETTE["border"], highlightthickness=1)
        card.pack(fill="x", pady=(0, 4))

        badge_frame = tk.Frame(card, bg=card_bg)
        badge_frame.grid(row=0, column=0, sticky="w")

        tags = entry.get("tags", [])
        all_widgets = [card, badge_frame]

        for tag in tags:
            cfg = STATUS_CONFIG.get(tag, {"bg": "#94A3B8", "fg": "#FFFFFF"})
            b = tk.Label(badge_frame, text=f"  {tag}  ", bg=cfg["bg"], fg=cfg["fg"],
                         font=("SF Pro Text", 9, "bold"), padx=4, pady=1)
            b.pack(side="left", padx=(0, 3))
            all_widgets.append(b)

        date_lbl = tk.Label(card, text=entry.get("date", ""), bg=card_bg,
                            fg=PALETTE["subtext"], font=("SF Mono", 9))
        date_lbl.grid(row=0, column=1, sticky="e", padx=(8, 0))
        all_widgets.append(date_lbl)

        company_lbl = tk.Label(card, text=entry.get("company", ""), bg=card_bg,
                               fg=PALETTE["text"], font=("SF Pro Display", 13, "bold"), anchor="w")
        company_lbl.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        all_widgets.append(company_lbl)

        role_lbl = tk.Label(card, text=entry.get("role", ""), bg=card_bg,
                            fg=PALETTE["subtext"], font=("SF Pro Text", 11), anchor="w")
        role_lbl.grid(row=2, column=0, columnspan=2, sticky="ew")
        all_widgets.append(role_lbl)

        card.columnconfigure(1, weight=1)

        for widget in all_widgets:
            widget.bind("<Button-1>", lambda e, i=eid: self._select_entry(i))

    # RIGHT PANEL

    def _clear_right_panel(self):
        for w in self.right_panel.winfo_children():
            w.destroy()

    def _render_right_panel(self):
        self._clear_right_panel()
        if self.mode == "empty":
            tk.Label(self.right_panel, text="Select an entry\nto view details",
                     bg=PALETTE["card"], fg=PALETTE["subtext"],
                     font=("SF Pro Text", 13), justify="center"
                     ).place(relx=0.5, rely=0.5, anchor="center")
        elif self.mode == "view":
            entry = next((e for e in self.entries if e["id"] == self.selected_id), None)
            if entry:
                self._render_detail_view(entry)
            else:
                self.mode = "empty"
                self._render_right_panel()
        elif self.mode == "form":
            entry = None
            if self.editing_id:
                entry = next((e for e in self.entries if e["id"] == self.editing_id), None)
            self._render_form(entry)

    def _render_detail_view(self, entry):
        tags = entry.get("tags", [])

        top = tk.Frame(self.right_panel, bg=PALETTE["card"])
        top.pack(fill="x", pady=(20, 0), padx=24)

        for tag in tags:
            cfg = STATUS_CONFIG.get(tag, {"bg": "#94A3B8", "fg": "#FFFFFF"})
            tk.Label(top, text=f"  {tag}  ", bg=cfg["bg"], fg=cfg["fg"],
                     font=("SF Pro Text", 10, "bold"), padx=6, pady=2).pack(side="left", padx=(0, 4))

        tk.Label(top, text=entry.get("date", ""), bg=PALETTE["card"],
                 fg=PALETTE["subtext"], font=("SF Mono", 10)).pack(side="right")

        tk.Label(self.right_panel, text=entry.get("company", ""), bg=PALETTE["card"],
                 fg=PALETTE["text"], font=("SF Pro Display", 20, "bold"), anchor="w"
                 ).pack(fill="x", padx=24, pady=(10, 0))
        tk.Label(self.right_panel, text=entry.get("role", ""), bg=PALETTE["card"],
                 fg=PALETTE["subtext"], font=("SF Pro Text", 13), anchor="w"
                 ).pack(fill="x", padx=24, pady=(0, 4))

        tk.Frame(self.right_panel, bg=PALETTE["border"], height=1).pack(fill="x", padx=24, pady=8)

        if entry.get("url"):
            tk.Label(self.right_panel, text="Job URL", bg=PALETTE["card"],
                     fg=PALETTE["subtext"], font=("SF Pro Text", 10, "bold"), anchor="w"
                     ).pack(fill="x", padx=24, pady=(4, 0))
            tk.Label(self.right_panel, text=entry["url"], bg=PALETTE["card"],
                     fg=PALETTE["accent"], font=("SF Pro Text", 11), anchor="w",
                     wraplength=420, justify="left").pack(fill="x", padx=24)

        tk.Label(self.right_panel, text="Notes", bg=PALETTE["card"],
                 fg=PALETTE["subtext"], font=("SF Pro Text", 10, "bold"), anchor="w"
                 ).pack(fill="x", padx=24, pady=(12, 0))
        tk.Label(self.right_panel, text=entry.get("notes") or "-", bg=PALETTE["card"],
                 fg=PALETTE["text"], font=("SF Pro Text", 12), anchor="nw",
                 justify="left", wraplength=420).pack(fill="x", padx=24, pady=(2, 0))

        btn_frame = tk.Frame(self.right_panel, bg=PALETTE["card"])
        btn_frame.pack(side="bottom", fill="x", padx=24, pady=20)

        tk.Button(btn_frame, text="Edit", command=lambda: self._start_edit_entry(entry["id"]),
                  bg=PALETTE["accent"], fg="white", relief="flat",
                  font=("SF Pro Text", 12), padx=16, pady=6,
                  cursor="pointinghand", activebackground="#2563EB",
                  activeforeground="white", bd=0).pack(side="left", padx=(0, 8))

        tk.Button(btn_frame, text="Delete", command=lambda: self._delete_entry(entry["id"]),
                  bg="#FEE2E2", fg="#DC2626", relief="flat",
                  font=("SF Pro Text", 12), padx=16, pady=6,
                  cursor="pointinghand", activebackground="#FECACA",
                  activeforeground="#DC2626", bd=0).pack(side="left")

    def _render_form(self, entry):
        is_edit = entry is not None

        tk.Label(self.right_panel, text="Edit Entry" if is_edit else "New Entry",
                 bg=PALETTE["card"], fg=PALETTE["text"],
                 font=("SF Pro Display", 16, "bold")).pack(anchor="w", padx=24, pady=(20, 8))

        def field(label, default=""):
            tk.Label(self.right_panel, text=label, bg=PALETTE["card"], fg=PALETTE["subtext"],
                     font=("SF Pro Text", 10, "bold")).pack(anchor="w", padx=24, pady=(8, 0))
            var = tk.StringVar(value=default)
            entry_w = tk.Entry(self.right_panel, textvariable=var, font=("SF Pro Text", 12),
                               relief="flat", bd=0, bg="white", fg=PALETTE["text"],
                               insertbackground=PALETTE["text"],
                               highlightbackground=PALETTE["border"],
                               highlightthickness=1, highlightcolor=PALETTE["accent"])
            entry_w.pack(fill="x", padx=24, ipady=6)
            return var

        company_var = field("Company", entry.get("company", "") if is_edit else "")
        role_var = field("Role / Position", entry.get("role", "") if is_edit else "")
        url_var = field("Job URL (optional)", entry.get("url", "") if is_edit else "")

        # Date picker
        tk.Label(self.right_panel, text="Date Applied", bg=PALETTE["card"], fg=PALETTE["subtext"],
                 font=("SF Pro Text", 10, "bold")).pack(anchor="w", padx=24, pady=(8, 0))
        initial_sort = entry.get("date_sort", "") if is_edit else ""
        date_widget = DateEntry(self.right_panel, initial_date=initial_sort)
        date_widget.pack(anchor="w", padx=24, pady=4)

        # Tag toggles
        tk.Label(self.right_panel, text="Tags", bg=PALETTE["card"], fg=PALETTE["subtext"],
                 font=("SF Pro Text", 10, "bold")).pack(anchor="w", padx=24, pady=(8, 0))

        current_tags = set(entry.get("tags", [])) if is_edit else set()
        tag_vars = {}
        tag_frame = tk.Frame(self.right_panel, bg=PALETTE["card"])
        tag_frame.pack(fill="x", padx=24, pady=4)

        def make_toggle(tag):
            active = tk.BooleanVar(value=(tag in current_tags))
            tag_vars[tag] = active
            cfg = STATUS_CONFIG[tag]

            def refresh_btn():
                if active.get():
                    hex_col = cfg["bg"].lstrip("#")
                    r, g, b = (int(hex_col[i:i+2], 16) / 255 for i in (0, 2, 4))
                    darker = "#{:02x}{:02x}{:02x}".format(int(r*0.78*255), int(g*0.78*255), int(b*0.78*255))
                    btn.configure(bg=darker, fg=PALETTE["text"], font=("SF Pro Text", 11, "bold"))
                else:
                    btn.configure(bg=PALETTE["border"], fg=PALETTE["text"], font=("SF Pro Text", 11))

            def toggle():
                active.set(not active.get())
                refresh_btn()

            btn = tk.Button(tag_frame, text=tag, command=toggle,
                            font=("SF Pro Text", 11), relief="flat", bd=0,
                            padx=14, pady=5, cursor="pointinghand")
            btn.pack(side="left", padx=(0, 6))
            refresh_btn()

        for tag in TAGS:
            make_toggle(tag)

        # Notes
        tk.Label(self.right_panel, text="Notes (optional)", bg=PALETTE["card"], fg=PALETTE["subtext"],
                 font=("SF Pro Text", 10, "bold")).pack(anchor="w", padx=24, pady=(8, 0))
        notes_text = tk.Text(self.right_panel, font=("SF Pro Text", 12), relief="flat",
                             bg="white", fg=PALETTE["text"], insertbackground=PALETTE["text"],
                             height=3, highlightbackground=PALETTE["border"],
                             highlightthickness=1, highlightcolor=PALETTE["accent"],
                             wrap="word", bd=0)
        notes_text.pack(fill="x", padx=24, ipady=4)
        if is_edit and entry.get("notes"):
            notes_text.insert("1.0", entry["notes"])

        def save():
            company = company_var.get().strip()
            role = role_var.get().strip()
            if not company or not role:
                messagebox.showwarning("Missing fields", "Company and Role are required.")
                return

            try:
                display_date, sort_date = date_widget.get()
            except ValueError as ex:
                messagebox.showwarning("Invalid date", str(ex))
                return

            notes = notes_text.get("1.0", "end-1c").strip()
            selected_tags = [t for t in TAGS if tag_vars[t].get()]

            # Duplicate check (only for new entries, or edits that change company/role)
            current_id = entry["id"] if is_edit else None
            duplicates = [
                e for e in self.entries
                if e["id"] != current_id
                and e.get("company", "").strip().lower() == company.lower()
                and e.get("role", "").strip().lower() == role.lower()
            ]
            if duplicates:
                dup = duplicates[0]
                msg = (
                    f"A similar entry already exists:\n\n"
                    f"  {dup.get('company')} — {dup.get('role')}\n"
                    f"  Added: {dup.get('date', 'unknown date')}\n\n"
                    f"Save anyway?"
                )
                if not messagebox.askyesno("Possible duplicate", msg):
                    return

            if is_edit:
                for e in self.entries:
                    if e["id"] == entry["id"]:
                        e["company"] = company
                        e["role"] = role
                        e["url"] = url_var.get().strip()
                        e["tags"] = selected_tags
                        e["notes"] = notes
                        e["date"] = display_date
                        e["date_sort"] = sort_date
                        break
                self.selected_id = entry["id"]
            else:
                new_entry = {
                    "id": datetime.now().isoformat(),
                    "company": company,
                    "role": role,
                    "url": url_var.get().strip(),
                    "tags": selected_tags,
                    "notes": notes,
                    "date": display_date,
                    "date_sort": sort_date,
                }
                self.entries.append(new_entry)
                self.selected_id = new_entry["id"]

            save_data(self.entries)
            self.mode = "view"
            self.editing_id = None
            self._refresh_list()
            self._update_status_bar()
            self._render_right_panel()

        def cancel():
            self.mode = "view" if is_edit else "empty"
            if not is_edit:
                self.selected_id = None
            self.editing_id = None
            self._render_right_panel()

        btn_row = tk.Frame(self.right_panel, bg=PALETTE["card"])
        btn_row.pack(fill="x", padx=24, pady=(12, 20))

        tk.Button(btn_row, text="Save Entry", command=save,
                  bg=PALETTE["accent"], fg="black", relief="flat",
                  font=("SF Pro Text", 13, "bold"), pady=8,
                  cursor="pointinghand", activebackground="#2563EB",
                  activeforeground="black", bd=0).pack(side="left", fill="x", expand=True, padx=(0, 8))

        tk.Button(btn_row, text="Cancel", command=cancel,
                  bg=PALETTE["border"], fg=PALETTE["text"], relief="flat",
                  font=("SF Pro Text", 13), pady=8,
                  cursor="pointinghand", bd=0).pack(side="left")

    # ACTIONS

    def _start_new_entry(self):
        self.mode = "form"
        self.editing_id = None
        self._render_right_panel()

    def _start_edit_entry(self, entry_id):
        self.mode = "form"
        self.editing_id = entry_id
        self._render_right_panel()

    def _select_entry(self, entry_id):
        self.selected_id = entry_id
        self.mode = "view"
        self.editing_id = None
        self._refresh_list()
        self._render_right_panel()

    def _set_filter(self, tag):
        self.filter_tag = tag
        self.selected_id = None
        self.mode = "empty"
        self.editing_id = None
        self._style_filter_btns()
        self._refresh_list()
        self._render_right_panel()

    def _style_filter_btns(self):
        tag_colors = {t: STATUS_CONFIG[t]["bg"] for t in TAGS}
        tag_colors[None] = PALETTE["accent"]   # "All" button uses accent blue

        def darken(hex_col):
            h = hex_col.lstrip("#")
            r, g, b = (int(h[i:i+2], 16) / 255 for i in (0, 2, 4))
            return "#{:02x}{:02x}{:02x}".format(int(r*0.78*255), int(g*0.78*255), int(b*0.78*255))

        for val, btn in self.filter_btns.items():
            if val == self.filter_tag:
                btn.configure(bg=darken(tag_colors[val]), fg=PALETTE["text"],
                              font=("SF Pro Text", 11, "bold"))
            else:
                btn.configure(bg=PALETTE["border"], fg=PALETTE["text"],
                              font=("SF Pro Text", 11))

    def _delete_entry(self, entry_id):
        entry = next((e for e in self.entries if e["id"] == entry_id), None)
        name = f"{entry['company']} - {entry['role']}" if entry else "this entry"
        if not messagebox.askyesno("Delete entry", f"Delete '{name}'?\nThis cannot be undone."):
            return
        self.entries = [e for e in self.entries if e["id"] != entry_id]
        self.selected_id = None
        self.mode = "empty"
        save_data(self.entries)
        self._refresh_list()
        self._update_status_bar()
        self._render_right_panel()

    def _update_status_bar(self):
        total = len(self.entries)
        counts = {t: sum(1 for e in self.entries if t in e.get("tags", [])) for t in TAGS}
        parts = [f"Total: {total}"] + [f"{t}: {n}" for t, n in counts.items()]
        self.status_label.configure(text="   ·   ".join(parts))


def main():
    root = tk.Tk()
    app = JobTrackerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
