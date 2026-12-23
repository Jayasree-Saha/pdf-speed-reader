"""A local, non-destructive PDF speed reader for Python 3.9+."""
import argparse
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import fitz
from reader_core import extract_words, interval_ms, nearest_word


class SpeedReader:
    def __init__(self, root):
        self.root = root
        root.title("PDF Speed Reader")
        root.geometry("1180x800")
        root.minsize(760, 500)
        self.doc = None
        self.page = 0
        self.index = 0
        self.words = []
        self.zoom = 1.25
        self.photo = None
        self.playing = False
        self.finished = False
        self.timer = None
        self.resize_timer = None

        self.wpm = tk.IntVar(value=300)
        self.group = tk.IntVar(value=3)
        self.order = tk.StringVar(value="PDF order")
        self.color = tk.StringVar(value="Yellow")
        self.auto_scroll = tk.BooleanVar(value=True)
        self.fit_width = tk.BooleanVar(value=True)
        self.page_display = tk.StringVar(value="—")
        self.status = tk.StringVar(value="Open a PDF to begin.")
        self.current_text = tk.StringVar(value="")
        self.file_display = tk.StringVar(value="No PDF open")
        self.build()
        root.protocol("WM_DELETE_WINDOW", self.close)

    def build(self):
        style = ttk.Style()
        style.configure("Title.TLabel", font=("TkDefaultFont", 15, "bold"))
        style.configure("Read.TLabel", font=("TkDefaultFont", 11, "bold"))
        header = ttk.Frame(self.root, padding=(12, 10))
        header.pack(fill="x")
        ttk.Label(header, text="PDF Speed Reader", style="Title.TLabel").pack(side="left")
        ttk.Button(header, text="Open PDF…", command=self.open_dialog).pack(side="right")
        ttk.Label(header, textvariable=self.file_display, width=44, anchor="e").pack(side="right", padx=12)

        controls = ttk.Frame(self.root, padding=(12, 2, 12, 7))
        controls.pack(fill="x")
        self.play_button = ttk.Button(controls, text="▶ Play", command=self.toggle, width=11)
        self.play_button.pack(side="left", padx=(0, 4))
        for label, cmd in [("← Group", lambda: self.move(-1)), ("Group →", lambda: self.move(1)), ("Restart", self.restart)]:
            ttk.Button(controls, text=label, command=cmd).pack(side="left", padx=2)

        ttk.Separator(controls, orient="vertical").pack(side="left", fill="y", padx=10)
        ttk.Label(controls, text="WPM").pack(side="left")
        wpm_spin = ttk.Spinbox(controls, from_=60, to=1500, increment=30, textvariable=self.wpm, width=6, command=self.settings_changed)
        wpm_spin.pack(side="left", padx=(5, 12))
        ttk.Label(controls, text="Words/group").pack(side="left")
        group_spin = ttk.Spinbox(controls, from_=1, to=10, textvariable=self.group, width=4, command=self.settings_changed)
        group_spin.pack(side="left", padx=5)
        for spin in (wpm_spin, group_spin):
            spin.bind("<Return>", lambda _: self.settings_changed())
            spin.bind("<FocusOut>", lambda _: self.settings_changed())
        # Track previous valid values in case a spinbox is temporarily empty.
        self.valid_wpm, self.valid_group = 300, 3

        settings = ttk.Frame(self.root, padding=(12, 2, 12, 8))
        settings.pack(fill="x")
        ttk.Label(settings, text="Reading order").pack(side="left")
        order_box = ttk.Combobox(settings, textvariable=self.order, values=("PDF order", "Top to bottom", "Two columns"), state="readonly", width=15)
        order_box.pack(side="left", padx=5)
        order_box.bind("<<ComboboxSelected>>", lambda _: self.change_order())
        ttk.Label(settings, text="Highlight").pack(side="left", padx=(15, 0))
        color_box = ttk.Combobox(settings, textvariable=self.color, values=("Yellow", "Green", "Blue", "Pink"), state="readonly", width=8)
        color_box.pack(side="left", padx=5)
        color_box.bind("<<ComboboxSelected>>", lambda _: self.draw_highlights())
        ttk.Checkbutton(settings, text="Auto-scroll", variable=self.auto_scroll, command=self.draw_highlights).pack(side="left", padx=12)
        ttk.Checkbutton(settings, text="Fit width", variable=self.fit_width, command=self.render).pack(side="right")
        ttk.Button(settings, text="+", width=3, command=lambda: self.change_zoom(1.2)).pack(side="right", padx=2)
        ttk.Button(settings, text="−", width=3, command=lambda: self.change_zoom(1/1.2)).pack(side="right", padx=2)

        paper = ttk.Frame(self.root)
        paper.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(paper, background="#353b44", highlightthickness=0)
        sy = ttk.Scrollbar(paper, orient="vertical", command=self.canvas.yview)
        sx = ttk.Scrollbar(paper, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        paper.rowconfigure(0, weight=1)
        paper.columnconfigure(0, weight=1)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        sy.grid(row=0, column=1, sticky="ns")
        sx.grid(row=1, column=0, sticky="ew")
        self.canvas.bind("<Button-1>", self.pick_word)
        self.canvas.bind("<Configure>", self.resize)
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        self.canvas.bind("<Button-4>", lambda _: self.canvas.yview_scroll(-3, "units"))
        self.canvas.bind("<Button-5>", lambda _: self.canvas.yview_scroll(3, "units"))
        self.canvas.create_text(30, 30, anchor="nw", text="Open a PDF to start reading.", fill="#ffffff", font=("TkDefaultFont", 17))

        bottom = ttk.Frame(self.root, padding=(12, 8))
        bottom.pack(fill="x")
        ttk.Button(bottom, text="← Page", command=lambda: self.change_page(-1)).grid(row=0, column=0, padx=2)
        ttk.Label(bottom, textvariable=self.page_display, width=15, anchor="center").grid(row=0, column=1)
        ttk.Button(bottom, text="Page →", command=lambda: self.change_page(1)).grid(row=0, column=2, padx=2)
        ttk.Button(bottom, text="Go to…", command=self.go_to_page).grid(row=0, column=3, padx=(4, 12))
        self.progress = ttk.Progressbar(bottom, mode="determinate")
        self.progress.grid(row=0, column=4, sticky="ew", padx=3)
        bottom.columnconfigure(4, weight=1)
        ttk.Label(bottom, textvariable=self.status, anchor="w").grid(row=1, column=0, columnspan=5, sticky="w", pady=(5, 0))
        ttk.Label(bottom, textvariable=self.current_text, style="Read.TLabel", wraplength=700).grid(row=2, column=0, columnspan=5, sticky="w", pady=(3, 0))
        self.root.bind("<Control-o>", lambda _: self.open_dialog())
        self.root.bind("<space>", self.space)
        self.root.bind("<Right>", lambda e: self.key_move(e, 1))
        self.root.bind("<Left>", lambda e: self.key_move(e, -1))

    def editing(self, event):
        return isinstance(event.widget, (tk.Entry, ttk.Entry, ttk.Spinbox, ttk.Combobox, tk.Button, ttk.Button, ttk.Checkbutton))

    def space(self, event):
        if not self.editing(event):
            self.toggle()
            return "break"

    def key_move(self, event, direction):
        if not self.editing(event):
            self.move(direction)
            return "break"

    def open_dialog(self):
        self.pause()
        path = filedialog.askopenfilename(filetypes=[("PDF documents", "*.pdf"), ("All files", "*")])
        if path:
            self.open_pdf(path)

    def open_pdf(self, path):
        self.pause()
        new_doc = None
        try:
            new_doc = fitz.open(path)
            if not new_doc.is_pdf:
                raise ValueError("Please select a PDF document.")
            if new_doc.needs_pass:
                password = simpledialog.askstring("Protected PDF", "Enter the PDF password:", show="*")
                if password is None:
                    new_doc.close()
                    return
                if not new_doc.authenticate(password):
                    raise ValueError("Incorrect PDF password.")
            if len(new_doc) == 0:
                raise ValueError("This PDF has no pages.")
        except Exception as exc:
            if new_doc is not None:
                new_doc.close()
            messagebox.showerror("Cannot open PDF", str(exc))
            return
        if self.doc is not None:
            self.doc.close()
        self.doc = new_doc
        self.file_display.set(Path(path).name)
        self.root.title(f"{Path(path).name} — PDF Speed Reader")
        self.load_page(0)
        self.canvas.focus_set()

    def load_page(self, number, index=0):
        self.page = max(0, min(number, len(self.doc) - 1))
        self.finished = False
        self.words = extract_words(self.doc[self.page], self.order.get())
        self.index = max(0, min(index, len(self.words) - 1))
        self.render(reset_view=True)

    def render(self, reset_view=False):
        if self.doc is None:
            return
        page = self.doc[self.page]
        if self.fit_width.get():
            self.zoom = max(0.25, min(3, (self.canvas.winfo_width() - 26) / page.rect.width))
        # Limit large pages to 16 megapixels to avoid unnecessary memory use.
        self.zoom = min(self.zoom, (16_000_000 / (page.rect.width * page.rect.height)) ** 0.5)
        pix = page.get_pixmap(matrix=fitz.Matrix(self.zoom, self.zoom), colorspace=fitz.csRGB, alpha=False)
        self.photo = tk.PhotoImage(data=pix.tobytes("ppm"), format="PPM")
        self.canvas.delete("all")
        self.offset_x = max(12, (self.canvas.winfo_width() - pix.width) / 2)
        self.offset_y = 12
        self.canvas.create_image(self.offset_x, self.offset_y, anchor="nw", image=self.photo)
        self.canvas.configure(scrollregion=(0, 0, max(self.canvas.winfo_width(), self.offset_x + pix.width + 12), pix.height + 24))
        if reset_view:
            self.canvas.xview_moveto(0)
            self.canvas.yview_moveto(0)
        self.page_display.set(f"{self.page + 1} / {len(self.doc)}")
        self.draw_highlights()

    def resize(self, _event):
        if self.doc is None:
            return
        if self.resize_timer is not None:
            self.root.after_cancel(self.resize_timer)
        self.resize_timer = self.root.after(120, self.resize_render)

    def resize_render(self):
        self.resize_timer = None
        self.render()

    def change_zoom(self, factor):
        if self.doc is None:
            return
        self.fit_width.set(False)
        self.zoom = max(0.25, min(4.0, self.zoom * factor))
        self.render()

    def change_order(self):
        self.pause()
        if self.doc is not None:
            old = self.words[self.index] if self.words else None
            self.words = extract_words(self.doc[self.page], self.order.get())
            self.index = self.words.index(old) if old in self.words else 0
            self.finished = False
            self.draw_highlights()

    def settings_changed(self):
        try:
            self.valid_wpm = max(60, min(1500, self.wpm.get()))
        except tk.TclError:
            pass
        try:
            self.valid_group = max(1, min(10, self.group.get()))
        except tk.TclError:
            pass
        self.wpm.set(self.valid_wpm)
        self.group.set(self.valid_group)
        self.draw_highlights()
        self.schedule()

    def draw_highlights(self):
        self.canvas.delete("highlight")
        if self.doc is None:
            return
        total = len(self.words)
        if total == 0:
            self.status.set("No selectable text on this page. Use Next Page or an OCR-processed PDF.")
            self.current_text.set("")
            self.progress["value"] = 0
            return
        end = min(total, self.index + self.valid_group)
        color = {"Yellow": "#ffdc00", "Green": "#60df70", "Blue": "#75c5ff", "Pink": "#ff86cc"}[self.color.get()]
        boxes = []
        for word in self.words[self.index:end]:
            x0, y0, x1, y1 = word.rect
            box = (self.offset_x + self.zoom*x0, self.offset_y + self.zoom*y0,
                   self.offset_x + self.zoom*x1, self.offset_y + self.zoom*y1)
            self.canvas.create_rectangle(*box, fill=color, stipple="gray50", outline=color, width=1, tags="highlight")
            boxes.append(box)
        self.current_text.set(" ".join(w.text for w in self.words[self.index:end]))
        self.progress["maximum"] = total
        self.progress["value"] = end
        prefix = "Finished · " if self.finished else ("Playing · " if self.playing else "Paused · ")
        self.status.set(f"{prefix}Words {self.index + 1}–{end} of {total} on page  •  {self.valid_wpm} WPM  •  {interval_ms(self.valid_wpm, end-self.index)} ms/group")
        if self.auto_scroll.get() and boxes:
            # Follow the first active word, even when a group crosses columns.
            x0, y0, x1, y1 = boxes[0]
            self.reveal(x0, y0, x1, y1)

    def reveal(self, x0, y0, x1, y1):
        region = self.canvas.cget("scrollregion").split()
        if not region:
            return
        _, _, width, height = map(float, region)
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        left, top = self.canvas.canvasx(0), self.canvas.canvasy(0)
        if y0 < top + 15 or y1 > top + ch - 15:
            self.canvas.yview_moveto(max(0, min(1, (y0 - ch * .32) / max(1, height))))
        if x0 < left + 8 or x1 > left + cw - 8:
            self.canvas.xview_moveto(max(0, min(1, (x0 - cw * .20) / max(1, width))))

    def pick_word(self, event):
        if self.doc is None or not self.words:
            return
        x = (self.canvas.canvasx(event.x) - self.offset_x) / self.zoom
        y = (self.canvas.canvasy(event.y) - self.offset_y) / self.zoom
        selected = nearest_word(self.words, x, y)
        if selected is not None:
            self.index = selected
            self.finished = False
            self.draw_highlights()
            self.schedule()
        self.canvas.focus_set()

    def cancel_timer(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None

    def pause(self):
        self.playing = False
        self.cancel_timer()
        self.play_button.configure(text="▶ Play")
        self.draw_highlights()

    def toggle(self):
        if self.doc is None:
            self.open_dialog()
            return
        if self.playing:
            self.pause()
            return
        self.settings_changed()
        if self.finished:
            self.load_page(0)
        if not self.words and not self.seek_text(1):
            self.status.set("No selectable text found from this page onward.")
            return
        self.playing = True
        self.play_button.configure(text="Ⅱ Pause")
        self.draw_highlights()
        self.schedule()
        self.canvas.focus_set()

    def schedule(self):
        self.cancel_timer()
        if self.playing and self.words:
            count = min(self.valid_group, len(self.words) - self.index)
            self.timer = self.root.after(interval_ms(self.valid_wpm, count), self.tick)

    def tick(self):
        self.timer = None
        if not self.playing:
            return
        if self.advance(1):
            self.draw_highlights()
            self.schedule()
        else:
            self.finished = True
            self.pause()

    def seek_text(self, direction):
        # Keep the current page if there is no readable page in that direction.
        for page_number in range(self.page + direction, len(self.doc) if direction > 0 else -1, direction):
            found = extract_words(self.doc[page_number], self.order.get())
            if found:
                self.load_page(page_number, 0 if direction > 0 else max(0, len(found)-self.valid_group))
                return True
        return False

    def advance(self, direction):
        if not self.words:
            return self.seek_text(direction)
        candidate = self.index + direction * self.valid_group
        if 0 <= candidate < len(self.words):
            self.index = candidate
            return True
        if direction < 0 and self.index > 0:
            self.index = 0
            return True
        return self.seek_text(direction)

    def move(self, direction):
        if self.doc is None:
            return
        self.finished = False
        if not self.advance(direction) and direction > 0:
            self.finished = True
            self.pause()
        self.draw_highlights()
        self.schedule()
        self.canvas.focus_set()

    def restart(self):
        self.pause()
        if self.doc is not None:
            self.load_page(0)

    def change_page(self, direction):
        if self.doc is not None:
            self.pause()
            self.load_page(self.page + direction)
            self.canvas.focus_set()

    def go_to_page(self):
        if self.doc is None:
            return
        self.pause()
        number = simpledialog.askinteger("Go to page", f"Enter a page number (1–{len(self.doc)}):", minvalue=1, maxvalue=len(self.doc), initialvalue=self.page + 1)
        if number is not None:
            self.load_page(number - 1)
            self.canvas.focus_set()

    def close(self):
        self.cancel_timer()
        if self.resize_timer is not None:
            self.root.after_cancel(self.resize_timer)
        if self.doc is not None:
            self.doc.close()
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description="Read PDFs with moving word highlights.")
    parser.add_argument("pdf", nargs="?", help="Optional PDF file to open")
    args = parser.parse_args()
    root = tk.Tk()
    app = SpeedReader(root)
    if args.pdf:
        root.after(100, lambda: app.open_pdf(args.pdf))
    root.mainloop()


if __name__ == "__main__":
    main()
