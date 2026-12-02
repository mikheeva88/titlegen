"""Главное окно генератора титров (Tkinter)."""

import queue
import threading
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk

from PIL import ImageTk

from core.renderer import render_preview
from core.scene import EFFECTS, FONTS, FPS_VALUES, RESOLUTIONS, Project, Scene
from core.scene import POSITIONS, format_time
from core.storage import StorageError, list_templates, load_project, save_project
from core.video_writer import export_frame
from core.video_writer import ExportCancelled, export_video

PREVIEW_WIDTH = 480
PREVIEW_HEIGHT = 270
PREVIEW_FPS = 15
EFFECT_BY_LABEL = {label: key for key, label in EFFECTS.items()}
POSITION_BY_LABEL = {label: key for key, label in POSITIONS.items()}


class MainWindow:
    def __init__(self, root):
        self.root = root
        self.root.title("TitleGen — генератор видеотитров")
        self.root.minsize(980, 620)
        self.project = Project(scenes=[Scene("Мой первый титр", "fade", 3.0)])
        self.preview_image = None    # ссылка на картинку, иначе Tk её удалит
        self.playing = False
        self.export_queue = queue.Queue()
        self.cancel_export = False
        self.transparent_var = tk.BooleanVar(value=False)

        self.build_menu()
        self.build_scene_list()
        self.build_scene_editor()
        self.build_style_panel()
        self.build_preview()
        self.refresh_all()

    # ---------- построение интерфейса ----------

    def build_menu(self):
        menu = tk.Menu(self.root)
        file_menu = tk.Menu(menu, tearoff=False)
        file_menu.add_command(label="Новый проект", command=self.new_project)
        file_menu.add_command(label="Открыть...", command=self.open_project)
        file_menu.add_command(label="Сохранить как...", command=self.save_project)
        templates_menu = tk.Menu(file_menu, tearoff=False)
        for name, path in list_templates().items():
            templates_menu.add_command(
                label=name, command=lambda p=path: self.load_from(p))
        file_menu.add_cascade(label="Шаблоны", menu=templates_menu)
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self.root.destroy)
        menu.add_cascade(label="Файл", menu=file_menu)
        help_menu = tk.Menu(menu, tearoff=False)
        help_menu.add_command(label="О программе", command=self.show_about)
        menu.add_cascade(label="Справка", menu=help_menu)
        self.root.config(menu=menu)

    def build_scene_list(self):
        frame = ttk.LabelFrame(self.root, text="Сцены (по порядку)")
        frame.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=6, pady=6)
        self.scene_list = tk.Listbox(frame, width=42, height=18, exportselection=False)
        self.scene_list.pack(fill="both", expand=True, padx=4, pady=4)
        self.scene_list.bind("<<ListboxSelect>>", lambda e: self.on_select_scene())
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", padx=4, pady=4)
        ttk.Button(buttons, text="Добавить", command=self.add_scene).pack(side="left")
        ttk.Button(buttons, text="Удалить", command=self.delete_scene).pack(side="left")
        ttk.Button(buttons, text="▲", width=3,
                   command=lambda: self.move_scene(-1)).pack(side="left")
        ttk.Button(buttons, text="▼", width=3,
                   command=lambda: self.move_scene(1)).pack(side="left")

    def build_scene_editor(self):
        frame = ttk.LabelFrame(self.root, text="Выбранная сцена")
        frame.grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
        ttk.Label(frame, text="Текст (строка с # — заголовок):").grid(
            row=0, column=0, columnspan=2, sticky="w", padx=4)
        self.text_box = tk.Text(frame, width=40, height=8, wrap="word")
        self.text_box.grid(row=1, column=0, columnspan=2, padx=4, pady=4, sticky="nsew")
        ttk.Label(frame, text="Эффект:").grid(row=2, column=0, sticky="w", padx=4)
        self.effect_var = tk.StringVar()
        ttk.Combobox(frame, textvariable=self.effect_var, state="readonly",
                     values=list(EFFECTS.values())).grid(row=2, column=1, sticky="ew", padx=4)
        ttk.Label(frame, text="Длительность, с:").grid(row=3, column=0, sticky="w", padx=4)
        self.duration_var = tk.DoubleVar(value=3.0)
        ttk.Spinbox(frame, from_=0.5, to=120, increment=0.5,
                    textvariable=self.duration_var, width=8).grid(
            row=3, column=1, sticky="w", padx=4, pady=2)
        ttk.Label(frame, text="Положение:").grid(row=4, column=0, sticky="w", padx=4)
        self.position_var = tk.StringVar()
        ttk.Combobox(frame, textvariable=self.position_var, state="readonly",
                     values=list(POSITIONS.values())).grid(row=4, column=1, sticky="ew", padx=4)
        ttk.Button(frame, text="Применить к сцене", command=self.apply_scene).grid(
            row=5, column=0, columnspan=2, pady=6)

    def build_style_panel(self):
        frame = ttk.LabelFrame(self.root, text="Оформление видео")
        frame.grid(row=1, column=1, sticky="nsew", padx=6, pady=6)
        self.resolution_var = tk.StringVar()
        self.fps_var = tk.StringVar()
        self.font_var = tk.StringVar()
        self.size_var = tk.IntVar()
        rows = [
            ("Разрешение:", ttk.Combobox(frame, textvariable=self.resolution_var,
                                         state="readonly", values=list(RESOLUTIONS))),
            ("Кадров в секунду:", ttk.Combobox(frame, textvariable=self.fps_var,
                                              state="readonly", values=FPS_VALUES)),
            ("Шрифт:", ttk.Combobox(frame, textvariable=self.font_var,
                                    state="readonly", values=list(FONTS))),
            ("Размер шрифта:", ttk.Spinbox(frame, from_=10, to=200,
                                           textvariable=self.size_var, width=8)),
        ]
        for row, (label, widget) in enumerate(rows):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", padx=4, pady=2)
            widget.grid(row=row, column=1, sticky="ew", padx=4, pady=2)
        colors = ttk.Frame(frame)
        colors.grid(row=4, column=0, columnspan=2, sticky="w", padx=4, pady=4)
        self.text_color_btn = tk.Button(colors, text="Цвет текста", width=12,
                                        command=lambda: self.pick_color("text_color"))
        self.text_color_btn.pack(side="left", padx=2)
        self.bg_color_btn = tk.Button(colors, text="Цвет фона", width=12,
                                      command=lambda: self.pick_color("bg_color"))
        self.bg_color_btn.pack(side="left", padx=2)
        images = ttk.Frame(frame)
        images.grid(row=5, column=0, columnspan=2, sticky="w", padx=4, pady=2)
        ttk.Button(images, text="Картинка фона...", command=self.pick_bg_image).pack(side="left")
        ttk.Button(images, text="Убрать", command=self.clear_bg_image).pack(side="left")
        ttk.Button(frame, text="Применить оформление", command=self.apply_style).grid(
            row=6, column=0, columnspan=2, pady=6)

    def build_preview(self):
        frame = ttk.LabelFrame(self.root, text="Предпросмотр")
        frame.grid(row=0, column=2, rowspan=2, sticky="nsew", padx=6, pady=6)
        self.canvas = tk.Canvas(frame, width=PREVIEW_WIDTH, height=PREVIEW_HEIGHT,
                                bg="black", highlightthickness=0)
        self.canvas.pack(padx=4, pady=4)
        self.time_var = tk.DoubleVar(value=0.0)
        self.time_scale = ttk.Scale(frame, from_=0, to=1, variable=self.time_var,
                                    command=lambda v: self.update_preview())
        self.time_scale.pack(fill="x", padx=4)
        self.time_label = ttk.Label(frame, text="0.0 / 0.0 с")
        self.time_label.pack()
        controls = ttk.Frame(frame)
        controls.pack(pady=4)
        ttk.Button(controls, text="▶ Просмотр", command=self.play).pack(side="left", padx=2)
        ttk.Button(controls, text="■ Стоп", command=self.stop).pack(side="left", padx=2)
        ttk.Button(controls, text="Сохранить кадр (PNG)",
                   command=self.save_frame).pack(side="left", padx=2)
        export = ttk.Frame(frame)
        export.pack(fill="x", pady=8, padx=4)
        self.export_btn = ttk.Button(export, text="Экспорт видео", command=self.start_export)
        self.export_btn.pack(side="left")
        self.cancel_btn = ttk.Button(export, text="Отмена", state="disabled",
                                     command=self.request_cancel)
        self.cancel_btn.pack(side="left", padx=4)
        ttk.Checkbutton(export, text="Прозрачный фон (MOV)", variable=self.transparent_var,
                        command=self.update_preview).pack(side="left", padx=8)
        self.progress = ttk.Progressbar(frame, maximum=100)
        self.progress.pack(fill="x", padx=4)
        self.status = ttk.Label(frame, text="Готово")
        self.status.pack(anchor="w", padx=4, pady=4)
        self.root.columnconfigure(2, weight=1)
        self.root.rowconfigure(0, weight=1)

    # ---------- синхронизация окна и данных ----------

    def refresh_all(self):
        """Перерисовывает все элементы окна по данным проекта."""
        self.refresh_scene_list(select=0)
        style = self.project.style
        for label, size in RESOLUTIONS.items():
            if size == (style.width, style.height):
                self.resolution_var.set(label)
        self.fps_var.set(str(style.fps))
        self.font_var.set(style.font_name)
        self.size_var.set(style.font_size)
        self.paint_color_buttons()
        self.update_preview()

    def refresh_scene_list(self, select=None):
        self.scene_list.delete(0, "end")
        # в списке видно, с какой по какую секунду идёт каждая сцена
        starts = self.project.scene_starts()
        for number, (scene, start) in enumerate(zip(self.project.scenes, starts), start=1):
            period = f"{format_time(start)}–{format_time(start + scene.duration)}"
            self.scene_list.insert("end", f"{number}. [{period}] {scene.title()}")
        if select is not None and self.project.scenes:
            select = max(0, min(select, len(self.project.scenes) - 1))
            self.scene_list.selection_set(select)
            self.on_select_scene()
        total = self.project.total_duration()
        self.time_scale.config(to=max(total, 0.1))

    def selected_index(self):
        selection = self.scene_list.curselection()
        return selection[0] if selection else None

    def on_select_scene(self):
        index = self.selected_index()
        if index is None:
            return
        scene = self.project.scenes[index]
        self.text_box.delete("1.0", "end")
        self.text_box.insert("1.0", scene.text)
        self.effect_var.set(EFFECTS[scene.effect])
        self.duration_var.set(scene.duration)
        self.position_var.set(POSITIONS[scene.position])
        # перематываем предпросмотр на середину выбранной сцены
        start = sum(s.duration for s in self.project.scenes[:index])
        self.time_var.set(start + scene.duration / 2)
        self.update_preview()

    # ---------- действия со сценами ----------

    def add_scene(self):
        index = self.selected_index()
        position = len(self.project.scenes) if index is None else index + 1
        self.project.scenes.insert(position, Scene())
        self.refresh_scene_list(select=position)

    def delete_scene(self):
        index = self.selected_index()
        if index is None:
            return
        if len(self.project.scenes) == 1:
            messagebox.showwarning("Удаление", "В проекте должна остаться хотя бы одна сцена")
            return
        del self.project.scenes[index]
        self.refresh_scene_list(select=index)

    def move_scene(self, step):
        index = self.selected_index()
        if index is None:
            return
        new_index = index + step
        if 0 <= new_index < len(self.project.scenes):
            scenes = self.project.scenes
            scenes[index], scenes[new_index] = scenes[new_index], scenes[index]
            self.refresh_scene_list(select=new_index)

    def apply_scene(self):
        index = self.selected_index()
        if index is None:
            return
        try:
            duration = float(self.duration_var.get())
        except (tk.TclError, ValueError):
            messagebox.showerror("Ошибка", "Длительность должна быть числом")
            return
        scene = Scene(
            text=self.text_box.get("1.0", "end").rstrip("\n"),
            effect=EFFECT_BY_LABEL.get(self.effect_var.get(), "fade"),
            duration=duration,
            position=POSITION_BY_LABEL.get(self.position_var.get(), "center"),
        )
        errors = scene.validate()
        if errors:
            messagebox.showerror("Ошибка в сцене", "\n".join(errors))
            return
        self.project.scenes[index] = scene
        self.refresh_scene_list(select=index)
        self.status.config(text="Сцена обновлена")

    # ---------- оформление ----------

    def apply_style(self):
        style = self.project.style
        old = (style.width, style.height, style.fps, style.font_name, style.font_size)
        try:
            style.width, style.height = RESOLUTIONS[self.resolution_var.get()]
            style.fps = int(self.fps_var.get())
            style.font_name = self.font_var.get()
            style.font_size = int(self.size_var.get())
        except (KeyError, ValueError, tk.TclError):
            style.width, style.height, style.fps, style.font_name, style.font_size = old
            messagebox.showerror("Ошибка", "Проверьте параметры оформления")
            return
        errors = style.validate()
        if errors:
            style.width, style.height, style.fps, style.font_name, style.font_size = old
            messagebox.showerror("Ошибка в оформлении", "\n".join(errors))
            return
        self.update_preview()
        self.status.config(text="Оформление применено")

    def paint_color_buttons(self):
        """Красит кнопки в выбранные цвета, подпись — контрастным цветом."""
        for button, color in ((self.text_color_btn, self.project.style.text_color),
                              (self.bg_color_btn, self.project.style.bg_color)):
            red, green, blue = (int(color[i:i + 2], 16) for i in (1, 3, 5))
            brightness = 0.299 * red + 0.587 * green + 0.114 * blue
            text = "#000000" if brightness > 128 else "#FFFFFF"
            button.config(bg=color, fg=text, activebackground=color, activeforeground=text)

    def pick_color(self, attribute):
        current = getattr(self.project.style, attribute)
        result = colorchooser.askcolor(color=current, title="Выберите цвет")
        if result[1]:
            setattr(self.project.style, attribute, result[1].upper())
            self.paint_color_buttons()
            self.update_preview()

    def pick_bg_image(self):
        path = filedialog.askopenfilename(
            title="Картинка фона",
            filetypes=[("Изображения", "*.png *.jpg *.jpeg *.bmp"), ("Все файлы", "*.*")])
        if path:
            self.project.style.bg_image = path
            self.update_preview()

    def clear_bg_image(self):
        self.project.style.bg_image = ""
        self.update_preview()

    # ---------- предпросмотр ----------

    def update_preview(self):
        total = self.project.total_duration()
        t = min(self.time_var.get(), total)
        try:
            image = render_preview(self.project, t, PREVIEW_WIDTH, self.transparent_var.get())
        except OSError as error:
            self.status.config(text=f"Ошибка предпросмотра: {error}")
            return
        image.thumbnail((PREVIEW_WIDTH, PREVIEW_HEIGHT))
        self.preview_image = ImageTk.PhotoImage(image)
        self.canvas.delete("all")
        self.canvas.create_image(PREVIEW_WIDTH // 2, PREVIEW_HEIGHT // 2,
                                 image=self.preview_image)
        self.time_label.config(text=f"{t:.1f} / {total:.1f} с")

    def play(self):
        if self.playing:
            return
        if self.time_var.get() >= self.project.total_duration() - 0.05:
            self.time_var.set(0.0)
        self.playing = True
        self.play_step()

    def play_step(self):
        if not self.playing:
            return
        t = self.time_var.get() + 1 / PREVIEW_FPS
        if t > self.project.total_duration():
            self.playing = False
            return
        self.time_var.set(t)
        self.update_preview()
        self.root.after(int(1000 / PREVIEW_FPS), self.play_step)

    def stop(self):
        self.playing = False

    def save_frame(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".png", filetypes=[("PNG", "*.png")], title="Сохранить кадр")
        if path:
            export_frame(self.project, self.time_var.get(), path, self.transparent_var.get())
            self.status.config(text=f"Кадр сохранён: {path}")

    # ---------- экспорт видео (в отдельном потоке) ----------

    def start_export(self):
        errors = self.project.validate()
        if errors:
            messagebox.showerror("Нельзя экспортировать", "\n".join(errors))
            return
        transparent = self.transparent_var.get()
        if transparent:
            extension, kind = ".mov", ("Видео MOV с прозрачностью", "*.mov")
        else:
            extension, kind = ".mp4", ("Видео MP4", "*.mp4")
        path = filedialog.asksaveasfilename(
            defaultextension=extension, filetypes=[kind], title="Сохранить видео")
        if not path:
            return
        self.stop()
        self.cancel_export = False
        self.export_btn.config(state="disabled")
        self.cancel_btn.config(state="normal")
        self.progress["value"] = 0
        self.status.config(text="Идёт экспорт...")
        # значение галочки читаем здесь: из другого потока трогать окно нельзя
        worker = threading.Thread(target=self.export_worker, args=(path, transparent),
                                  daemon=True)
        worker.start()
        self.root.after(100, self.check_export_queue)

    def export_worker(self, path, transparent=False):
        """Работает в отдельном потоке, чтобы окно не зависало.

        С окном напрямую не работает: отправляет сообщения в очередь.
        """
        def on_progress(done, total):
            self.export_queue.put(("progress", done, total))
        try:
            export_video(self.project, path, progress=on_progress,
                         is_cancelled=lambda: self.cancel_export, transparent=transparent)
            self.export_queue.put(("done", path, None))
        except ExportCancelled:
            self.export_queue.put(("cancelled", None, None))
        except Exception as error:   # покажем любую ошибку пользователю
            self.export_queue.put(("error", str(error), None))

    def check_export_queue(self):
        finished = False
        while not self.export_queue.empty():
            kind, first, second = self.export_queue.get()
            if kind == "progress":
                self.progress["value"] = first * 100 / second
                self.status.config(text=f"Экспорт: кадр {first} из {second}")
            else:
                finished = True
                if kind == "done":
                    self.status.config(text=f"Видео сохранено: {first}")
                    messagebox.showinfo("Готово", f"Видео сохранено:\n{first}")
                elif kind == "cancelled":
                    self.status.config(text="Экспорт отменён")
                else:
                    self.status.config(text="Ошибка экспорта")
                    messagebox.showerror("Ошибка экспорта", first)
        if finished:
            self.export_btn.config(state="normal")
            self.cancel_btn.config(state="disabled")
        else:
            self.root.after(100, self.check_export_queue)

    def request_cancel(self):
        self.cancel_export = True

    # ---------- файлы проекта ----------

    def new_project(self):
        if messagebox.askyesno("Новый проект", "Начать новый проект? Несохранённое пропадёт."):
            self.project = Project(scenes=[Scene()])
            self.refresh_all()

    def open_project(self):
        path = filedialog.askopenfilename(
            title="Открыть проект", filetypes=[("Проект титров", "*.json")])
        if path:
            self.load_from(path)

    def load_from(self, path):
        try:
            self.project = load_project(path)
        except StorageError as error:
            messagebox.showerror("Ошибка открытия", str(error))
            return
        self.refresh_all()
        self.status.config(text=f"Открыт: {path}")

    def save_project(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".json", filetypes=[("Проект титров", "*.json")],
            title="Сохранить проект")
        if path:
            save_project(self.project, path)
            self.status.config(text=f"Проект сохранён: {path}")

    def show_about(self):
        messagebox.showinfo(
            "О программе",
            "TitleGen — генератор видеотитров\n"
            "Курсовая работа, РТУ МИРЭА, 2026\n"
            "Лицензия MIT")


def run():
    root = tk.Tk()
    MainWindow(root)
    root.mainloop()
