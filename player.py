"""Desktop music player: library, playlists, search and album art. Run: python player.py"""

import io
import os
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import pygame
from PIL import Image, ImageTk

from library import Library, read_cover

COVER_SIZE = 280
ALL_SONGS = "All songs"


def format_time(seconds):
    seconds = int(seconds or 0)
    return f"{seconds // 60}:{seconds % 60:02d}"


class Player:
    """Wraps pygame's music stream and tracks the position, which pygame resets on every seek."""

    def __init__(self):
        pygame.mixer.init()
        self.offset = 0.0
        self.paused = False
        self.loaded = False

    def play(self, path, start=0.0):
        pygame.mixer.music.load(path)
        pygame.mixer.music.play(start=start)
        self.offset, self.paused, self.loaded = start, False, True

    def toggle_pause(self):
        if self.paused:
            pygame.mixer.music.unpause()
        else:
            pygame.mixer.music.pause()
        self.paused = not self.paused

    def stop(self):
        pygame.mixer.music.stop()
        self.offset, self.paused, self.loaded = 0.0, False, False

    def position(self):
        ms = pygame.mixer.music.get_pos()
        return self.offset + max(ms, 0) / 1000

    def finished(self):
        return self.loaded and not self.paused and not pygame.mixer.music.get_busy()

    def set_volume(self, value):
        pygame.mixer.music.set_volume(value)


