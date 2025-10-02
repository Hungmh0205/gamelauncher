import ctypes
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import os
import subprocess
import sys
from pathlib import Path
import json
import requests
import threading
from PIL import Image, ImageTk, ImageDraw, ImageFont
import win32gui
import win32con
import win32ui
from ctypes import windll

def is_admin():
    """Kiểm tra quyền admin"""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

def run_as_admin():
    """Chạy chương trình với quyền admin"""
    if is_admin():
        return True
    else:
        # Yêu cầu quyền admin
        ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, " ".join(sys.argv), None, 1
        )
        return False

# Kiểm tra quyền admin ngay khi import
if not run_as_admin():
    sys.exit()

class FinalGameLauncher:
    def __init__(self, root):
        self.root = root
        self.root.title("Game Launcher")
        self.root.geometry("1200x800")
        self.root.configure(bg='#1a1a1a')
        self.root.state('zoomed')  # Fullscreen
        
        # Tạo thư mục games nếu chưa có
        self.games_dir = Path("games")
        self.games_dir.mkdir(exist_ok=True)
        
        # Tạo thư mục icons nếu chưa có
        self.icons_dir = Path("icons")
        self.icons_dir.mkdir(exist_ok=True)
        
        # File lưu thông tin game
        self.games_info_file = Path("games_info.json")
        self.games_info = self.load_games_info()
        
        # Cache cho artwork
        self.artwork_cache = {}
        self.games_list = []
        
        # Drag & drop variables
        self.drag_data = {"item": None, "index": None}
        self.drag_start_pos = None
        
        # Hover animation variables
        self.hover_timer = None
        self.original_images = {}  # Lưu kích thước gốc
        self.animation_timer = None
        
        # IGDB API credentials
        self.igdb_client_id = "2mlrtt5t5qvyt4mpfxuwjbm7g7p96a"
        self.igdb_client_secret = "endftoec5fmb41fftskgk0d2gfh6e6"
        self.igdb_token = None
        
        # Đã kiểm tra quyền admin ở global
        self.is_admin = True
        print("✅ Running with administrator privileges")
        
        # Set window icon
        self.set_window_icon()
        
        # Tạo giao diện
        self.setup_ui()
        self.scan_games()
        
    def show_loading_overlay(self, message="Vui lòng chờ..."):
        """Hiển thị layer loading với blur effect"""
        # Tạo overlay window
        self.overlay = tk.Toplevel(self.root)
        self.overlay.title("Loading")
        self.overlay.geometry("400x200")
        self.overlay.configure(bg='#000000')
        self.overlay.attributes('-alpha', 0.8)  # Semi-transparent
        self.overlay.overrideredirect(True)  # Remove title bar
        self.overlay.attributes('-topmost', True)  # Always on top
        
        # Center the overlay
        self.overlay.update_idletasks()
        x = (self.overlay.winfo_screenwidth() // 2) - (400 // 2)
        y = (self.overlay.winfo_screenheight() // 2) - (200 // 2)
        self.overlay.geometry(f"400x200+{x}+{y}")
        
        # Main frame
        main_frame = tk.Frame(self.overlay, bg='#1a1a1a', relief=tk.RAISED, bd=2)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Loading message
        message_label = tk.Label(main_frame, text=message, 
                               font=('Arial', 14, 'bold'), 
                               bg='#1a1a1a', fg='#ffffff')
        message_label.pack(pady=20)
        
        # Progress bar
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, 
                                          maximum=100, length=300, mode='determinate')
        self.progress_bar.pack(pady=10)
        
        # Status label
        self.status_label = tk.Label(main_frame, text="Đang khởi tạo...", 
                                   font=('Arial', 10), 
                                   bg='#1a1a1a', fg='#888888')
        self.status_label.pack(pady=5)
        
        # Update display
        self.overlay.update()
        
    def update_progress(self, value, status=""):
        """Cập nhật thanh tiến trình"""
        if hasattr(self, 'progress_var'):
            self.progress_var.set(value)
            if status:
                self.status_label.config(text=status)
            self.overlay.update()
            
    def hide_loading_overlay(self):
        """Ẩn layer loading"""
        if hasattr(self, 'overlay'):
            self.overlay.destroy()
            delattr(self, 'overlay')
        
    def set_window_icon(self):
        """Đặt icon cho cửa sổ"""
        try:
            # Kiểm tra file icon.ico có tồn tại không
            icon_path = Path("icon.ico")
            if icon_path.exists():
                self.root.iconbitmap(str(icon_path))
                print("✅ Window icon set: icon.ico")
            else:
                print("⚠️ Icon file not found: icon.ico")
        except Exception as e:
            print(f"❌ Error setting window icon: {e}")
            
    def load_youtube_music_icon(self, button):
        """Load icon cho nút YouTube Music"""
        try:
            # Kiểm tra file music.ico có tồn tại không
            icon_path = Path("app/music.ico")
            if icon_path.exists():
                # Load icon và resize
                icon_image = Image.open(icon_path)
                icon_image = icon_image.resize((20, 20), Image.Resampling.LANCZOS)
                icon_photo = ImageTk.PhotoImage(icon_image)
                
                # Đặt icon cho button
                button.configure(image=icon_photo, text="")
                button.image = icon_photo  # Giữ reference
                print("✅ YouTube Music icon loaded")
            else:
                # Fallback: sử dụng text icon
                button.configure(text="🎵", image="")
                print("⚠️ YouTube Music icon not found, using text icon")
        except Exception as e:
            print(f"❌ Error loading YouTube Music icon: {e}")
    
    def load_cheat_engine_icon(self, button):
        """Load icon cho nút Cheat Engine"""
        try:
            # Kiểm tra file cheat.ico có tồn tại không
            icon_path = Path("app/cheat.ico")
            if icon_path.exists():
                # Load icon và resize
                icon_image = Image.open(icon_path)
                icon_image = icon_image.resize((20, 20), Image.Resampling.LANCZOS)
                icon_photo = ImageTk.PhotoImage(icon_image)
                
                # Đặt icon cho button
                button.configure(image=icon_photo, text="")
                button.image = icon_photo  # Giữ reference
                print("✅ Cheat Engine icon loaded")
            else:
                # Fallback: sử dụng text icon
                button.configure(text="🎯", image="")
                print("⚠️ Cheat Engine icon not found, using text icon")
        except Exception as e:
            print(f"❌ Error loading Cheat Engine icon: {e}")
            # Fallback: sử dụng text icon
            button.configure(text="🎯", image="")
            
    def launch_youtube_music(self):
        """Chạy YouTube Music"""
        try:
            youtube_music_path = r"C:\Users\Dell\AppData\Local\Programs\youtube-music\YouTube Music.exe"
            
            # Kiểm tra file có tồn tại không
            if not os.path.exists(youtube_music_path):
                messagebox.showerror("Error", f"YouTube Music not found at:\n{youtube_music_path}\n\nPlease check if YouTube Music is installed.")
                return
            
            # Chạy YouTube Music
            subprocess.Popen([youtube_music_path])
            print(f"🎵 Launched YouTube Music: {youtube_music_path}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Could not launch YouTube Music:\n{str(e)}")
    
    def launch_cheat_engine(self):
        """Chạy Cheat Engine"""
        try:
            cheat_engine_path = r"C:\Program Files\Cheat Engine\Cheat Engine.exe"
            
            # Kiểm tra file có tồn tại không
            if not os.path.exists(cheat_engine_path):
                messagebox.showerror("Error", f"Cheat Engine not found at:\n{cheat_engine_path}\n\nPlease check if Cheat Engine is installed.")
                return
            
            # Chạy Cheat Engine
            subprocess.Popen([cheat_engine_path])
            print(f"🎯 Launched Cheat Engine: {cheat_engine_path}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Could not launch Cheat Engine:\n{str(e)}")
            print(f"❌ Error launching Cheat Engine: {e}")
        
    def setup_ui(self):
        """Tạo giao diện hiện đại"""
        # Main container
        main_container = tk.Frame(self.root, bg='#1a1a1a')
        main_container.pack(fill=tk.BOTH, expand=True)

        # Sidebar (left)
        sidebar = self.create_sidebar(main_container)
        sidebar.pack(side=tk.LEFT, fill=tk.Y, padx=(10, 0), pady=10)

        # Content area (right)
        content_container = tk.Frame(main_container, bg='#1a1a1a')
        content_container.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        # Main content area (bên phải sidebar)
        self.create_main_content(content_container)

    def create_sidebar(self, parent):
        """Tạo sidebar bên trái"""
        sidebar = tk.Frame(parent, bg='#0d1117', width=220)
        sidebar.pack_propagate(False)

        # Header/brand
        brand = tk.Frame(sidebar, bg='#0d1117')
        brand.pack(fill=tk.X, pady=(10, 20))
        tk.Label(brand, text="🎮", font=('Arial', 24), bg='#0d1117', fg='white').pack(side=tk.LEFT, padx=(16, 8))
        tk.Label(brand, text="Game Launcher", font=('Arial', 12, 'bold'), bg='#0d1117', fg='white').pack(side=tk.LEFT)

        # Helper to create buttons
        def add_btn(text, cmd, emoji=None, bg='#21262d'):
            label = f"{emoji}  {text}" if emoji else text
            btn = tk.Button(sidebar, text=label, font=('Arial', 11, 'bold'),
                            bg=bg, fg='white', activebackground='#30363d', activeforeground='white',
                            relief=tk.FLAT, padx=16, pady=12, command=cmd, anchor='w')
            btn.pack(fill=tk.X, padx=12, pady=6)
            return btn

        # Navigation / actions
        add_btn("Home", self.refresh_games, emoji="🏠")
        add_btn("Add Game", self.add_game, emoji="➕", bg='#238636')
        add_btn("Refresh", self.refresh_games, emoji="🔄", bg='#1f6feb')
        add_btn("Quick Boost", self.quick_boost, emoji="⚡", bg='#ff6b35')

        # Tools
        tk.Label(sidebar, text="Tools", font=('Arial', 10, 'bold'), bg='#0d1117', fg='#8b949e').pack(anchor='w', padx=16, pady=(16, 6))
        add_btn("Volume Mixer", self.open_volume_mixer, emoji="🔊")
        add_btn("YouTube Music", self.launch_youtube_music, emoji="🎵")
        add_btn("Cheat Engine", self.launch_cheat_engine, emoji="🎯")

        # Footer / Exit
        tk.Label(sidebar, text=" ", bg='#0d1117').pack(expand=True, fill=tk.BOTH)
        add_btn("Exit", self.root.quit, emoji="🚪", bg='#6e7681')

        return sidebar

    def open_volume_mixer(self):
        """Mở cửa sổ Volume Mixer để điều chỉnh âm lượng từng app"""
        try:
            from pycaw.pycaw import AudioUtilities
            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import ISimpleAudioVolume
        except Exception:
            messagebox.showerror(
                "Missing dependency",
                "Volume Mixer requires packages:\n  pip install pycaw comtypes\n\nPlease install and try again."
            )
            return

        # Tạo window
        mixer = tk.Toplevel(self.root)
        mixer.title("Volume Mixer")
        mixer.geometry("520x560")
        mixer.configure(bg='#1a1a1a')
        mixer.transient(self.root)

        header = tk.Frame(mixer, bg='#1a1a1a')
        header.pack(fill=tk.X, padx=12, pady=(12, 6))
        tk.Label(header, text="🔊 Volume Mixer", font=('Arial', 14, 'bold'), bg='#1a1a1a', fg='white').pack(side=tk.LEFT)
        tk.Button(header, text="Refresh", font=('Arial', 10, 'bold'), bg='#1f6feb', fg='white', relief=tk.FLAT,
                  padx=12, pady=6, command=lambda: self._populate_mixer_list(list_frame)).pack(side=tk.RIGHT)

        # List container with canvas + scrollbar
        container = tk.Frame(mixer, bg='#1a1a1a')
        container.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)

        canvas = tk.Canvas(container, bg='#1a1a1a', highlightthickness=0)
        vbar = tk.Scrollbar(container, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=vbar.set)

        content = tk.Frame(canvas, bg='#1a1a1a')
        canvas.create_window((0, 0), window=content, anchor='nw')
        content.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vbar.pack(side=tk.RIGHT, fill=tk.Y)

        list_frame = content

        # Lưu tham chiếu window để refresh
        mixer.list_frame = list_frame
        self._populate_mixer_list(list_frame)

    def _populate_mixer_list(self, list_frame):
        """Hiển thị danh sách sessions với slider âm lượng và mute"""
        # Clear
        for w in list_frame.winfo_children():
            w.destroy()

        try:
            from pycaw.pycaw import AudioUtilities
        except Exception:
            tk.Label(list_frame, text="pycaw not installed", bg='#1a1a1a', fg='#8b949e').pack()
            return

        sessions = AudioUtilities.GetAllSessions()

        if not sessions:
            tk.Label(list_frame, text="No audio sessions.", bg='#1a1a1a', fg='#8b949e', font=('Arial', 11)).pack(pady=12)
            return

        for s in sessions:
            # Bỏ các session không có control (system sounds vẫn có thể có)
            simple = s._ctl.QueryInterface
            try:
                from pycaw.pycaw import ISimpleAudioVolume
                vol = s._ctl.QueryInterface(ISimpleAudioVolume)
            except Exception:
                continue

            app_name = "System Sounds"
            if s.Process and s.Process.name():
                app_name = s.Process.name()

            row = tk.Frame(list_frame, bg='#21262d')
            row.pack(fill=tk.X, padx=4, pady=6)

            name = tk.Label(row, text=app_name, font=('Arial', 11, 'bold'), bg='#21262d', fg='white')
            name.pack(side=tk.LEFT, padx=10)

            # Slider 0..100
            try:
                current = int(round(vol.GetMasterVolume() * 100))
                is_muted = bool(vol.GetMute())
            except Exception:
                current = 100
                is_muted = False

            slider_var = tk.IntVar(value=current)

            def make_on_change(vref, vobj=vol):
                def _on_change(_evt=None):
                    try:
                        v = max(0, min(100, vref.get())) / 100.0
                        vobj.SetMasterVolume(v, None)
                    except Exception:
                        pass
                return _on_change

            slider = tk.Scale(row, from_=0, to=100, orient=tk.HORIZONTAL, variable=slider_var,
                              command=lambda _e=None, cb=None: None, length=260,
                              bg='#21262d', troughcolor='#0d1117', fg='white', highlightthickness=0)
            slider.pack(side=tk.LEFT, padx=10, pady=8)
            # Bind release to set volume (avoid spamming)
            slider.bind('<ButtonRelease-1>', lambda e, cb=make_on_change(slider_var): cb())

            mute_var = tk.BooleanVar(value=is_muted)

            def make_toggle(mref, vobj=vol, sv=slider_var):
                def _toggle():
                    try:
                        vobj.SetMute(bool(mref.get()), None)
                    except Exception:
                        pass
                return _toggle

            mute_btn = tk.Checkbutton(row, text="Mute", variable=mute_var, onvalue=True, offvalue=False,
                                      command=make_toggle(mute_var), bg='#21262d', fg='white', selectcolor='#30363d',
                                      activebackground='#30363d')
            mute_btn.pack(side=tk.RIGHT, padx=10)
        
        
    def create_main_content(self, parent):
        """Tạo khu vực nội dung chính"""
        # Header
        header = tk.Frame(parent, bg='#1a1a1a', height=80)
        header.pack(fill=tk.X, padx=(10, 20), pady=(10, 0))
        header.pack_propagate(False)
        
        # Title
        title_label = tk.Label(header, text="🎮 Game Launcher", font=('Arial', 24, 'bold'),
                              bg='#1a1a1a', fg='white')
        title_label.pack(side=tk.LEFT, pady=20)
        
        # Right side controls
        controls_frame = tk.Frame(header, bg='#1a1a1a')
        controls_frame.pack(side=tk.RIGHT, pady=20, padx=(20, 0))
        # (Đã di chuyển các nút hành động sang sidebar; chỉ giữ lại ô tìm kiếm ở góc phải)
        
        # Search bar
        search_frame = tk.Frame(controls_frame, bg='#21262d', relief=tk.FLAT, bd=1)
        search_frame.pack(side=tk.RIGHT, padx=(0, 10))
        
        self.search_var = tk.StringVar()
        self.search_var.trace('w', self.on_search_change)
        search_entry = tk.Entry(search_frame, textvariable=self.search_var, font=('Arial', 12), bg='#21262d',
                               fg='white', relief=tk.FLAT, bd=0, width=30)
        search_entry.pack(side=tk.LEFT, padx=15, pady=10)
        search_entry.insert(0, "Search games...")
        search_entry.bind('<FocusIn>', self.on_search_focus_in)
        search_entry.bind('<FocusOut>', self.on_search_focus_out)
        
        search_icon = tk.Label(search_frame, text="🔍", font=('Arial', 12),
                              bg='#21262d', fg='#8b949e')
        search_icon.pack(side=tk.RIGHT, padx=15, pady=10)
        
        # Games grid
        self.create_games_grid(parent)
        
    def create_games_grid(self, parent):
        """Tạo lưới game"""
        # Container cho grid
        grid_container = tk.Frame(parent, bg='#1a1a1a')
        grid_container.pack(fill=tk.BOTH, expand=True, padx=(10, 20), pady=(10, 20))
        
        # Canvas với scrollbar
        canvas = tk.Canvas(grid_container, bg='#1a1a1a', highlightthickness=0)
        scrollbar = tk.Scrollbar(grid_container, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg='#1a1a1a')
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Bind mousewheel
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        
        self.games_container = scrollable_frame
        self.canvas = canvas
        
    def create_game_card(self, game, row, col):
        """Tạo card cho một game"""
        # Card frame với kích thước cố định
        card = tk.Frame(self.games_container, bg='#21262d', relief=tk.FLAT, bd=1, 
                       width=200, height=280)  # Kích thước cố định
        card.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
        card.pack_propagate(False)  # Không cho phép thay đổi kích thước
        
        # Thêm thuộc tính để track vị trí
        card.game_data = game
        card.row = row
        card.col = col
        
        # Configure grid weights
        self.games_container.grid_columnconfigure(col, weight=1)
        
        # Game image với kích thước cố định
        image_frame = tk.Frame(card, bg='#21262d', height=200, width=180)
        image_frame.pack(padx=10, pady=(10, 5))
        image_frame.pack_propagate(False)  # Không cho phép thay đổi kích thước
        
        # Get game artwork
        artwork_image = self.get_game_artwork(game)
        
        # Image label với kích thước cố định
        img_label = tk.Label(image_frame, image=artwork_image, bg='#21262d', 
                           width=180, height=200)
        img_label.pack()
        
        # Game info với kích thước cố định
        info_frame = tk.Frame(card, bg='#21262d', height=60, width=180)
        info_frame.pack(padx=10, pady=(0, 10))
        info_frame.pack_propagate(False)  # Không cho phép thay đổi kích thước
        
        # Game name với kích thước cố định
        name_label = tk.Label(info_frame, text=game['name'], font=('Arial', 11, 'bold'),
                             bg='#21262d', fg='white', wraplength=160, 
                             width=20, height=2, justify='left')
        name_label.pack(anchor='w', pady=(5, 0))
        
        # Game type với kích thước cố định
        type_label = tk.Label(info_frame, text=game['type'], font=('Arial', 9),
                             bg='#21262d', fg='#8b949e', width=20)
        type_label.pack(anchor='w', pady=(2, 5))
        
        # Hover effects với animation
        def on_card_enter(event):
            # Cancel any existing timers for this specific card
            if hasattr(card, 'hover_timer') and card.hover_timer:
                self.root.after_cancel(card.hover_timer)
            if hasattr(card, 'animation_timer') and card.animation_timer:
                self.root.after_cancel(card.animation_timer)
            
            # Immediate brightness effect
            card.configure(bg='#30363d')
            image_frame.configure(bg='#30363d')
            info_frame.configure(bg='#30363d')
            name_label.configure(bg='#30363d')
            type_label.configure(bg='#30363d')
            img_label.configure(bg='#30363d')
            
            # Start timer for zoom effect (delay 300ms)
            card.hover_timer = self.root.after(300, lambda: self.zoom_in_artwork(card, img_label, game))
            
        def on_card_leave(event):
            # Cancel timers for this specific card
            if hasattr(card, 'hover_timer') and card.hover_timer:
                self.root.after_cancel(card.hover_timer)
                card.hover_timer = None
            if hasattr(card, 'animation_timer') and card.animation_timer:
                self.root.after_cancel(card.animation_timer)
                card.animation_timer = None
            
            # Reset to original state
            card.configure(bg='#21262d')
            image_frame.configure(bg='#21262d')
            info_frame.configure(bg='#21262d')
            name_label.configure(bg='#21262d')
            type_label.configure(bg='#21262d')
            img_label.configure(bg='#21262d')
            
            # Reset image to original size
            self.zoom_out_artwork(card, img_label, game)
            
        card.bind('<Enter>', on_card_enter)
        card.bind('<Leave>', on_card_leave)
        
        # Drag & Drop events
        def on_drag_start(event):
            self.drag_start_pos = (event.x_root, event.y_root)
            self.drag_data["item"] = card
            self.drag_data["index"] = row * 6 + col  # Calculate linear index
            card.configure(relief=tk.RAISED, bd=3)
            print(f"🖱️ Started dragging: {game['name']}")
            
        def on_drag_motion(event):
            if self.drag_data["item"]:
                # Visual feedback during drag
                card.configure(bg='#404040')
                
        def on_drag_end(event):
            if self.drag_data["item"]:
                # Check if it's a click (small movement) or drag
                if self.drag_start_pos:
                    dx = abs(event.x_root - self.drag_start_pos[0])
                    dy = abs(event.y_root - self.drag_start_pos[1])
                    
                    # If movement is small, treat as click
                    if dx < 5 and dy < 5:
                        # Show popup menu
                        self.show_game_menu(game, card)
                    else:
                        # Find drop target
                        target_card = self.find_drop_target(event.x_root, event.y_root)
                        if target_card and target_card != card:
                            self.swap_games(card, target_card)
                
                # Reset visual state
                card.configure(relief=tk.FLAT, bd=1, bg='#21262d')
                self.drag_data["item"] = None
                self.drag_data["index"] = None
                
            
        # Bind drag events
        card.bind('<Button-1>', on_drag_start)
        card.bind('<B1-Motion>', on_drag_motion)
        card.bind('<ButtonRelease-1>', on_drag_end)
        
        # Bind click events to child widgets
        image_frame.bind('<Button-1>', on_drag_start)
        image_frame.bind('<B1-Motion>', on_drag_motion)
        image_frame.bind('<ButtonRelease-1>', on_drag_end)
        
        info_frame.bind('<Button-1>', on_drag_start)
        info_frame.bind('<B1-Motion>', on_drag_motion)
        info_frame.bind('<ButtonRelease-1>', on_drag_end)
        
        name_label.bind('<Button-1>', on_drag_start)
        name_label.bind('<B1-Motion>', on_drag_motion)
        name_label.bind('<ButtonRelease-1>', on_drag_end)
        
        type_label.bind('<Button-1>', on_drag_start)
        type_label.bind('<B1-Motion>', on_drag_motion)
        type_label.bind('<ButtonRelease-1>', on_drag_end)
        
        img_label.bind('<Button-1>', on_drag_start)
        img_label.bind('<B1-Motion>', on_drag_motion)
        img_label.bind('<ButtonRelease-1>', on_drag_end)
        
        # Right click for context menu
        card.bind('<Button-3>', lambda e: self.show_game_menu(game, card))
        
    def show_games_grid(self):
        """Hiển thị lưới game"""
        # Clear existing games
        for widget in self.games_container.winfo_children():
            widget.destroy()
            
        if not self.games_list:
            # No games message
            no_games_frame = tk.Frame(self.games_container, bg='#1a1a1a')
            no_games_frame.pack(expand=True, fill=tk.BOTH)
            
            no_games_label = tk.Label(no_games_frame, 
                                    text="No games found!\nAdd some games to get started",
                                    font=('Arial', 16), bg='#1a1a1a', fg='#8b949e')
            no_games_label.pack(expand=True)
            return
            
        # Display games in grid (6 columns)
        cols = 6
        for i, game in enumerate(self.games_list):
            row = i // cols
            col = i % cols
            self.create_game_card(game, row, col)
            
        # Configure grid để các ô có kích thước bằng nhau
        for col in range(cols):
            self.games_container.grid_columnconfigure(col, weight=1, uniform="column")
            
    def scan_games(self):
        """Quét thư mục games để tìm shortcut và game"""
        self.games_list = []
        
        # Quét file .lnk (shortcut Windows)
        for file_path in self.games_dir.glob("*.lnk"):
            game_name = file_path.stem
            custom_name = self.games_info.get(str(file_path), {}).get('display_name', game_name)
            self.games_list.append({
                'name': custom_name,
                'original_name': game_name,
                'path': str(file_path),
                'type': 'shortcut'
            })
            
        # Quét file .exe
        for file_path in self.games_dir.glob("*.exe"):
            game_name = file_path.stem
            custom_name = self.games_info.get(str(file_path), {}).get('display_name', game_name)
            self.games_list.append({
                'name': custom_name,
                'original_name': game_name,
                'path': str(file_path),
                'type': 'executable'
            })
            
        # Quét thư mục con (có thể chứa game)
        for dir_path in self.games_dir.iterdir():
            if dir_path.is_dir():
                exe_files = list(dir_path.glob("*.exe"))
                if exe_files:
                    main_exe = exe_files[0]
                    custom_name = self.games_info.get(str(main_exe), {}).get('display_name', dir_path.name)
                    self.games_list.append({
                        'name': custom_name,
                        'original_name': dir_path.name,
                        'path': str(main_exe),
                        'type': 'folder'
                    })
                    
        # Load thứ tự game đã lưu
        self.load_game_order()
        self.show_games_grid()
        
    def get_game_artwork(self, game):
        """Lấy artwork cho game"""
        game_path = game['path']
        
        # Kiểm tra cache trước
        if game_path in self.artwork_cache:
            return self.artwork_cache[game_path]
            
        # Kiểm tra xem có artwork đã tải chưa
        game_info = self.games_info.get(game_path, {})
        artwork_filename = game_info.get('artwork_filename')
        
        if artwork_filename:
            # Kiểm tra file artwork có tồn tại không
            artwork_path = self.icons_dir / artwork_filename
            if artwork_path.exists():
                try:
                    print(f"✅ Using existing artwork: {artwork_filename}")
                    artwork_image = self.load_artwork_image(str(artwork_path), (180, 180))
                    self.artwork_cache[game_path] = artwork_image
                    return artwork_image
                except Exception as e:
                    print(f"❌ Error loading existing artwork: {e}")
        
        # Kiểm tra xem có artwork tùy chỉnh không (backward compatibility)
        custom_artwork_path = game_info.get('artwork_path')
        if custom_artwork_path and os.path.exists(custom_artwork_path):
            try:
                artwork_image = self.load_artwork_image(custom_artwork_path, (180, 180))
                self.artwork_cache[game_path] = artwork_image
                return artwork_image
            except:
                pass
        
        # Thử lấy artwork từ IGDB API (chỉ nếu chưa có)
        try:
            artwork_url = self.get_igdb_artwork(game['name'])
            if artwork_url:
                # Tải artwork trong background
                threading.Thread(target=self.download_igdb_artwork, 
                               args=(game_path, artwork_url), daemon=True).start()
        except Exception as e:
            print(f"IGDB API error for {game['name']}: {e}")
            
        # Tạo artwork đẹp dựa trên tên game
        artwork_image = self.create_beautiful_artwork(game['name'])
        self.artwork_cache[game_path] = artwork_image
        return artwork_image
        
    def create_beautiful_artwork(self, game_name):
        """Tạo artwork đẹp dựa trên tên game"""
        # Màu sắc dựa trên tên game
        colors = [
            ((255, 99, 132), (255, 159, 243)),   # Pink gradient
            ((54, 162, 235), (116, 185, 255)),   # Blue gradient
            ((255, 205, 86), (255, 223, 186)),   # Yellow gradient
            ((75, 192, 192), (129, 236, 236)),   # Teal gradient
            ((153, 102, 255), (201, 187, 255)),  # Purple gradient
            ((255, 159, 64), (255, 195, 113)),   # Orange gradient
            ((199, 199, 199), (255, 255, 255)),  # Gray gradient
            ((83, 102, 255), (129, 140, 248)),   # Indigo gradient
        ]
        
        # Chọn màu dựa trên hash của tên
        color_index = hash(game_name) % len(colors)
        start_color, end_color = colors[color_index]
        
        # Tạo ảnh
        img = Image.new('RGBA', (180, 180), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        
        # Vẽ gradient background
        for i in range(180):
            ratio = i / 180
            r = int(start_color[0] + (end_color[0] - start_color[0]) * ratio)
            g = int(start_color[1] + (end_color[1] - start_color[1]) * ratio)
            b = int(start_color[2] + (end_color[2] - start_color[2]) * ratio)
            draw.rectangle([0, i, 180, i+1], fill=(r, g, b, 255))
        
        # Vẽ pattern
        self.draw_game_pattern(draw, game_name)
        
        # Vẽ text
        self.draw_game_text(draw, game_name)
        
        return ImageTk.PhotoImage(img)
        
    def draw_game_pattern(self, draw, game_name):
        """Vẽ pattern dựa trên tên game"""
        # Tạo pattern dựa trên ký tự đầu
        first_char = game_name[0].upper() if game_name else 'G'
        
        if first_char in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
            # Vẽ các vòng tròn
            for i in range(3):
                x = 30 + i * 40
                y = 30 + i * 30
                size = 20 - i * 5
                draw.ellipse([x, y, x + size, y + size], fill=(255, 255, 255, 30))
        else:
            # Vẽ các hình vuông
            for i in range(4):
                x = 20 + i * 35
                y = 20 + i * 25
                size = 15
                draw.rectangle([x, y, x + size, y + size], fill=(255, 255, 255, 30))
                
    def draw_game_text(self, draw, game_name):
        """Vẽ text tên game"""
        try:
            # Thử font lớn trước
            font_size = 24
            try:
                font = ImageFont.truetype("arial.ttf", font_size)
            except:
                font = ImageFont.load_default()
                
            # Tính kích thước text
            bbox = draw.textbbox((0, 0), game_name, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            
            # Nếu text quá dài, giảm font size
            if text_width > 160:
                font_size = 18
                try:
                    font = ImageFont.truetype("arial.ttf", font_size)
                except:
                    font = ImageFont.load_default()
                bbox = draw.textbbox((0, 0), game_name, font=font)
                text_width = bbox[2] - bbox[0]
                text_height = bbox[3] - bbox[1]
            
            # Vị trí text
            x = (180 - text_width) // 2
            y = 180 - text_height - 20
            
            # Vẽ shadow
            draw.text((x + 2, y + 2), game_name, fill=(0, 0, 0, 100), font=font)
            # Vẽ text chính
            draw.text((x, y), game_name, fill=(255, 255, 255, 255), font=font)
            
        except Exception as e:
            print(f"Error drawing text: {e}")
            
    def load_artwork_image(self, artwork_path, size=(180, 180)):
        """Load và resize artwork image"""
        try:
            image = Image.open(artwork_path)
            # Crop và resize để fit tỷ lệ
            image = self.crop_and_resize(image, size)
            return ImageTk.PhotoImage(image)
        except:
            return self.create_beautiful_artwork("Game")
            
    def crop_and_resize(self, image, size):
        """Crop và resize ảnh để fit tỷ lệ"""
        target_width, target_height = size
        
        # Tính tỷ lệ
        img_width, img_height = image.size
        target_ratio = target_width / target_height
        img_ratio = img_width / img_height
        
        if img_ratio > target_ratio:
            # Ảnh rộng hơn, crop chiều rộng
            new_width = int(img_height * target_ratio)
            left = (img_width - new_width) // 2
            image = image.crop((left, 0, left + new_width, img_height))
        else:
            # Ảnh cao hơn, crop chiều cao
            new_height = int(img_width / target_ratio)
            top = (img_height - new_height) // 2
            image = image.crop((0, top, img_width, top + new_height))
            
        # Resize về kích thước target
        return image.resize((target_width, target_height), Image.Resampling.LANCZOS)
        
    def show_game_menu(self, game, widget):
        """Hiển thị popup menu cho game"""
        menu = tk.Menu(self.root, tearoff=0, bg='#21262d', fg='white', 
                      activebackground='#30363d', activeforeground='white',
                      font=('Arial', 10))
        
        menu.add_command(label=f"🎮 Play {game['name']}", 
                        command=lambda: self.launch_game(game))
        menu.add_separator()
        menu.add_command(label="🖼️ Change Poster", 
                        command=lambda: self.change_game_artwork(game))
        menu.add_command(label="✏️    Rename", 
                        command=lambda: self.edit_game_name(game))
        menu.add_command(label="🗑️ Delete", 
                        command=lambda: self.delete_game(game))
        
        try:
            menu.tk_popup(widget.winfo_rootx() + widget.winfo_width()//2, 
                         widget.winfo_rooty() + widget.winfo_height()//2)
        except:
            pass
            
    def launch_game(self, game):
        """Chạy game"""
        try:
            if game['type'] == 'shortcut':
                subprocess.Popen([str(game['path'])], shell=True)
            else:
                subprocess.Popen([str(game['path'])])
                
            print(f"🎮 Launched game: {game['name']}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Could not launch game: {str(e)}")
            
    def change_game_artwork(self, game):
        """Đổi artwork cho game"""
        file_path = filedialog.askopenfilename(
            title="Choose artwork for game",
            filetypes=[
                ("Image files", "*.png;*.jpg;*.jpeg;*.bmp"),
                ("PNG files", "*.png"),
                ("JPEG files", "*.jpg;*.jpeg"),
                ("All files", "*.*")
            ]
        )
        
        if file_path:
            try:
                artwork_name = f"{Path(game['path']).stem}_custom_artwork.jpg"
                artwork_path = self.icons_dir / artwork_name
                
                image = Image.open(file_path)
                # Crop và resize để fit tỷ lệ
                image = self.crop_and_resize(image, (180, 180))
                image.save(artwork_path, format='JPEG', quality=90)
                
                game_path = game['path']
                if game_path not in self.games_info:
                    self.games_info[game_path] = {}
                
                # Lưu cả tên file và đường dẫn
                self.games_info[game_path]['artwork_filename'] = artwork_name
                self.games_info[game_path]['artwork_path'] = str(artwork_path)
                self.save_games_info()
                
                if game_path in self.artwork_cache:
                    del self.artwork_cache[game_path]
                
                self.scan_games()
                messagebox.showinfo("Success", f"Artwork changed for '{game['name']}'!")
                
            except Exception as e:
                messagebox.showerror("Error", f"Could not change artwork: {str(e)}")
                
    def edit_game_name(self, game):
        """Đổi tên hiển thị của game"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Rename Game")
        dialog.geometry("400x200")
        dialog.configure(bg='#1a1a1a')
        dialog.resizable(False, False)
        
        dialog.transient(self.root)
        dialog.grab_set()
        
        main_frame = tk.Frame(dialog, bg='#1a1a1a')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        title_label = tk.Label(main_frame, text="✏️ Rename Game", 
                              bg='#1a1a1a', fg='white', font=('Arial', 14, 'bold'))
        title_label.pack(pady=(0, 20))
        
        current_name_label = tk.Label(main_frame, 
                                    text=f"Current name: {game['name']}",
                                    bg='#1a1a1a', fg='#cccccc', font=('Arial', 10))
        current_name_label.pack(pady=(0, 10))
        
        tk.Label(main_frame, text="New name:", 
                bg='#1a1a1a', fg='white', font=('Arial', 10)).pack(anchor='w')
        
        name_entry = tk.Entry(main_frame, font=('Arial', 12), width=40, bg='#21262d', fg='white')
        name_entry.pack(pady=(5, 20), fill=tk.X)
        name_entry.insert(0, game['name'])
        name_entry.select_range(0, tk.END)
        name_entry.focus()
        
        button_frame = tk.Frame(main_frame, bg='#1a1a1a')
        button_frame.pack(fill=tk.X)
        
        cancel_btn = tk.Button(button_frame, text="❌ Cancel", 
                              command=dialog.destroy,
                              bg='#666666', fg='white', font=('Arial', 10, 'bold'),
                              relief=tk.FLAT, padx=20, pady=8)
        cancel_btn.pack(side=tk.RIGHT, padx=(10, 0))
        
        save_btn = tk.Button(button_frame, text="💾 Save", 
                            command=lambda: self.save_game_name(game, name_entry.get(), dialog),
                            bg='#238636', fg='white', font=('Arial', 10, 'bold'),
                            relief=tk.FLAT, padx=20, pady=8)
        save_btn.pack(side=tk.RIGHT)
        
        name_entry.bind('<Return>', lambda e: self.save_game_name(game, name_entry.get(), dialog))
        
    def save_game_name(self, game, new_name, dialog):
        """Lưu tên mới của game"""
        if not new_name.strip():
            messagebox.showerror("Error", "Game name cannot be empty!")
            return
            
        try:
            game_path = game['path']
            if game_path not in self.games_info:
                self.games_info[game_path] = {}
            
            self.games_info[game_path]['display_name'] = new_name.strip()
            self.save_games_info()
            
            dialog.destroy()
            self.scan_games()
            messagebox.showinfo("Success", f"Game name changed to '{new_name}'!")
            
        except Exception as e:
            messagebox.showerror("Error", f"Could not save game name: {str(e)}")
            
    def delete_game(self, game):
        """Xóa game khỏi launcher"""
        result = messagebox.askyesno("Confirm", f"Are you sure you want to delete '{game['name']}'?")
        if result:
            try:
                if game['type'] == 'folder':
                    import shutil
                    shutil.rmtree(Path(game['path']).parent)
                else:
                    os.remove(game['path'])
                    
                messagebox.showinfo("Success", "Game deleted!")
                self.scan_games()
                
            except Exception as e:
                messagebox.showerror("Error", f"Could not delete game: {str(e)}")
                
    def add_game(self):
        """Thêm game mới bằng cách tạo shortcut"""
        file_path = filedialog.askopenfilename(
            title="Choose game file or shortcut",
            filetypes=[
                ("All game files", "*.exe;*.lnk"),
                ("Executable files", "*.exe"),
                ("Shortcuts", "*.lnk"),
                ("All files", "*.*")
            ]
        )
        
        if file_path:
            try:
                file_name = os.path.basename(file_path)
                # Tạo tên shortcut (thêm .lnk nếu chưa có)
                if not file_name.endswith('.lnk'):
                    shortcut_name = file_name.replace('.exe', '.lnk')
                else:
                    shortcut_name = file_name
                
                dest_path = self.games_dir / shortcut_name
                
                # Tạo shortcut thay vì copy file
                self.create_shortcut(file_path, dest_path)
                
                messagebox.showinfo("Success", f"Game shortcut '{shortcut_name}' created!")
                self.scan_games()
                
            except Exception as e:
                messagebox.showerror("Error", f"Could not create game shortcut: {str(e)}")
    
    def create_shortcut(self, target_path, shortcut_path):
        """Tạo shortcut Windows"""
        try:
            import win32com.client
            
            # Tạo shortcut
            shell = win32com.client.Dispatch("WScript.Shell")
            shortcut = shell.CreateShortCut(str(shortcut_path))
            shortcut.Targetpath = target_path
            shortcut.WorkingDirectory = os.path.dirname(target_path)
            shortcut.save()
            
            print(f"✅ Created shortcut: {shortcut_path}")
            
        except ImportError:
            # Fallback: sử dụng PowerShell nếu win32com không có
            import subprocess
            
            ps_script = f'''
            $WshShell = New-Object -comObject WScript.Shell
            $Shortcut = $WshShell.CreateShortcut("{shortcut_path}")
            $Shortcut.TargetPath = "{target_path}"
            $Shortcut.WorkingDirectory = "{os.path.dirname(target_path)}"
            $Shortcut.Save()
            '''
            
            subprocess.run([
                "powershell", "-Command", ps_script
            ], check=True, capture_output=True)
            
            print(f"✅ Created shortcut via PowerShell: {shortcut_path}")
            
        except Exception as e:
            print(f"❌ Error creating shortcut: {e}")
            raise
                
    def refresh_games(self):
        """Làm mới danh sách games"""
        print("🔄 Refreshing games...")
        self.scan_games()
        print("✅ Games refreshed!")
        
    def quick_boost(self):
        """Chạy các lệnh tối ưu RAM với quyền admin"""
        try:
            print("⚡ Starting Quick Boost...")
            
            # Hiển thị loading overlay
            self.show_loading_overlay("⚡ Quick Boost - Tối ưu RAM")
            self.update_progress(0, "Đang khởi tạo...")
            
            # Các lệnh cmd để tối ưu RAM
            commands = [
                ("EmptyStandbyList workingsets", "Đang xóa Working Sets..."),
                ("EmptyStandbyList modifiedpagelist", "Đang xóa Modified Page List..."), 
                ("EmptyStandbyList standbylist", "Đang xóa Standby List...")
            ]
            
            total_commands = len(commands)
            
            for i, (cmd, status_text) in enumerate(commands, 1):
                # Cập nhật tiến trình
                progress = (i - 1) * 100 // total_commands
                self.update_progress(progress, status_text)
                
                print(f"⚡ Running command {i}/{total_commands}: {cmd}")
                result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
                
                if result.returncode == 0:
                    print(f"✅ Command {i} completed successfully")
                    self.update_progress(i * 100 // total_commands, f"✅ {status_text} - Hoàn thành!")
                else:
                    print(f"❌ Command {i} failed: {result.stderr}")
                    self.update_progress(i * 100 // total_commands, f"❌ {status_text} - Lỗi!")
                
                # Delay để người dùng thấy tiến trình
                self.root.after(500)
            
            # Hoàn thành
            self.update_progress(100, "✅ Quick Boost hoàn thành!")
            print("✅ Quick Boost completed!")
            
            # Delay trước khi ẩn overlay
            self.root.after(1000, self.hide_loading_overlay)
            
            # Hiển thị thông báo thành công
            self.root.after(1500, lambda: messagebox.showinfo("Quick Boost", "RAM optimization completed successfully!"))
            
        except Exception as e:
            print(f"❌ Error during Quick Boost: {e}")
            self.hide_loading_overlay()
            messagebox.showerror("Quick Boost Error", f"Failed to run Quick Boost: {str(e)}")
                
    def load_games_info(self):
        """Load thông tin game từ file JSON"""
        if self.games_info_file.exists():
            try:
                with open(self.games_info_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return {}
        return {}
        
    def save_games_info(self):
        """Lưu thông tin game vào file JSON"""
        with open(self.games_info_file, 'w', encoding='utf-8') as f:
            json.dump(self.games_info, f, ensure_ascii=False, indent=2)
            
    # Navigation methods
        
    # Event handlers
    def on_hover_enter(self, widget):
        """Hover enter effect"""
        widget.configure(bg='#21262d', fg='#58a6ff')
        
    def on_hover_leave(self, widget):
        """Hover leave effect"""
        if widget.cget('text') == '➕':
            widget.configure(bg='#238636', fg='white')
        else:
            widget.configure(bg='#0d1117', fg='#8b949e')
            
    def on_search_focus_in(self, event):
        """Search focus in"""
        if event.widget.get() == "Search games...":
            event.widget.delete(0, tk.END)
            event.widget.configure(fg='white')
            
    def on_search_focus_out(self, event):
        """Search focus out"""
        if not event.widget.get():
            event.widget.insert(0, "Search games...")
            event.widget.configure(fg='#8b949e')
            
    def on_search_change(self, *args):
        """Search text changed"""
        search_text = self.search_var.get().lower()
        if search_text == "search games...":
            return
            
        # Filter games based on search text
        filtered_games = [game for game in self.games_list 
                         if search_text in game['name'].lower()]
        
        # Temporarily replace games_list with filtered results
        original_games = self.games_list.copy()
        self.games_list = filtered_games
        self.show_games_grid()
        self.games_list = original_games
        
    def get_igdb_token(self):
        """Lấy access token từ IGDB/Twitch"""
        if self.igdb_token:
            return self.igdb_token
            
        try:
            url = "https://id.twitch.tv/oauth2/token"
            params = {
                "client_id": self.igdb_client_id,
                "client_secret": self.igdb_client_secret,
                "grant_type": "client_credentials"
            }
            resp = requests.post(url, params=params, timeout=10)
            resp.raise_for_status()
            self.igdb_token = resp.json()["access_token"]
            return self.igdb_token
        except Exception as e:
            print(f"IGDB token error: {e}")
            return None
            
    def get_igdb_artwork(self, game_name):
        """Lấy artwork URL từ IGDB API"""
        try:
            token = self.get_igdb_token()
            if not token:
                return None
                
            print(f"🔍 IGDB searching for: {game_name}")
            
            headers = {
                "Client-ID": self.igdb_client_id,
                "Authorization": f"Bearer {token}"
            }
            url = "https://api.igdb.com/v4/games"
            
            # Query game theo tên
            query = f"""
            fields name, cover.image_id;
            search "{game_name}";
            limit 5;
            """
            
            resp = requests.post(url, headers=headers, data=query, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            
            if not data:
                print(f"❌ No IGDB results for: {game_name}")
                return None
                
            # Tìm game phù hợp nhất
            best_match = self.find_best_igdb_match(game_name, data)
            if best_match and "cover" in best_match and best_match["cover"]:
                cover_id = best_match["cover"]["image_id"]
                cover_url = f"https://images.igdb.com/igdb/image/upload/t_cover_big/{cover_id}.jpg"
                print(f"✅ IGDB found: {best_match.get('name', 'Unknown')} - {cover_url}")
                return cover_url
            else:
                print(f"❌ No cover found for: {game_name}")
                return None
                
        except Exception as e:
            print(f"❌ IGDB API error: {e}")
            return None
            
    def find_best_igdb_match(self, search_name, results):
        """Tìm game phù hợp nhất từ kết quả IGDB"""
        search_name_lower = search_name.lower()
        
        for game in results:
            game_name = game.get('name', '').lower()
            
            # Kiểm tra tên chính xác
            if game_name == search_name_lower:
                print(f"🎯 IGDB exact match: {game['name']}")
                return game
                
            # Kiểm tra tên chứa từ khóa chính
            main_words = search_name_lower.split()
            if len(main_words) > 1:
                main_word = main_words[0]
                if main_word in game_name and len(main_word) > 2:
                    print(f"🎯 IGDB partial match: {game['name']}")
                    return game
                    
        # Nếu không tìm thấy, trả về kết quả đầu tiên
        if results:
            print(f"⚠️ IGDB using first result: {results[0]['name']}")
            return results[0]
            
        return None
        
    def download_igdb_artwork(self, game_path, artwork_url):
        """Tải artwork từ IGDB URL"""
        try:
            # Kiểm tra xem đã có artwork chưa
            game_info = self.games_info.get(game_path, {})
            artwork_filename = game_info.get('artwork_filename')
            
            if artwork_filename:
                artwork_path = self.icons_dir / artwork_filename
                if artwork_path.exists():
                    print(f"⏭️ Artwork already exists: {artwork_filename}")
                    return
            
            # Tạo tên file artwork
            artwork_name = f"{Path(game_path).stem}_igdb_artwork.jpg"
            artwork_path = self.icons_dir / artwork_name
            
            # Kiểm tra file đã tồn tại chưa
            if artwork_path.exists():
                print(f"⏭️ File already exists: {artwork_name}")
                return
            
            print(f"⬇️ Downloading IGDB artwork: {artwork_name}")
            
            # Tải ảnh
            response = requests.get(artwork_url, timeout=30)
            if response.status_code == 200:
                with open(artwork_path, 'wb') as f:
                    f.write(response.content)
                
                # Load và cache artwork
                artwork_image = self.load_artwork_image(str(artwork_path), (180, 180))
                self.artwork_cache[game_path] = artwork_image
                
                # Lưu tên file vào games_info (quan trọng!)
                if game_path not in self.games_info:
                    self.games_info[game_path] = {}
                self.games_info[game_path]['artwork_filename'] = artwork_name
                self.games_info[game_path]['artwork_path'] = str(artwork_path)  # Backward compatibility
                self.save_games_info()
                
                # Cập nhật UI
                self.root.after(0, self.scan_games)
                print(f"✅ Downloaded IGDB artwork: {artwork_name}")
                
        except Exception as e:
            print(f"❌ Error downloading IGDB artwork: {e}")
            
    def find_drop_target(self, x, y):
        """Tìm card đích khi thả"""
        try:
            # Tìm widget tại vị trí chuột
            widget = self.games_container.winfo_containing(x, y)
            if widget and hasattr(widget, 'game_data'):
                return widget
                
            # Nếu không tìm thấy, tìm trong tất cả cards
            for child in self.games_container.winfo_children():
                if hasattr(child, 'game_data'):
                    # Kiểm tra xem chuột có trong vùng card không
                    child_x = child.winfo_rootx()
                    child_y = child.winfo_rooty()
                    child_width = child.winfo_width()
                    child_height = child.winfo_height()
                    
                    if (child_x <= x <= child_x + child_width and 
                        child_y <= y <= child_y + child_height):
                        return child
        except:
            pass
        return None
        
    def swap_games(self, source_card, target_card):
        """Hoán đổi vị trí 2 game"""
        try:
            # Lấy dữ liệu game
            source_game = source_card.game_data
            target_game = target_card.game_data
            
            # Tìm index trong games_list
            source_index = None
            target_index = None
            
            for i, game in enumerate(self.games_list):
                if game['path'] == source_game['path']:
                    source_index = i
                if game['path'] == target_game['path']:
                    target_index = i
                    
            if source_index is not None and target_index is not None:
                # Hoán đổi trong games_list
                self.games_list[source_index], self.games_list[target_index] = \
                    self.games_list[target_index], self.games_list[source_index]
                
                # Lưu thứ tự mới vào games_info
                self.save_game_order()
                
                # Refresh grid
                self.show_games_grid()
                
                print(f"🔄 Swapped: {source_game['name']} ↔ {target_game['name']}")
                
        except Exception as e:
            print(f"❌ Error swapping games: {e}")
            
    def save_game_order(self):
        """Lưu thứ tự game vào games_info"""
        try:
            # Tạo danh sách thứ tự
            game_order = []
            for i, game in enumerate(self.games_list):
                game_order.append({
                    'path': game['path'],
                    'name': game['name'],
                    'order': i
                })
            
            # Lưu vào games_info
            if 'game_order' not in self.games_info:
                self.games_info['game_order'] = []
            self.games_info['game_order'] = game_order
            
            self.save_games_info()
            print("💾 Game order saved")
            
        except Exception as e:
            print(f"❌ Error saving game order: {e}")
            
    def load_game_order(self):
        """Load thứ tự game từ games_info"""
        try:
            if 'game_order' in self.games_info:
                game_order = self.games_info['game_order']
                
                # Sắp xếp lại games_list theo thứ tự đã lưu
                ordered_games = []
                for order_item in game_order:
                    for game in self.games_list:
                        if game['path'] == order_item['path']:
                            ordered_games.append(game)
                            break
                
                # Thêm các game mới (chưa có trong order)
                for game in self.games_list:
                    if not any(g['path'] == game['path'] for g in ordered_games):
                        ordered_games.append(game)
                
                self.games_list = ordered_games
                print("📋 Game order loaded")
                
        except Exception as e:
            print(f"❌ Error loading game order: {e}")
            
    def zoom_in_artwork(self, card, img_label, game):
        """Phóng to artwork khi hover"""
        try:
            game_path = game['path']
            
            # Lưu ảnh gốc nếu chưa có
            if game_path not in self.original_images:
                current_image = img_label.cget('image')
                if current_image:
                    self.original_images[game_path] = current_image
                else:
                    return
            
            # Tạo hiệu ứng zoom bằng cách thay đổi kích thước label
            # Thay vì zoom ảnh thực tế, chúng ta sẽ tạo hiệu ứng scale
            original_image = self.original_images[game_path]
            if original_image:
                # Tạo ảnh mới với kích thước lớn hơn
                try:
                    # Lấy ảnh PIL từ PhotoImage (cách khác)
                    if hasattr(original_image, '_PhotoImage__photo'):
                        pil_image = original_image._PhotoImage__photo
                    else:
                        # Fallback: tạo ảnh mới từ kích thước
                        pil_image = Image.new('RGB', (180, 200), (50, 50, 50))
                    
                    # Phóng to ảnh
                    zoomed_size = (int(180 * 1.2), int(200 * 1.2))  # 216x240
                    resized_image = pil_image.resize(zoomed_size, Image.Resampling.LANCZOS)
                    
                    # Tạo PhotoImage mới
                    zoomed_photo = ImageTk.PhotoImage(resized_image)
                    
                    # Cập nhật label với ảnh mới
                    img_label.configure(image=zoomed_photo, width=216, height=240)
                    img_label.image = zoomed_photo  # Giữ reference
                    
                    print(f"🔍 Zoomed in: {game['name']} ({zoomed_size[0]}x{zoomed_size[1]})")
                    
                except Exception as e:
                    # Fallback: chỉ thay đổi kích thước label
                    img_label.configure(width=216, height=240)
                    print(f"🔍 Zoomed in (fallback): {game['name']} (216x240)")
                
        except Exception as e:
            print(f"❌ Error zooming in: {e}")
            
    def zoom_out_artwork(self, card, img_label, game):
        """Thu nhỏ artwork về kích thước gốc"""
        try:
            game_path = game['path']
            
            # Khôi phục ảnh gốc
            if game_path in self.original_images:
                original_image = self.original_images[game_path]
                img_label.configure(image=original_image, width=180, height=200)
                img_label.image = original_image  # Giữ reference
                print(f"🔍 Zoomed out: {game['name']} (restored original)")
            else:
                # Fallback: chỉ thay đổi kích thước về mặc định
                img_label.configure(width=180, height=200)
                print(f"🔍 Zoomed out (fallback): {game['name']} (180x200)")
                
        except Exception as e:
            print(f"❌ Error zooming out: {e}")
            
    def create_zoomed_image(self, original_image, zoom_factor):
        """Tạo ảnh phóng to từ ảnh gốc"""
        try:
            # Tạo hiệu ứng zoom bằng cách thay đổi kích thước label
            # Thay vì tạo ảnh mới, chúng ta sẽ dùng cách khác
            return original_image
            
        except Exception as e:
            print(f"❌ Error creating zoomed image: {e}")
            return original_image

def show_splash_screen():
    """Hiển thị splash screen"""
    splash = tk.Tk()
    splash.title("Game Launcher")
    splash.geometry("500x300")
    splash.configure(bg='#1a1a1a')
    
    # Center window
    splash.update_idletasks()
    x = (splash.winfo_screenwidth() // 2) - (500 // 2)
    y = (splash.winfo_screenheight() // 2) - (300 // 2)
    splash.geometry(f"500x300+{x}+{y}")
    
    # Remove window decorations
    splash.overrideredirect(True)
    
    # Main frame
    main_frame = tk.Frame(splash, bg='#1a1a1a')
    main_frame.pack(fill=tk.BOTH, expand=True)
    
    # Logo/Icon
    try:
        icon_path = Path("icon.ico")
        if icon_path.exists():
            icon_image = Image.open(icon_path)
            icon_image = icon_image.resize((80, 80), Image.Resampling.LANCZOS)
            icon_photo = ImageTk.PhotoImage(icon_image)
            
            icon_label = tk.Label(main_frame, image=icon_photo, bg='#1a1a1a')
            icon_label.image = icon_photo
            icon_label.pack(pady=(50, 20))
        else:
            # Fallback text icon
            icon_label = tk.Label(main_frame, text="🎮", font=('Arial', 60), 
                                bg='#1a1a1a', fg='white')
            icon_label.pack(pady=(50, 20))
    except:
        # Fallback text icon
        icon_label = tk.Label(main_frame, text="🎮", font=('Arial', 60), 
                            bg='#1a1a1a', fg='white')
        icon_label.pack(pady=(50, 20))
    
    # Title
    title_label = tk.Label(main_frame, text="Game Launcher", 
                          font=('Arial', 24, 'bold'), bg='#1a1a1a', fg='white')
    title_label.pack(pady=(0, 10))
    
    # Subtitle
    subtitle_label = tk.Label(main_frame, text="by HungMai", 
                             font=('Arial', 12), bg='#1a1a1a', fg='#8b949e')
    subtitle_label.pack(pady=(0, 30))
    
    # Progress bar
    progress_frame = tk.Frame(main_frame, bg='#1a1a1a')
    progress_frame.pack(pady=(0, 20))
    
    progress_bar = tk.Frame(progress_frame, bg='#21262d', height=4, width=300)
    progress_bar.pack()
    
    # Animated progress bar
    progress_fill = tk.Frame(progress_bar, bg='#238636', height=4, width=0)
    progress_fill.pack(side=tk.LEFT)
    
    # Loading text
    loading_label = tk.Label(main_frame, text="Initializing...", 
                           font=('Arial', 10), bg='#1a1a1a', fg='#8b949e')
    loading_label.pack()
    
    # Animation function
    def animate_progress():
        current_width = progress_fill.winfo_width()
        if current_width < 300:
            new_width = current_width + 10
            progress_fill.configure(width=new_width)
            
            # Update loading text
            if new_width < 100:
                loading_label.configure(text="Loading libraries...")
            elif new_width < 200:
                loading_label.configure(text="Scanning games...")
            elif new_width < 300:
                loading_label.configure(text="Preparing interface...")
            else:
                loading_label.configure(text="Ready!")
            
            splash.after(50, animate_progress)
        else:
            # Close splash screen after delay
            splash.after(500, splash.destroy)
    
    # Start animation
    splash.after(100, animate_progress)
    
    # Auto close after 3 seconds
    splash.after(3000, splash.destroy)
    
    return splash

def main():
    # Show splash screen first
    splash = show_splash_screen()
    
    # Wait for splash screen to close
    splash.mainloop()
    
    # Then show main application
    root = tk.Tk()
    app = FinalGameLauncher(root)
    root.mainloop()

if __name__ == "__main__":
    main()