class App(tk.Tk):
    def __init__(self, library):
        super().__init__()
        self.title("Music Player")
        self.geometry("1200x700")
        self.minsize(900, 550)
        self.library = library
        self.player = Player()
        self.queue = []          # song rows of the list that was playing
        self.index = -1          # position in the queue
        self.current = None
        self.seeking = False
        self.cover_image = None

        self.build_ui()
        self.refresh_playlists()
        self.show_songs()
        self.player.set_volume(self.volume.get() / 100)
        self.after(500, self.tick)
        self.protocol("WM_DELETE_WINDOW", self.quit_app)

    # Layout

    def build_ui(self):
        top = ttk.Frame(self, padding=8)
        top.pack(fill=tk.X)
        ttk.Button(top, text="Add music folder…", command=self.add_folder).pack(side=tk.LEFT)
        ttk.Button(top, text="Remove missing files", command=self.remove_missing).pack(side=tk.LEFT, padx=6)
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.show_songs())
        ttk.Entry(top, textvariable=self.search_var, width=30).pack(side=tk.RIGHT)
        ttk.Label(top, text="Search").pack(side=tk.RIGHT, padx=6)

        body = ttk.Frame(self, padding=(8, 0))
        body.pack(fill=tk.BOTH, expand=True)

        left = ttk.Frame(body)
        left.pack(side=tk.LEFT, fill=tk.Y)
        ttk.Label(left, text="Playlists", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.playlist_box = tk.Listbox(left, width=22, exportselection=False, activestyle="none")
        self.playlist_box.pack(fill=tk.Y, expand=True, pady=4)
        self.playlist_box.bind("<<ListboxSelect>>", lambda e: self.show_songs())
        ttk.Button(left, text="New playlist", command=self.new_playlist).pack(fill=tk.X)
        ttk.Button(left, text="Delete playlist", command=self.delete_playlist).pack(fill=tk.X, pady=(4, 0))

        right = ttk.Frame(body, width=COVER_SIZE + 20)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=(8, 0))
        self.cover = tk.Label(right, bg="#222", width=COVER_SIZE, height=COVER_SIZE)
        self.cover.pack(pady=(0, 8))
        self.now_title = ttk.Label(right, text="Nothing playing", font=("Segoe UI", 13, "bold"), wraplength=COVER_SIZE)
        self.now_title.pack(anchor="w")
        self.now_detail = ttk.Label(right, text="", wraplength=COVER_SIZE)
        self.now_detail.pack(anchor="w")
        self.show_cover(None)

        middle = ttk.Frame(body)
        middle.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=8)
        columns = ("title", "artist", "album", "duration")
        self.tree = ttk.Treeview(middle, columns=columns, show="headings", selectmode="extended")
        for col, width in zip(columns, (260, 160, 160, 70)):
            self.tree.heading(col, text=col.title())
            self.tree.column(col, width=width, anchor="w" if col != "duration" else "e")
        scroll = ttk.Scrollbar(middle, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.bind("<Double-1>", lambda e: self.play_selected())
        self.tree.bind("<Return>", lambda e: self.play_selected())
        self.tree.bind("<Button-3>", self.song_menu)

        bottom = ttk.Frame(self, padding=8)
        bottom.pack(fill=tk.X)
        for text, command in (("⏮", self.previous), ("⏯", self.play_pause), ("⏹", self.stop), ("⏭", self.next)):
            ttk.Button(bottom, text=text, width=4, command=command).pack(side=tk.LEFT, padx=2)
        self.elapsed = ttk.Label(bottom, text="0:00", width=6, anchor="e")
        self.elapsed.pack(side=tk.LEFT, padx=(10, 4))
        self.seek = ttk.Scale(bottom, from_=0, to=1, orient=tk.HORIZONTAL)
        self.seek.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.seek.bind("<ButtonPress-1>", lambda e: setattr(self, "seeking", True))
        self.seek.bind("<ButtonRelease-1>", self.on_seek)
        self.total = ttk.Label(bottom, text="0:00", width=6)
        self.total.pack(side=tk.LEFT, padx=4)
        ttk.Label(bottom, text="Volume").pack(side=tk.LEFT, padx=(10, 4))
        self.volume = tk.DoubleVar(value=70)
        ttk.Scale(bottom, from_=0, to=100, variable=self.volume, length=120,
                  command=lambda v: self.player.set_volume(float(v) / 100)).pack(side=tk.LEFT)

        self.bind("<space>", lambda e: None if isinstance(e.widget, (tk.Entry, ttk.Entry)) else self.play_pause())

    # Library and playlists

    def selected_playlist(self):
        """Return the selected playlist id, or None for All songs."""
        sel = self.playlist_box.curselection()
        if not sel or sel[0] == 0:
            return None
        return self.playlist_ids[sel[0] - 1]

    def refresh_playlists(self, select_id=None):
        rows = self.library.playlists()
        self.playlist_ids = [r["id"] for r in rows]
        self.playlist_box.delete(0, tk.END)
        self.playlist_box.insert(tk.END, ALL_SONGS, *[r["name"] for r in rows])
        index = self.playlist_ids.index(select_id) + 1 if select_id in self.playlist_ids else 0
        self.playlist_box.selection_set(index)

    def show_songs(self):
        playlist = self.selected_playlist()
        term = self.search_var.get().strip()
        self.rows = self.library.songs(term) if playlist is None else self.library.playlist_songs(playlist, term)
        self.tree.delete(*self.tree.get_children())
        for row in self.rows:
            self.tree.insert("", tk.END, iid=str(row["id"]), values=(
                row["title"], row["artist"] or "", row["album"] or "", format_time(row["duration"])))
        self.mark_current()

    def add_folder(self):
        folder = filedialog.askdirectory(title="Choose a folder with music")
        if not folder:
            return
        self.config(cursor="watch")
        self.update()
        try:
            count = self.library.scan(folder)
        finally:
            self.config(cursor="")
        self.show_songs()
        messagebox.showinfo("Library", f"Found {count} song{'s' if count != 1 else ''}.")

    def remove_missing(self):
        removed = self.library.remove_missing()
        self.show_songs()
        messagebox.showinfo("Library", f"Removed {removed} missing file{'s' if removed != 1 else ''}.")

    def new_playlist(self):
        name = simpledialog.askstring("New playlist", "Playlist name:", parent=self)
        if name is None:
            return
        try:
            playlist_id = self.library.create_playlist(name)
        except ValueError as exc:
            return messagebox.showerror("New playlist", str(exc))
        self.refresh_playlists(playlist_id)
        self.show_songs()

    def delete_playlist(self):
        playlist = self.selected_playlist()
        if playlist is None:
            return messagebox.showinfo("Delete playlist", "Select a playlist first.")
        name = self.playlist_box.get(self.playlist_box.curselection()[0])
        if messagebox.askyesno("Delete playlist", f"Delete the playlist {name!r}? The songs stay in your library."):
            self.library.delete_playlist(playlist)
            self.refresh_playlists()
            self.show_songs()

    def song_menu(self, event):
        row = self.tree.identify_row(event.y)
        if row and row not in self.tree.selection():
            self.tree.selection_set(row)
        song_ids = [int(i) for i in self.tree.selection()]
        if not song_ids:
            return
        menu = tk.Menu(self, tearoff=False)
        menu.add_command(label="Play", command=self.play_selected)
        add_menu = tk.Menu(menu, tearoff=False)
        for playlist_id, name in zip(self.playlist_ids, self.playlist_box.get(1, tk.END)):
            add_menu.add_command(label=name, command=lambda p=playlist_id: self.library.add_to_playlist(p, song_ids))
        menu.add_cascade(label="Add to playlist", menu=add_menu,
                         state=tk.NORMAL if self.playlist_ids else tk.DISABLED)
        playlist = self.selected_playlist()
        if playlist is not None:
            menu.add_command(label="Remove from this playlist", command=lambda: (
                self.library.remove_from_playlist(playlist, song_ids), self.show_songs()))
        menu.tk_popup(event.x_root, event.y_root)

    # Playback

    def play_selected(self):
        selection = self.tree.selection()
        if not selection:
            return
        ids = [row["id"] for row in self.rows]
        self.queue = list(self.rows)
        self.play_index(ids.index(int(selection[0])))

    def play_index(self, index):
        if not 0 <= index < len(self.queue):
            return self.stop()
        self.index = index
        self.current = self.queue[index]
        try:
            self.player.play(self.current["path"])
        except pygame.error as exc:
            messagebox.showerror("Can't play", f"{self.current['title']}\n\n{exc}")
            return self.stop()
        self.seek.configure(to=max(self.current["duration"] or 1, 1))
        self.total.configure(text=format_time(self.current["duration"]))
        self.now_title.configure(text=self.current["title"])
        detail = " · ".join(x for x in (self.current["artist"], self.current["album"], self.current["year"]) if x)
        self.now_detail.configure(text=detail)
        self.show_cover(read_cover(self.current["path"]))
        self.mark_current()

    def play_pause(self):
        if self.player.loaded:
            self.player.toggle_pause()
        elif self.tree.selection():
            self.play_selected()
        elif self.rows:
            self.queue = list(self.rows)
            self.play_index(0)

    def stop(self):
        self.player.stop()
        self.current = None
        self.seek.set(0)
        self.elapsed.configure(text="0:00")
        self.now_title.configure(text="Nothing playing")
        self.now_detail.configure(text="")
        self.show_cover(None)
        self.mark_current()

    def next(self):
        if self.queue:
            self.play_index(self.index + 1)

    def previous(self):
        # Like most players: restart the song unless it has only just started.
        if self.player.loaded and self.player.position() > 3:
            self.play_index(self.index)
        elif self.queue:
            self.play_index(max(self.index - 1, 0))

    def on_seek(self, event):
        self.seeking = False
        if self.current:
            paused = self.player.paused
            self.player.play(self.current["path"], start=float(self.seek.get()))
            if paused:
                self.player.toggle_pause()

    def tick(self):
        if self.player.finished():
            self.next()
        elif self.player.loaded and not self.seeking:
            position = self.player.position()
            self.seek.set(position)
            self.elapsed.configure(text=format_time(position))
        self.after(500, self.tick)

    def mark_current(self):
        for item in self.tree.tag_has("playing"):
            self.tree.item(item, tags=())
        if self.current and self.tree.exists(str(self.current["id"])):
            self.tree.item(str(self.current["id"]), tags=("playing",))
        self.tree.tag_configure("playing", font=("Segoe UI", 9, "bold"))

    def show_cover(self, data):
        if data:
            try:
                image = Image.open(io.BytesIO(data)).convert("RGB")
            except Exception:
                image = None
        else:
            image = None
        if image is None:
            image = Image.new("RGB", (COVER_SIZE, COVER_SIZE), "#2b2b2b")
        image.thumbnail((COVER_SIZE, COVER_SIZE))
        self.cover_image = ImageTk.PhotoImage(image)
        self.cover.configure(image=self.cover_image, width=COVER_SIZE, height=COVER_SIZE)

    def quit_app(self):
        self.player.stop()
        pygame.mixer.quit()
        self.library.close()
        self.destroy()


if __name__ == "__main__":
    db = os.path.join(os.path.dirname(os.path.abspath(__file__)), "library.db")
    App(Library(db)).mainloop()
