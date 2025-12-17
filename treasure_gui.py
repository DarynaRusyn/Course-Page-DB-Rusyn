import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
from datetime import datetime
import traceback
import numpy as np

import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk


class ModernTreasureGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Сховище Даних Піратських Скарбів")
        self.root.geometry("1400x900")
        self.root.configure(bg='#0f172a')

        self.viewer_window = None

        try:
            self.conn = sqlite3.connect('treasure_dwh.db')
            self.cursor = self.conn.cursor()
            self.cursor.execute("PRAGMA foreign_keys = ON")
            self.init_database()
        except Exception as e:
            messagebox.showerror("Помилка", f"Не вдалося підключитися до БД: {e}")
            return

        self.setup_styles()
        self.setup_main_container()
        self.create_header()
        self.create_stats_cards()
        self.create_charts()
        self.create_navigation()

    # ==========================================================================
    # DB INIT
    # ==========================================================================

    def init_database(self):
        """Ініціалізація БД: додаткові колонки + таблиці деталізації витрат/скарбів."""
        try:
            # --- fact_expeditions: додаткові колонки, якщо їх нема ---
            self.cursor.execute("PRAGMA table_info(fact_expeditions)")
            cols = [col[1] for col in self.cursor.fetchall()]

            if 'expedition_cost' not in cols:
                self.cursor.execute("ALTER TABLE fact_expeditions ADD COLUMN expedition_cost REAL DEFAULT 0")

            if 'start_date' not in cols:
                self.cursor.execute("ALTER TABLE fact_expeditions ADD COLUMN start_date TEXT")

            if 'end_date' not in cols:
                self.cursor.execute("ALTER TABLE fact_expeditions ADD COLUMN end_date TEXT")

            if 'roi_percent' not in cols:
                self.cursor.execute("ALTER TABLE fact_expeditions ADD COLUMN roi_percent REAL DEFAULT 0")

            # --- fact_treasure_finds ---
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS fact_treasure_finds (
                    find_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    expedition_key INTEGER NOT NULL,
                    treasure_type_key INTEGER NOT NULL,
                    treasure_value REAL NOT NULL,
                    treasure_percentage REAL,
                    FOREIGN KEY (expedition_key) REFERENCES fact_expeditions(expedition_key) ON DELETE CASCADE,
                    FOREIGN KEY (treasure_type_key) REFERENCES dim_treasure_types(treasure_type_key)
                )
            """)

            # --- деталізація витрат ---
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS dim_cost_types (
                    cost_type_key INTEGER PRIMARY KEY AUTOINCREMENT,
                    cost_name TEXT NOT NULL UNIQUE
                )
            """)

            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS fact_expedition_costs (
                    cost_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    expedition_key INTEGER NOT NULL,
                    cost_type_key INTEGER NOT NULL,
                    amount REAL NOT NULL,
                    cost_date TEXT,
                    FOREIGN KEY (expedition_key) REFERENCES fact_expeditions(expedition_key) ON DELETE CASCADE,
                    FOREIGN KEY (cost_type_key) REFERENCES dim_cost_types(cost_type_key)
                )
            """)

            # (опційно) довідник регіонів, якщо хочеш ним керувати
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS dim_regions (
                    region_key INTEGER PRIMARY KEY AUTOINCREMENT,
                    region_name TEXT NOT NULL UNIQUE
                )
            """)

            # заповнення dim_cost_types, якщо порожня
            self.cursor.execute("SELECT COUNT(*) FROM dim_cost_types")
            if (self.cursor.fetchone() or [0])[0] == 0:
                cost_types = [
                    ('Продовольство',), ('Зарплата Екіпажу',), ('Ремонт Корабля',),
                    ('Боєприпаси',), ('Плата за Навігацію',), ('Інше',)
                ]
                self.cursor.executemany("INSERT INTO dim_cost_types (cost_name) VALUES (?)", cost_types)

            self.conn.commit()
        except Exception as e:
            print(f" Помилка ініціалізації БД: {e}")

    # ==========================================================================
    # STYLES + MAIN CONTAINER
    # ==========================================================================

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')

        self.colors = {
            'bg_dark': '#0f172a',
            'bg_medium': '#1e293b',
            'bg_card': '#334155',
            'accent_blue': '#3b82f6',
            'accent_green': '#10b981',
            'accent_yellow': '#f59e0b',
            'accent_purple': '#8b5cf6',
            'text_light': '#f1f5f9',
            'text_gray': '#94a3b8',
            'disabled': '#64748b'
        }

        style.configure("Custom.Treeview",
                        background=self.colors['bg_medium'],
                        foreground=self.colors['text_light'],
                        fieldbackground=self.colors['bg_medium'],
                        font=('Segoe UI', 10))
        style.map('Custom.Treeview', background=[('selected', self.colors['accent_blue'])])
        style.configure("Custom.Treeview.Heading",
                        background=self.colors['bg_dark'],
                        foreground=self.colors['text_light'],
                        font=('Segoe UI', 10, 'bold'))

    def setup_main_container(self):
        self.canvas = tk.Canvas(self.root, bg=self.colors['bg_dark'], highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self.root, orient="vertical", command=self.canvas.yview)

        self.main_frame = tk.Frame(self.canvas, bg=self.colors['bg_dark'])
        self.canvas.create_window((0, 0), window=self.main_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.main_frame.bind("<Configure>", lambda e: self.canvas.after(1, self.update_scrollregion))
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def update_scrollregion(self):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    # ==========================================================================
    # HEADER + STATS
    # ==========================================================================

    def create_header(self):
        header = tk.Frame(self.main_frame, bg=self.colors['bg_medium'], height=100)
        header.pack(fill='x', padx=0, pady=0)

        header_content = tk.Frame(header, bg=self.colors['bg_medium'])
        header_content.pack(fill='both', expand=True, padx=40, pady=20)

        left_frame = tk.Frame(header_content, bg=self.colors['bg_medium'])
        left_frame.pack(side='left')

        tk.Label(left_frame,
                 text="Сховище Даних Піратських Скарбів",
                 font=('Segoe UI', 24, 'bold'),
                 fg=self.colors['text_light'],
                 bg=self.colors['bg_medium']).pack(anchor='w')

        tk.Label(left_frame,
                 text="Система управління пошуком і розподілом скарбів",
                 font=('Segoe UI', 11),
                 fg=self.colors['accent_blue'],
                 bg=self.colors['bg_medium']).pack(anchor='w', pady=(5, 0))

        right_frame = tk.Frame(header_content, bg=self.colors['bg_medium'])
        right_frame.pack(side='right')

        tk.Label(right_frame,
                 text="Останнє оновлення",
                 font=('Segoe UI', 9),
                 fg=self.colors['text_gray'],
                 bg=self.colors['bg_medium']).pack(anchor='e')

        tk.Label(right_frame,
                 text=datetime.now().strftime("%d.%m.%Y %H:%M"),
                 font=('Segoe UI', 11, 'bold'),
                 fg=self.colors['text_light'],
                 bg=self.colors['bg_medium']).pack(anchor='e', pady=(2, 0))

    def create_stats_cards(self):
        stats = self.get_statistics()

        cards_container = tk.Frame(self.main_frame, bg=self.colors['bg_dark'])
        cards_container.pack(fill='x', padx=40, pady=30)

        cards_data = [
            {'title': 'Всього Експедицій', 'value': str(stats['total_expeditions']),
             'subtitle': f"+{stats.get('new_expeditions', 0)} за рік", 'color': self.colors['accent_blue']},
            {'title': 'Знайдено Скарбів', 'value': f"{stats['total_treasure'] / 1000000:.1f}M",
             'subtitle': 'Золотих дублонів', 'color': self.colors['accent_green']},
            {'title': 'Середня Успішність', 'value': f"{stats['avg_success']:.1f}%",
             'subtitle': 'За всі експедиції', 'color': self.colors['accent_yellow']},
            {'title': 'Активних Капітанів', 'value': str(stats['active_captains']),
             'subtitle': f"З {stats['total_pirates']} піратів", 'color': self.colors['accent_purple']},
            {'title': 'Флот', 'value': str(stats['total_ships']),
             'subtitle': 'Кораблів у службі', 'color': '#ef4444'},
            {'title': 'Локацій', 'value': str(stats['total_locations']),
             'subtitle': 'Досліджено', 'color': '#06b6d4'}
        ]

        for i, card_data in enumerate(cards_data):
            row, col = i // 3, i % 3
            self.create_stat_card(cards_container, card_data, row, col)

    def create_stat_card(self, parent, data, row, col):
        card = tk.Frame(parent, bg=self.colors['bg_card'], relief='flat', bd=0)
        card.grid(row=row, column=col, padx=10, pady=10, sticky='nsew')
        parent.grid_columnconfigure(col, weight=1, minsize=400)

        content = tk.Frame(card, bg=self.colors['bg_card'])
        content.pack(fill='both', expand=True, padx=25, pady=20)

        tk.Label(content, text=data['title'], font=('Segoe UI', 10),
                 fg=self.colors['text_gray'], bg=self.colors['bg_card']).pack(anchor='w')

        tk.Label(content, text=data['value'], font=('Segoe UI', 32, 'bold'),
                 fg=data['color'], bg=self.colors['bg_card']).pack(anchor='w', pady=(10, 5))

        tk.Label(content, text=data['subtitle'], font=('Segoe UI', 9),
                 fg=self.colors['text_gray'], bg=self.colors['bg_card']).pack(anchor='w')

        tk.Frame(card, bg=data['color'], width=4).place(x=0, y=0, relheight=1)
    # ==========================================================================
    # CHARTS
    # ==========================================================================

    def create_charts(self):
        charts_container = tk.Frame(self.main_frame, bg=self.colors['bg_dark'])
        charts_container.pack(fill='both', expand=True, padx=40, pady=20)

        top_row = tk.Frame(charts_container, bg=self.colors['bg_dark'])
        top_row.pack(fill='x', pady=(0, 20))

        self.create_time_chart(top_row)

        bottom_row = tk.Frame(charts_container, bg=self.colors['bg_dark'])
        bottom_row.pack(fill='both', expand=True)

        self.create_captains_table(bottom_row)

    def create_time_chart(self, parent):
        chart_frame = tk.Frame(parent, bg=self.colors['bg_card'])
        chart_frame.pack(side='left', fill='both', expand=True, padx=(0, 10))

        tk.Label(chart_frame, text="Динаміка по роках", font=('Segoe UI', 14, 'bold'),
                 fg=self.colors['text_light'], bg=self.colors['bg_card']).pack(anchor='w', padx=20, pady=(20, 10))

        try:
            # ✅ ВИПРАВЛЕНО: ON fe.date_key = d.date_key
            self.cursor.execute("""
                SELECT d.year,
                       COUNT(fe.expedition_key),
                       COALESCE(AVG(fe.success_rate_percent), 0)
                FROM dim_date d
                LEFT JOIN fact_expeditions fe ON fe.date_key = d.date_key
                WHERE d.year >= 2020
                GROUP BY d.year
                ORDER BY d.year
            """)
            data = self.cursor.fetchall()
        except Exception:
            data = []

        if not data:
            tk.Label(chart_frame, text="Немає даних", fg=self.colors['text_gray'],
                     bg=self.colors['bg_card'], font=('Segoe UI', 12)).pack(pady=40)
            return

        years = [str(row[0]) for row in data]
        expeditions = [row[1] for row in data]
        success = [row[2] for row in data]

        fig = Figure(figsize=(6, 4), facecolor=self.colors['bg_card'])
        ax1 = fig.add_subplot(111)
        ax1.set_facecolor(self.colors['bg_card'])

        ax1.plot(years, expeditions, marker='o', linewidth=2.5,
                 color=self.colors['accent_blue'], label='Експедиції')
        ax1.set_ylabel('Експедиції', color=self.colors['text_light'], fontsize=10)
        ax1.tick_params(axis='both', labelcolor=self.colors['text_light'])

        ax2 = ax1.twinx()
        ax2.plot(years, success, marker='s', linewidth=2.5,
                 color=self.colors['accent_green'], label='Успішність %')
        ax2.set_ylabel('Успішність %', color=self.colors['text_light'], fontsize=10)
        ax2.tick_params(axis='y', labelcolor=self.colors['text_light'])

        for ax in (ax1, ax2):
            ax.spines['top'].set_visible(False)
            for spine in ('left', 'right', 'bottom'):
                ax.spines[spine].set_color(self.colors['text_gray'])

        lines1, labels1 = ax1.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper left',
                   facecolor=self.colors['bg_medium'], edgecolor=self.colors['text_gray'],
                   labelcolor=self.colors['text_light'])

        fig.tight_layout()
        canvas = FigureCanvasTkAgg(fig, chart_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill='both', expand=True, padx=20, pady=(0, 20))

    def create_captains_table(self, parent):
        table_frame = tk.Frame(parent, bg=self.colors['bg_card'])
        table_frame.pack(fill='both', expand=True)

        tk.Label(table_frame, text="Топ-10 Капітанів", font=('Segoe UI', 14, 'bold'),
                 fg=self.colors['text_light'], bg=self.colors['bg_card']).pack(anchor='w', padx=20, pady=(20, 10))

        try:
            self.cursor.execute("""
                SELECT p.pirate_name, p.rank, COUNT(fe.expedition_key),
                       COALESCE(SUM(fe.treasure_value_found), 0),
                       COALESCE(AVG(fe.roi_percent), 0)
                FROM dim_pirates p
                LEFT JOIN fact_expeditions fe ON p.pirate_key = fe.captain_key
                WHERE p.is_current = 1
                GROUP BY p.pirate_key
                ORDER BY 4 DESC
                LIMIT 10
            """)
            data = self.cursor.fetchall()
        except Exception:
            data = []

        tree_container = tk.Frame(table_frame, bg=self.colors['bg_card'])
        tree_container.pack(fill='both', expand=True, padx=20, pady=(0, 20))

        scrollbar = ttk.Scrollbar(tree_container)
        scrollbar.pack(side='right', fill='y')

        columns = ("Ім'я", "Ранг", "Експедиції", "Скарби", "ROI %")
        tree = ttk.Treeview(tree_container, columns=columns, show='headings',
                            style="Custom.Treeview", yscrollcommand=scrollbar.set, height=8)
        scrollbar.config(command=tree.yview)

        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=150 if col == 'Скарби' else 120)

        for row in data:
            tree.insert('', 'end', values=(
                row[0], row[1], row[2],
                f"{row[3] / 1000000:.1f}M" if row[3] > 0 else "0",
                f"{row[4]:.1f}%" if row[4] else "0%"
            ))

        tree.pack(fill='both', expand=True)

    # ==========================================================================
    # NAVIGATION
    # ==========================================================================

    def create_navigation(self):
        nav_frame = tk.Frame(self.main_frame, bg=self.colors['bg_medium'], height=80)
        nav_frame.pack(fill='x', padx=0, pady=(30, 0))

        content = tk.Frame(nav_frame, bg=self.colors['bg_medium'])
        content.pack(fill='both', expand=True, padx=40, pady=20)

        buttons = [
            ('Додати Експедицію', self.show_add_expedition, self.colors['accent_green']),
            ('Редагувати Експедицію', self.show_edit_expedition, self.colors['accent_yellow']),
            ('Карта Скарбів', self.show_treasure_map, '#ef4444'),
            ('Керування Довідниками', self.show_dictionaries_window, self.colors['accent_purple']),
            ('Перегляд Даних', self.show_data_viewer, '#f59e0b'),
            ('Видалити Дані', self.show_delete_data_window, '#ef4444'),
            ('OLAP Операції', self.show_olap_window, self.colors['accent_purple']),
            ('Аналітичні Звіти', self.show_analytics_window, '#06b6d4'),
            ('Оновити', self.refresh_data, self.colors['accent_blue'])
        ]

        for text, cmd, color in buttons:
            btn = tk.Button(content, text=text, command=cmd, bg=color, fg='white',
                            font=('Segoe UI', 10, 'bold'), relief='flat',
                            padx=20, pady=12, cursor='hand2', borderwidth=0)
            btn.pack(side='left', padx=5)
            btn.bind('<Enter>', lambda e, b=btn: b.configure(bg='#2563eb'))
            btn.bind('<Leave>', lambda e, b=btn, c=color: b.configure(bg=c))

    # ==========================================================================
    # EXPEDITION: ADD / EDIT (твій код збережений, але без структурних поломок)
    # ==========================================================================

    def show_add_expedition(self):
        win = tk.Toplevel(self.root)
        win.title("Додати Нову Експедицію")
        win.geometry("800x900")
        win.configure(bg=self.colors['bg_dark'])

        tk.Label(win, text="Додати Нову Експедицію", font=('Segoe UI', 18, 'bold'),
                 fg=self.colors['text_light'], bg=self.colors['bg_dark']).pack(pady=(20, 10))

        form_frame = tk.Frame(win, bg=self.colors['bg_card'])
        form_frame.pack(side="top", fill="both", expand=True, padx=30, pady=20)

        self.build_expedition_form(form_frame, win, mode='add')

    def build_expedition_form(self, parent, window, mode='add', exp_key=None, exp_data=None):
        grid_frame = tk.Frame(parent, bg=self.colors['bg_card'])
        grid_frame.pack(fill='both', expand=True, padx=0, pady=0)

        grid_frame.columnconfigure(0, weight=1)
        grid_frame.columnconfigure(1, weight=3)

        fields = {}
        row = 0

        try:
            self.cursor.execute("SELECT status_key, status_name FROM dim_status ORDER BY status_key")
            status_data = self.cursor.fetchall()

            self.cursor.execute("SELECT pirate_key, pirate_name FROM dim_pirates WHERE is_current=1")
            captain_data = self.cursor.fetchall()

            self.cursor.execute("SELECT ship_key, ship_name FROM dim_ships WHERE is_current=1")
            ship_data = self.cursor.fetchall()

            self.cursor.execute("SELECT location_key, location_name FROM dim_locations")
            location_data = self.cursor.fetchall()

            self.cursor.execute("SELECT treasure_type_key, type_name FROM dim_treasure_types LIMIT 100")
            treasure_types = self.cursor.fetchall()

            self.cursor.execute("SELECT cost_type_key, cost_name FROM dim_cost_types ORDER BY cost_type_key")
            cost_types_data = self.cursor.fetchall()

        except Exception as e:
            messagebox.showerror("Помилка", f"Не вдалося завантажити довідники:\n{e}")
            window.destroy()
            return

        def add_combo(label, data, key, current_val=None):
            nonlocal row
            tk.Label(grid_frame, text=label, bg=self.colors['bg_card'],
                     fg=self.colors['text_light'], font=('Segoe UI', 10)).grid(
                row=row, column=0, sticky='w', padx=15, pady=5
            )

            var = tk.StringVar(value=current_val if current_val else (data[0][1] if data else ""))
            combo = ttk.Combobox(grid_frame, textvariable=var,
                                 values=[d[1] for d in data], state='readonly', width=50)
            combo.grid(row=row, column=1, sticky='ew', padx=15, pady=5)
            if not current_val and data:
                combo.current(0)
            fields[key] = (var, data, combo)
            row += 1
            return var

        def add_entry(label, default, key, state='normal'):
            nonlocal row
            tk.Label(grid_frame, text=label, bg=self.colors['bg_card'],
                     fg=self.colors['text_light'], font=('Segoe UI', 10)).grid(
                row=row, column=0, sticky='w', padx=15, pady=5
            )

            var = tk.StringVar(value=default)
            entry = tk.Entry(grid_frame, textvariable=var, width=50, font=('Segoe UI', 10), state=state)
            entry.grid(row=row, column=1, sticky='ew', padx=15, pady=5)
            fields[key] = (var, entry)
            row += 1
            return var, entry

        # 1) базові поля
        status_var = add_combo("Статус:", status_data, "status", exp_data[14] if exp_data else None)

        if mode == 'add':
            add_combo("Капітан:", captain_data, "captain")
            add_combo("Корабель:", ship_data, "ship")
            add_combo("Локація:", location_data, "location")
            add_entry("Дата реєстрації (YYYY-MM-DD):", datetime.now().strftime("%Y-%m-%d"), "date")
        else:
            for label, val in [("Капітан:", exp_data[10]), ("Корабель:", exp_data[11]),
                               ("Локація:", exp_data[12]), ("Дата реєстрації:", exp_data[13])]:
                tk.Label(grid_frame, text=label, bg=self.colors['bg_card'],
                         fg=self.colors['text_gray'], font=('Segoe UI', 10)).grid(
                    row=row, column=0, sticky='w', padx=15, pady=5
                )
                tk.Label(grid_frame, text=val, bg=self.colors['bg_card'],
                         fg=self.colors['text_light'], font=('Segoe UI', 10, 'bold')).grid(
                    row=row, column=1, sticky='w', padx=15, pady=5
                )
                row += 1

        # 2) дати
        tk.Label(grid_frame, text="ДАТИ ЕКСПЕДИЦІЇ", font=('Segoe UI', 12, 'bold'),
                 fg=self.colors['accent_blue'], bg=self.colors['bg_card']).grid(
            row=row, column=0, columnspan=2, sticky='w', padx=15, pady=(10, 5)
        )
        row += 1
        start_var, start_entry = add_entry("Дата початку (YYYY-MM-DD):",
                                           exp_data[8] if exp_data and exp_data[8] else "",
                                           "start_date")
        end_var, end_entry = add_entry("Дата завершення (YYYY-MM-DD):",
                                       exp_data[9] if exp_data and exp_data[9] else "",
                                       "end_date")

        # 3) деталізація витрат
        tk.Label(grid_frame, text="ДЕТАЛЬНІ ВИТРАТИ ЕКСПЕДИЦІЇ", font=('Segoe UI', 12, 'bold'),
                 fg=self.colors['accent_blue'], bg=self.colors['bg_card']).grid(
            row=row, column=0, columnspan=2, sticky='w', padx=15, pady=(10, 5)
        )
        row += 1

        cost_action_frame = tk.Frame(grid_frame, bg=self.colors['bg_card'])
        cost_action_frame.grid(row=row, column=0, columnspan=2, sticky='ew', padx=15, pady=(0, 5))
        row += 1

        new_cost_type_var = tk.StringVar(value=cost_types_data[0][1] if cost_types_data else "")
        new_cost_amount_var = tk.StringVar(value="0")

        ttk.Combobox(cost_action_frame, textvariable=new_cost_type_var,
                     values=[c[1] for c in cost_types_data], state='readonly', width=30)\
            .pack(side='left', padx=5, fill='x', expand=True)

        tk.Entry(cost_action_frame, textvariable=new_cost_amount_var,
                 width=10, font=('Segoe UI', 10)).pack(side='left', padx=5)

        cost_list_frame = tk.Frame(grid_frame, bg=self.colors['bg_card'])
        cost_list_frame.grid(row=row, column=0, columnspan=2, sticky='ew', padx=15, pady=5)
        row += 1

        cost_tree = ttk.Treeview(cost_list_frame, columns=('type', 'amount'),
                                 show='headings', height=2, style="Custom.Treeview")
        cost_tree.heading('type', text='Тип витрат')
        cost_tree.heading('amount', text='Сума')
        cost_tree.column('type', width=250, stretch=tk.YES)
        cost_tree.column('amount', width=150, stretch=tk.NO)
        cost_tree.pack(side='left', fill='x', expand=True)

        cost_scroll = ttk.Scrollbar(cost_list_frame, orient='vertical', command=cost_tree.yview)
        cost_scroll.pack(side='right', fill='y')
        cost_tree.config(yscrollcommand=cost_scroll.set)

        current_costs_cache = {}

        def load_costs_for_edit(key_):
            if mode != 'edit' or not key_:
                return
            try:
                self.cursor.execute("""
                    SELECT fc.cost_id, fc.cost_type_key, ct.cost_name, fc.amount
                    FROM fact_expedition_costs fc
                    JOIN dim_cost_types ct ON fc.cost_type_key = ct.cost_type_key
                    WHERE fc.expedition_key = ?
                """, (key_,))
                costs = self.cursor.fetchall()
                cost_tree.delete(*cost_tree.get_children())
                current_costs_cache.clear()

                for cost_id, type_key, type_name, amount in costs:
                    cost_tree.insert('', 'end', text=cost_id, values=(type_name, f"{amount:.2f}"))
                    current_costs_cache[cost_id] = (type_key, float(amount))
            except Exception as e:
                messagebox.showerror("Помилка", f"Не вдалося завантажити витрати: {e}")

        load_costs_for_edit(exp_key)

        def add_cost():
            try:
                type_name = new_cost_type_var.get()
                amount = float(new_cost_amount_var.get().replace(',', '.'))
                if amount <= 0:
                    raise ValueError("Сума має бути більшою за 0")

                type_key = next(k for k, v in cost_types_data if v == type_name)

                temp_id = -(len(current_costs_cache) + 1)
                cost_tree.insert('', 'end', text=temp_id, values=(type_name, f"{amount:.2f}"))
                current_costs_cache[temp_id] = (type_key, amount)
                new_cost_amount_var.set("0")
                update_fields()

            except Exception as e:
                messagebox.showerror("Помилка", f"Не вдалося додати витрату: {e}")

        def remove_cost():
            selected = cost_tree.focus()
            if not selected:
                messagebox.showwarning("Увага", "Оберіть витрату для видалення.")
                return
            try:
                cost_id = int(cost_tree.item(selected, 'text'))
                if cost_id in current_costs_cache:
                    del current_costs_cache[cost_id]
                cost_tree.delete(selected)
                update_fields()
            except Exception:
                messagebox.showwarning("Увага", "Оберіть витрату для видалення.")

        tk.Button(cost_action_frame, text="Додати", command=add_cost,
                  bg=self.colors['accent_blue'], fg='white', relief='flat',
                  font=('Segoe UI', 10, 'bold')).pack(side='left', padx=10)

        tk.Button(cost_action_frame, text="Видалити", command=remove_cost,
                  bg=self.colors['bg_medium'], fg=self.colors['text_light'], relief='flat',
                  font=('Segoe UI', 10)).pack(side='left', padx=10)

        # 4) скарби
        tk.Label(grid_frame, text="ЗНАЙДЕНІ СКАРБИ", font=('Segoe UI', 12, 'bold'),
                 fg=self.colors['accent_blue'], bg=self.colors['bg_card']).grid(
            row=row, column=0, columnspan=2, sticky='w', padx=15, pady=(10, 5)
        )
        row += 1

        treasure_val = exp_data[4] if exp_data else 0
        success_val = exp_data[6] if exp_data else 0

        treasure_var, treasure_entry = add_entry("Загальна вартість скарбів:", str(treasure_val), "treasure")
        success_var, success_entry = add_entry("Успішність (%):", str(success_val), "success")

        tk.Label(grid_frame, text="Типи скарбів (Ctrl+клік):", fg=self.colors['text_light'],
                 bg=self.colors['bg_card'], font=('Segoe UI', 10)).grid(
            row=row, column=0, sticky='w', padx=15, pady=5
        )

        listbox_frame = tk.Frame(grid_frame, bg=self.colors['bg_card'])
        listbox_frame.grid(row=row, column=1, sticky='ew', padx=15, pady=5)
        row += 1

        treasure_listbox = tk.Listbox(listbox_frame, selectmode='multiple', height=2,
                                      bg='white', fg='black', font=('Segoe UI', 10),
                                      exportselection=0, selectbackground=self.colors['accent_blue'])
        treasure_listbox.pack(side='left', fill='both', expand=True)

        listbox_scroll = ttk.Scrollbar(listbox_frame, orient='vertical', command=treasure_listbox.yview)
        listbox_scroll.pack(side='right', fill='y')
        treasure_listbox.config(yscrollcommand=listbox_scroll.set)

        if treasure_types:
            for tt in treasure_types:
                treasure_listbox.insert('end', tt[1])

            if mode == 'edit' and exp_key:
                try:
                    self.cursor.execute("SELECT treasure_type_key FROM fact_treasure_finds WHERE expedition_key = ?",
                                        (exp_key,))
                    current_types = [r[0] for r in self.cursor.fetchall()]
                    for idx, (tt_key, _) in enumerate(treasure_types):
                        if tt_key in current_types:
                            treasure_listbox.selection_set(idx)
                except Exception:
                    pass
        else:
            treasure_listbox.insert('end', "(Типи скарбів не завантажені)")

        fields['treasure_types'] = (treasure_listbox, treasure_types)

        # 5) ROI
        roi_var = tk.StringVar(value="0.0%")
        tk.Label(grid_frame, text="Розрахований ROI:", fg=self.colors['text_light'],
                 bg=self.colors['bg_card'], font=('Segoe UI', 10, 'bold')).grid(
            row=row, column=0, sticky='w', padx=15, pady=8
        )
        tk.Label(grid_frame, textvariable=roi_var, fg=self.colors['accent_green'],
                 bg=self.colors['bg_card'], font=('Segoe UI', 10, 'bold')).grid(
            row=row, column=1, sticky='w', padx=15, pady=8
        )
        row += 1

        def calculate_roi():
            try:
                total_treasure = float(treasure_var.get())
                total_cost = sum(amount for _, amount in current_costs_cache.values())
                if total_cost > 0:
                    roi = ((total_treasure - total_cost) / total_cost) * 100
                    roi_var.set(f"{roi:.1f}%")
                else:
                    roi = 0.0
                    roi_var.set("N/A (Cost 0)")
                return total_cost, roi
            except Exception:
                roi_var.set("Error")
                return 0.0, 0.0

        def update_fields(*args):
            total_cost, roi = calculate_roi()
            status = (status_var.get() or "").lower()

            is_planned = ('заплановано' in status) or ('запланована' in status)
            is_completed = ('завершена' in status) or ('завершено' in status)

            start_entry.config(state='normal', bg='white')
            end_entry.config(state='normal' if is_completed else 'disabled',
                             bg='white' if is_completed else self.colors['disabled'])

            for entry in (treasure_entry, success_entry):
                entry.config(state='disabled' if is_planned else 'normal',
                             bg=self.colors['disabled'] if is_planned else 'white')

            treasure_listbox.config(state='disabled' if is_planned else 'normal',
                                    bg=self.colors['disabled'] if is_planned else 'white')

            # керування витратами
            state_cost = 'disabled' if is_planned else 'normal'
            for widget in cost_action_frame.winfo_children():
                try:
                    widget.config(state=state_cost)
                except Exception:
                    pass

            if is_planned:
                new_cost_amount_var.set("0")

        status_var.trace('w', update_fields)
        treasure_var.trace('w', update_fields)
        new_cost_amount_var.trace('w', update_fields)
        update_fields()

        def save():
            try:
                self.conn.execute("BEGIN")

                status_key = next(k for k, v in status_data if v == status_var.get())
                start_date = start_var.get().strip() or None
                end_date = end_var.get().strip() or None

                if start_date:
                    datetime.strptime(start_date, '%Y-%m-%d')
                if end_date:
                    datetime.strptime(end_date, '%Y-%m-%d')

                treasure = float(treasure_var.get())
                success = float(success_var.get())

                total_cost, roi = calculate_roi()

                selected_indices = treasure_listbox.curselection()
                selected_treasures = [treasure_types[i] for i in selected_indices] if treasure_types else []
                if treasure > 0 and not selected_treasures:
                    raise ValueError("Виберіть хоча б один тип скарбу, якщо знайдена вартість > 0!")

                if mode == 'add':
                    captain_key = next(k for k, v in captain_data if v == fields['captain'][0].get())
                    ship_key = next(k for k, v in ship_data if v == fields['ship'][0].get())
                    location_key = next(k for k, v in location_data if v == fields['location'][0].get())
                    date_str = fields['date'][0].get()

                    self.cursor.execute("SELECT date_key FROM dim_date WHERE full_date=?", (date_str,))
                    row_date = self.cursor.fetchone()
                    if not row_date:
                        raise ValueError("Дата відсутня в довіднику dim_date")
                    date_key = row_date[0]

                    self.cursor.execute("SELECT COALESCE(MAX(expedition_key),0)+1 FROM fact_expeditions")
                    exp_to_save = (self.cursor.fetchone() or [1])[0]

                    self.cursor.execute("""
                        INSERT INTO fact_expeditions
                        (expedition_key, captain_key, ship_key, location_key, date_key,
                         treasure_value_found, expedition_cost, success_rate_percent,
                         roi_percent, status_key, start_date, end_date)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (exp_to_save, captain_key, ship_key, location_key, date_key,
                          treasure, total_cost, success, roi, status_key, start_date, end_date))
                else:
                    exp_to_save = exp_key
                    self.cursor.execute("""
                        UPDATE fact_expeditions
                        SET status_key = ?, start_date = ?, end_date = ?,
                            treasure_value_found = ?, expedition_cost = ?,
                            success_rate_percent = ?, roi_percent = ?
                        WHERE expedition_key = ?
                    """, (status_key, start_date, end_date, treasure, total_cost, success, roi, exp_key))

                    self.cursor.execute("DELETE FROM fact_treasure_finds WHERE expedition_key = ?", (exp_key,))
                    self.cursor.execute("DELETE FROM fact_expedition_costs WHERE expedition_key = ?", (exp_key,))

                # витрати
                for type_key, amount in current_costs_cache.values():
                    self.cursor.execute("""
                        INSERT INTO fact_expedition_costs (expedition_key, cost_type_key, amount, cost_date)
                        VALUES (?, ?, ?, ?)
                    """, (exp_to_save, type_key, amount, datetime.now().strftime("%Y-%m-%d")))

                # скарби
                if selected_treasures and treasure > 0:
                    value_per = treasure / len(selected_treasures)
                    pct = 100.0 / len(selected_treasures)
                    for tt_key, _ in selected_treasures:
                        self.cursor.execute("""
                            INSERT INTO fact_treasure_finds
                            (expedition_key, treasure_type_key, treasure_value, treasure_percentage)
                            VALUES (?, ?, ?, ?)
                        """, (exp_to_save, tt_key, value_per, pct))

                self.conn.commit()
                messagebox.showinfo("Успіх", f"Експедицію #{exp_to_save} {'додано' if mode == 'add' else 'оновлено'}!")
                window.destroy()
                self.refresh_data(show_message=False)

            except Exception as e:
                self.conn.rollback()
                messagebox.showerror("Помилка", f"Не вдалося зберегти:\n{e}\n\n{traceback.format_exc()}")

        btn_text = "ЗБЕРЕГТИ ЕКСПЕДИЦІЮ" if mode == 'add' else "ЗБЕРЕГТИ ЗМІНИ"
        tk.Button(window, text=btn_text, command=save,
                  bg=self.colors['accent_green'], fg='white',
                  font=('Segoe UI', 14, 'bold'),
                  relief='flat', padx=20, pady=15, cursor='hand2')\
            .pack(fill='x', padx=30, pady=(0, 20), side='bottom')

    # ==========================================================================
    # EDIT EXPEDITION LIST + OPEN EDITOR
    # ==========================================================================

    def show_edit_expedition(self):
        win = tk.Toplevel(self.root)
        win.title("Редагувати Експедицію")
        win.geometry("1100x600")
        win.configure(bg=self.colors['bg_dark'])

        tk.Label(win, text="Оберіть експедицію для редагування",
                 font=('Segoe UI', 16, 'bold'),
                 fg=self.colors['text_light'],
                 bg=self.colors['bg_dark']).pack(pady=20)

        try:
            self.cursor.execute("""
                SELECT
                    ROW_NUMBER() OVER (ORDER BY fe.expedition_key ASC) as row_num,
                    fe.expedition_key, d.full_date, p.pirate_name,
                    l.location_name, ds.status_name, fe.start_date, fe.end_date
                FROM fact_expeditions fe
                JOIN dim_date d ON fe.date_key = d.date_key
                JOIN dim_pirates p ON fe.captain_key = p.pirate_key
                JOIN dim_locations l ON fe.location_key = l.location_key
                JOIN dim_status ds ON fe.status_key = ds.status_key
                ORDER BY fe.expedition_key ASC
                LIMIT 100
            """)
            expeditions = self.cursor.fetchall()
        except Exception as e:
            messagebox.showerror("Помилка", f"Не вдалося завантажити:\n{e}")
            win.destroy()
            return

        tree_frame = tk.Frame(win, bg=self.colors['bg_card'])
        tree_frame.pack(fill='both', expand=True, padx=20, pady=(0, 20))

        scrollbar = ttk.Scrollbar(tree_frame)
        scrollbar.pack(side='right', fill='y')

        columns = ('№', 'ID_real', 'Дата рег.', 'Капітан', 'Локація', 'Статус', 'Початок', 'Завершення')
        tree = ttk.Treeview(tree_frame, columns=columns, show='headings',
                            style="Custom.Treeview", yscrollcommand=scrollbar.set)
        scrollbar.config(command=tree.yview)

        tree.heading('№', text='№')
        tree.column('№', width=50, anchor='center')

        tree.heading('ID_real', text='')
        tree.column('ID_real', width=0, minwidth=0, stretch=tk.NO)

        for col in columns[2:]:
            tree.heading(col, text=col)
            tree.column(col, width=120)

        for exp in expeditions:
            tree.insert('', 'end', values=(exp[0], exp[1], exp[2], exp[3], exp[4], exp[5],
                                           exp[6] or "—", exp[7] or "—"))

        tree.pack(fill='both', expand=True)

        def edit_selected():
            selected = tree.focus()
            if not selected:
                messagebox.showwarning("Увага", "Оберіть експедицію")
                return
            exp_key = tree.item(selected, 'values')[1]
            win.destroy()
            self.open_expedition_editor(exp_key)

        tk.Button(win, text="РЕДАГУВАТИ ОБРАНУ", command=edit_selected,
                  bg=self.colors['accent_yellow'], fg='white',
                  font=('Segoe UI', 12, 'bold'),
                  relief='flat', padx=30, pady=12, cursor='hand2').pack(pady=10)

    def open_expedition_editor(self, exp_key):
        try:
            self.cursor.execute("""
                SELECT
                    fe.captain_key, fe.ship_key, fe.location_key, fe.date_key,
                    fe.treasure_value_found, fe.expedition_cost, fe.success_rate_percent,
                    fe.status_key, fe.start_date, fe.end_date,
                    p.pirate_name, s.ship_name, l.location_name, d.full_date, ds.status_name
                FROM fact_expeditions fe
                JOIN dim_pirates p ON fe.captain_key = p.pirate_key
                JOIN dim_ships s ON fe.ship_key = s.ship_key
                JOIN dim_locations l ON fe.location_key = l.location_key
                JOIN dim_date d ON fe.date_key = d.date_key
                JOIN dim_status ds ON fe.status_key = ds.status_key
                WHERE fe.expedition_key = ?
            """, (exp_key,))
            exp_data = self.cursor.fetchone()
            if not exp_data:
                messagebox.showerror("Помилка", "Експедицію не знайдено")
                return
        except Exception as e:
            messagebox.showerror("Помилка", f"Не вдалося завантажити:\n{e}")
            return

        win = tk.Toplevel(self.root)
        win.title(f"Редагування #{exp_key}")
        win.geometry("800x900")
        win.configure(bg=self.colors['bg_dark'])

        tk.Label(win, text=f"Редагування Експедиції #{exp_key}",
                 font=('Segoe UI', 18, 'bold'),
                 fg=self.colors['text_light'],
                 bg=self.colors['bg_dark']).pack(pady=(20, 10))

        form_frame = tk.Frame(win, bg=self.colors['bg_card'])
        form_frame.pack(side="top", fill="both", expand=True, padx=30, pady=20)

        self.build_expedition_form(form_frame, win, mode='edit', exp_key=exp_key, exp_data=exp_data)

    # ==========================================================================
    # VIEW DATA
    # ==========================================================================

    def show_data_viewer(self):
        win = tk.Toplevel(self.root)
        win.title("Перегляд Експедицій")
        win.geometry("1300x700")
        win.configure(bg=self.colors['bg_dark'])

        tk.Label(win, text="Перегляд Експедицій",
                 font=('Segoe UI', 18, 'bold'),
                 fg=self.colors['text_light'],
                 bg=self.colors['bg_dark']).pack(pady=20)

        try:
            self.cursor.execute("""
                SELECT
                    ROW_NUMBER() OVER (ORDER BY fe.expedition_key ASC) as row_num,
                    fe.expedition_key, d.full_date, p.pirate_name, s.ship_name,
                    l.location_name, fe.treasure_value_found/1000000.0,
                    fe.success_rate_percent, ds.status_name,
                    fe.start_date, fe.end_date,
                    (SELECT GROUP_CONCAT(tt.type_name, ', ')
                     FROM fact_treasure_finds ftf
                     JOIN dim_treasure_types tt ON ftf.treasure_type_key = tt.treasure_type_key
                     WHERE ftf.expedition_key = fe.expedition_key) as types
                FROM fact_expeditions fe
                JOIN dim_date d ON fe.date_key = d.date_key
                JOIN dim_pirates p ON fe.captain_key = p.pirate_key
                JOIN dim_ships s ON fe.ship_key = s.ship_key
                JOIN dim_locations l ON fe.location_key = l.location_key
                JOIN dim_status ds ON fe.status_key = ds.status_key
                ORDER BY fe.expedition_key ASC
                LIMIT 100
            """)
            data = self.cursor.fetchall()
        except Exception as e:
            messagebox.showerror("Помилка", f"Не вдалося завантажити:\n{e}")
            data = []

        tree_frame = tk.Frame(win, bg=self.colors['bg_card'])
        tree_frame.pack(fill='both', expand=True, padx=20, pady=(0, 20))

        scrollbar = ttk.Scrollbar(tree_frame)
        scrollbar.pack(side='right', fill='y')

        columns = ('№', 'ID_real', 'Дата', 'Капітан', 'Корабель', 'Локація',
                   'Скарб(M)', 'Успіх%', 'Статус', 'Початок', 'Кінець', 'Типи скарбів')

        tree = ttk.Treeview(tree_frame, columns=columns, show='headings',
                            style="Custom.Treeview", yscrollcommand=scrollbar.set)
        scrollbar.config(command=tree.yview)

        tree.heading('№', text='№')
        tree.column('№', width=50, anchor='center')

        tree.heading('ID_real', text='')
        tree.column('ID_real', width=0, minwidth=0, stretch=tk.NO)

        widths = [100, 120, 120, 120, 80, 70, 100, 100, 100, 200]
        for col, w in zip(columns[2:], widths):
            tree.heading(col, text=col)
            tree.column(col, width=w)

        for r in data:
            tree.insert('', 'end', values=(
                r[0], r[1], r[2], r[3], r[4], r[5],
                f"{r[6]:.1f}", f"{r[7]:.0f}%", r[8],
                r[9] or "—", r[10] or "—", r[11] or "—"
            ))

        tree.pack(fill='both', expand=True)

        def show_details():
            selected = tree.focus()
            if not selected:
                messagebox.showwarning("Увага", "Виберіть експедицію")
                return
            exp_key = tree.item(selected, 'values')[1]

            try:
                self.cursor.execute("""
                    SELECT tt.type_name, ftf.treasure_value/1000000.0, ftf.treasure_percentage
                    FROM fact_treasure_finds ftf
                    JOIN dim_treasure_types tt ON ftf.treasure_type_key = tt.treasure_type_key
                    WHERE ftf.expedition_key = ?
                """, (exp_key,))
                finds = self.cursor.fetchall()

                self.cursor.execute("""
                    SELECT ct.cost_name, fc.amount/1000000.0
                    FROM fact_expedition_costs fc
                    JOIN dim_cost_types ct ON fc.cost_type_key = ct.cost_type_key
                    WHERE fc.expedition_key = ?
                """, (exp_key,))
                costs = self.cursor.fetchall()
            except Exception:
                finds, costs = [], []

            msg = f"Експедиція #{exp_key}\n{'='*40}\n"

            if finds:
                msg += "ЗНАЙДЕНІ СКАРБИ:\n"
                total_treasure = sum(f[1] for f in finds)
                for name, val, pct in finds:
                    msg += f"• {name}: {val:.2f}M ({pct:.1f}%)\n"
                msg += f"{'-'*40}\nЗАГАЛОМ СКАРБ: {total_treasure:.2f}M\n"
            else:
                msg += "СКАРБИ: не знайдені.\n"

            msg += f"{'='*40}\n"

            if costs:
                msg += "ВИТРАТИ (Деталізація):\n"
                total_cost = sum(c[1] for c in costs)
                for name, val in costs:
                    msg += f"• {name}: {val:.2f}M\n"
                msg += f"{'-'*40}\nЗАГАЛОМ ВИТРАТИ: {total_cost:.2f}M"
            else:
                msg += "ВИТРАТИ: не зафіксовані."

            messagebox.showinfo("Деталі", msg)

        btn_frame = tk.Frame(win, bg=self.colors['bg_dark'])
        btn_frame.pack(pady=10)

        tk.Button(btn_frame, text="Показати деталі", command=show_details,
                  bg=self.colors['accent_blue'], fg='white',
                  font=('Segoe UI', 11, 'bold'),
                  relief='flat', padx=20, pady=10, cursor='hand2').pack(side='left', padx=5)

        tk.Button(btn_frame, text="Оновити",
                  command=lambda: [win.destroy(), self.show_data_viewer()],
                  bg=self.colors['accent_green'], fg='white',
                  font=('Segoe UI', 11, 'bold'),
                  relief='flat', padx=20, pady=10, cursor='hand2').pack(side='left', padx=5)

    # ==========================================================================
    # DELETE DATA
    # ==========================================================================

    def show_delete_data_window(self):
        win = tk.Toplevel(self.root)
        win.title("Видалити Дані")
        win.geometry("900x600")
        win.configure(bg=self.colors['bg_dark'])

        tk.Label(win, text="Видалення Даних",
                 font=('Segoe UI', 18, 'bold'),
                 fg=self.colors['text_light'],
                 bg=self.colors['bg_dark']).pack(pady=20)

        try:
            self.cursor.execute("""
                SELECT
                    ROW_NUMBER() OVER (ORDER BY fe.expedition_key ASC) as row_num,
                    fe.expedition_key,
                    d.full_date, p.pirate_name,
                    l.location_name, fe.treasure_value_found/1000000.0
                FROM fact_expeditions fe
                JOIN dim_date d ON fe.date_key = d.date_key
                JOIN dim_pirates p ON fe.captain_key = p.pirate_key
                JOIN dim_locations l ON fe.location_key = l.location_key
                ORDER BY fe.expedition_key ASC
                LIMIT 100
            """)
            data = self.cursor.fetchall()
        except Exception as e:
            messagebox.showerror("Помилка", f"Не вдалося завантажити:\n{e}")
            data = []

        tree_frame = tk.Frame(win, bg=self.colors['bg_card'])
        tree_frame.pack(fill='both', expand=True, padx=20, pady=(0, 20))

        scrollbar = ttk.Scrollbar(tree_frame)
        scrollbar.pack(side='right', fill='y')

        columns = ('№', 'ID_real', 'Дата', 'Капітан', 'Локація', 'Скарб (M)')
        tree = ttk.Treeview(tree_frame, columns=columns, show='headings',
                            style="Custom.Treeview", yscrollcommand=scrollbar.set)
        scrollbar.config(command=tree.yview)

        tree.heading('№', text='№')
        tree.column('№', width=50, anchor='center')
        tree.heading('ID_real', text='')
        tree.column('ID_real', width=0, minwidth=0, stretch=tk.NO)

        for col in columns[2:]:
            tree.heading(col, text=col)
            tree.column(col, width=150)

        for r in data:
            tree.insert('', 'end', values=(r[0], r[1], r[2], r[3], r[4], f"{r[5]:.1f}"))

        tree.pack(fill='both', expand=True)

        def delete_selected():
            selected = tree.focus()
            if not selected:
                messagebox.showwarning("Увага", "Виберіть експедицію для видалення")
                return

            values = tree.item(selected, 'values')
            exp_key = values[1]
            row_num = values[0]

            if not messagebox.askyesno("Підтвердження",
                                       f"Видалити експедицію №{row_num} (ID: {exp_key})?\nЦю дію неможливо скасувати!"):
                return

            try:
                self.cursor.execute("DELETE FROM fact_expeditions WHERE expedition_key = ?", (exp_key,))
                self.conn.commit()
                messagebox.showinfo("Успіх", f"Експедицію №{row_num} (ID: {exp_key}) видалено!")
                win.destroy()
                self.refresh_data()
            except Exception as e:
                self.conn.rollback()
                messagebox.showerror("Помилка", f"Не вдалося видалити:\n{e}")

        tk.Button(win, text="ВИДАЛИТИ ОБРАНУ", command=delete_selected,
                  bg='#ef4444', fg='white',
                  font=('Segoe UI', 12, 'bold'),
                  relief='flat', padx=30, pady=12, cursor='hand2').pack(pady=10)

    # ==========================================================================
    # OLAP + REPORTS (твоя логіка збережена)
    # ==========================================================================

    def show_olap_window(self):
        win = tk.Toplevel(self.root)
        win.title("OLAP Операції")
        win.geometry("800x650")
        win.configure(bg=self.colors['bg_dark'])

        tk.Label(win, text="OLAP Операції", font=('Segoe UI', 18, 'bold'),
                 fg=self.colors['text_light'], bg=self.colors['bg_dark']).pack(pady=20)

        operations = [
            ("Drill-Down по часу", self.olap_drill_down_time),
            ("Roll-Up по локаціях", self.olap_roll_up),
            ("Slice по року", self.olap_slice),
            ("Dice (фільтри)", self.olap_dice),
            ("Pivot таблиця", self.olap_pivot),
            ("Аналіз Витрат по Типах", self.olap_cost_analysis)
        ]

        for op_name, op_func in operations:
            btn = tk.Button(win, text=op_name,
                            command=lambda f=op_func: self.execute_olap(f),
                            bg=self.colors['bg_card'], fg=self.colors['text_light'],
                            font=('Segoe UI', 12), relief='flat',
                            padx=20, pady=15, cursor='hand2')
            btn.pack(fill='x', padx=50, pady=5)
            btn.bind('<Enter>', lambda e, b=btn: b.configure(bg=self.colors['accent_blue']))
            btn.bind('<Leave>', lambda e, b=btn: b.configure(bg=self.colors['bg_card']))

    def execute_olap(self, func):
        result_win = tk.Toplevel(self.root)
        result_win.title("Результати OLAP")
        result_win.geometry("1000x600")
        result_win.configure(bg=self.colors['bg_dark'])

        tree_frame = tk.Frame(result_win, bg=self.colors['bg_card'])
        tree_frame.pack(fill='both', expand=True, padx=20, pady=20)

        result = func()
        if isinstance(result, list) and len(result) == 2:
            self.display_table_result(tree_frame, result)
        else:
            self.display_text_result(tree_frame, str(result))

    def display_table_result(self, parent, data):
        if not data or not data[1]:
            tk.Label(parent, text="Немає даних", bg=self.colors['bg_card'],
                     fg=self.colors['text_light'], font=('Segoe UI', 12)).pack(pady=50)
            return

        headers, rows = data
        scrollbar = ttk.Scrollbar(parent)
        scrollbar.pack(side='right', fill='y')

        tree = ttk.Treeview(parent, columns=headers, show='headings',
                            style="Custom.Treeview", yscrollcommand=scrollbar.set)
        scrollbar.config(command=tree.yview)

        for header in headers:
            tree.heading(header, text=header)
            tree.column(header, width=max(150, len(header) * 10))

        for r in rows:
            tree.insert('', 'end', values=r)

        tree.pack(fill='both', expand=True)

    def display_text_result(self, parent, text):
        scrollbar = tk.Scrollbar(parent)
        scrollbar.pack(side='right', fill='y')

        text_widget = tk.Text(parent, bg=self.colors['bg_medium'],
                              fg=self.colors['text_light'], font=('Consolas', 10),
                              yscrollcommand=scrollbar.set, wrap='word')
        text_widget.pack(fill='both', expand=True)
        scrollbar.config(command=text_widget.yview)

        text_widget.insert('1.0', text)
        text_widget.config(state='disabled')

    def olap_cost_analysis(self):
        try:
            self.cursor.execute("""
                SELECT
                    ct.cost_name,
                    COUNT(fc.expedition_key),
                    CAST(SUM(fc.amount)/1000000.0 AS REAL) as total_cost_M,
                    CAST(AVG(fc.amount) AS REAL) as avg_cost
                FROM fact_expedition_costs fc
                JOIN dim_cost_types ct ON fc.cost_type_key = ct.cost_type_key
                GROUP BY ct.cost_name
                ORDER BY 3 DESC
            """)
            data = self.cursor.fetchall()
        except Exception:
            return [['Помилка'], [('Помилка завантаження детальних витрат',)]]

        headers = ['Тип витрат', 'К-ть операцій', 'Загальні витрати (M)', 'Сер. витрата']
        rows = [(r[0], r[1], f"{r[2]:.2f}", f"{r[3]:.2f}") for r in data]
        return [headers, rows]

    def olap_drill_down_time(self):
        try:
            self.cursor.execute("""
                SELECT d.year, d.quarter_name, COUNT(fe.expedition_key),
                       CAST(SUM(fe.treasure_value_found)/1000000.0 AS REAL),
                       CAST(AVG(fe.success_rate_percent) AS REAL)
                FROM fact_expeditions fe
                JOIN dim_date d ON fe.date_key = d.date_key
                GROUP BY d.year, d.quarter
                ORDER BY d.year DESC, d.quarter
            """)
            data = self.cursor.fetchall()
        except Exception:
            return [['Помилка'], [('Помилка завантаження',)]]

        headers = ['Рік', 'Квартал', 'Експедиції', 'Скарби (M)', 'Успішність %']
        rows = [(r[0], r[1], r[2], f"{r[3]:.2f}", f"{r[4]:.1f}") for r in data]
        return [headers, rows]

    def olap_roll_up(self):
        try:
            self.cursor.execute("""
                SELECT l.region, COUNT(fe.expedition_key),
                       CAST(SUM(fe.treasure_value_found)/1000000.0 AS REAL)
                FROM fact_expeditions fe
                JOIN dim_locations l ON fe.location_key = l.location_key
                GROUP BY l.region
                ORDER BY 3 DESC
            """)
            data = self.cursor.fetchall()
        except Exception:
            return [['Помилка'], [('Помилка завантаження',)]]

        headers = ['Регіон', 'Експедиції', 'Скарби (M)']
        rows = [(r[0], r[1], f"{r[2]:.1f}") for r in data]
        return [headers, rows]

    def olap_slice(self):
        year = simpledialog.askinteger("Slice", "Введіть рік:", initialvalue=datetime.now().year)
        if year is None:
            return [['Статус'], [('Операцію скасовано',)]]

        try:
            self.cursor.execute("""
                SELECT p.pirate_name, s.ship_name, l.location_name,
                       CAST(fe.treasure_value_found/1000000.0 AS REAL),
                       CAST(fe.success_rate_percent AS REAL)
                FROM fact_expeditions fe
                JOIN dim_date d ON fe.date_key = d.date_key
                JOIN dim_pirates p ON fe.captain_key = p.pirate_key
                JOIN dim_ships s ON fe.ship_key = s.ship_key
                JOIN dim_locations l ON fe.location_key = l.location_key
                WHERE d.year = ?
                ORDER BY 4 DESC
                LIMIT 50
            """, (year,))
            data = self.cursor.fetchall()
        except Exception:
            return [['Помилка'], [('Помилка завантаження',)]]

        if not data:
            return [['Статус'], [(f'Немає даних за {year} рік',)]]

        headers = ['Капітан', 'Корабель', 'Локація', 'Скарб (M)', 'Успіх %']
        rows = [(r[0], r[1], r[2], f"{r[3]:.2f}", f"{r[4]:.1f}") for r in data]
        return [headers, rows]

    def olap_dice(self):
        filter_win = tk.Toplevel(self.root)
        filter_win.title("Фільтри Dice")
        filter_win.geometry("450x500")
        filter_win.configure(bg=self.colors['bg_dark'])
        filter_win.transient(self.root)

        tk.Label(filter_win, text="Встановіть фільтри для Dice",
                 font=('Segoe UI', 14, 'bold'),
                 fg=self.colors['text_light'],
                 bg=self.colors['bg_dark']).pack(pady=20)

        filters_frame = tk.Frame(filter_win, bg=self.colors['bg_card'])
        filters_frame.pack(fill='both', expand=True, padx=20, pady=20)

        def add_filter_row(label, default):
            rowf = tk.Frame(filters_frame, bg=self.colors['bg_card'])
            rowf.pack(fill='x', padx=20, pady=10)
            tk.Label(rowf, text=label, bg=self.colors['bg_card'],
                     fg=self.colors['text_light'], font=('Segoe UI', 10)).pack(side='left', padx=10)
            var = tk.StringVar(value=default)
            tk.Entry(rowf, textvariable=var, width=15, font=('Segoe UI', 10)).pack(side='left')
            return var

        year_var = add_filter_row("Рік (від):", "2020")
        success_var = add_filter_row("Успішність (від %):", "50")
        treasure_var = add_filter_row("Скарби (від M):", "1")

        result_data = {'data': None}

        def apply_filters():
            try:
                min_year = int(year_var.get())
                min_success = float(success_var.get())
                min_treasure = float(treasure_var.get()) * 1000000

                query = """
                    SELECT
                        d.year as 'Рік',
                        l.region as 'Регіон',
                        p.pirate_name as 'Капітан',
                        COUNT(fe.expedition_key) as 'Експедиції',
                        CAST(SUM(fe.treasure_value_found)/1000000.0 AS REAL) as 'Скарби (M)',
                        CAST(AVG(fe.success_rate_percent) AS REAL) as 'Успішність %'
                    FROM fact_expeditions fe
                    JOIN dim_date d ON fe.date_key = d.date_key
                    JOIN dim_locations l ON fe.location_key = l.location_key
                    JOIN dim_pirates p ON fe.captain_key = p.pirate_key
                    WHERE d.year >= ?
                      AND fe.success_rate_percent >= ?
                      AND fe.treasure_value_found >= ?
                    GROUP BY d.year, l.region, p.pirate_key
                    ORDER BY SUM(fe.treasure_value_found) DESC
                    LIMIT 50
                """
                self.cursor.execute(query, (min_year, min_success, min_treasure))
                data = self.cursor.fetchall()

                if not data:
                    result_data['data'] = [['Статус'], [('Немає даних за заданими фільтрами',)]]
                else:
                    headers = ['Рік', 'Регіон', 'Капітан', 'Експедиції', 'Скарби (M)', 'Успішність %']
                    rows = [(r[0], r[1], r[2], r[3], f"{r[4]:.2f}", f"{r[5]:.1f}") for r in data]
                    result_data['data'] = [headers, rows]

            except Exception as e:
                messagebox.showerror("Помилка фільтрації", f"Помилка: {e}")
                result_data['data'] = [['Помилка'], [(f"Помилка: {e}",)]]

            filter_win.destroy()

        def cancel_filters():
            result_data['data'] = [['Статус'], [('Операцію скасовано',)]]
            filter_win.destroy()

        btn_frame = tk.Frame(filters_frame, bg=self.colors['bg_card'])
        btn_frame.pack(pady=30)

        tk.Button(btn_frame, text="Застосувати", command=apply_filters,
                  bg=self.colors['accent_blue'], fg='white',
                  font=('Segoe UI', 12, 'bold'), relief='flat',
                  padx=30, pady=12, cursor='hand2').pack(side='left', padx=10)

        tk.Button(btn_frame, text="Скасувати", command=cancel_filters,
                  bg=self.colors['bg_medium'], fg=self.colors['text_light'],
                  font=('Segoe UI', 10), relief='flat',
                  padx=20, pady=8, cursor='hand2').pack(side='left', padx=10)

        self.root.wait_window(filter_win)
        return result_data['data'] if result_data['data'] else [['Статус'], [('Операцію скасовано',)]]

    def olap_pivot(self):
        try:
            self.cursor.execute("""
                SELECT d.year, l.region, SUM(fe.treasure_value_found)
                FROM fact_expeditions fe
                JOIN dim_date d ON fe.date_key = d.date_key
                JOIN dim_locations l ON fe.location_key = l.location_key
                GROUP BY d.year, l.region
                ORDER BY d.year, l.region
            """)
            data = self.cursor.fetchall()
        except Exception:
            return [['Помилка'], [('Помилка завантаження',)]]

        pivot, regions, years = {}, set(), set()
        for year, region, treasure in data:
            years.add(year)
            regions.add(region)
            pivot.setdefault(year, {})[region] = treasure

        years = sorted(years)
        regions = sorted(regions)

        headers = ['Рік'] + list(regions)
        rows = []
        for y in years:
            row = [str(y)]
            for reg in regions:
                value = pivot.get(y, {}).get(reg, 0)
                row.append(f"{value / 1000000:.1f}")
            rows.append(tuple(row))

        return [headers, rows]

    def show_analytics_window(self):
        win = tk.Toplevel(self.root)
        win.title("Аналітичні Звіти")
        win.geometry("800x600")
        win.configure(bg=self.colors['bg_dark'])

        tk.Label(win, text="Аналітичні Звіти", font=('Segoe UI', 18, 'bold'),
                 fg=self.colors['text_light'], bg=self.colors['bg_dark']).pack(pady=20)

        reports = [
            ("Ефективність капітанів", self.report_captains_efficiency),
            ("Прибутковість кораблів", self.report_ships_profitability),
            ("Сезонність", self.report_seasonality),
            ("Аналіз ризиків", self.report_risks),
            ("Порівняння регіонів", self.report_regions_comparison)
        ]

        for name, func in reports:
            btn = tk.Button(win, text=name,
                            command=lambda f=func: self.execute_olap(f),
                            bg=self.colors['bg_card'], fg=self.colors['text_light'],
                            font=('Segoe UI', 12), relief='flat',
                            padx=20, pady=15, cursor='hand2')
            btn.pack(fill='x', padx=50, pady=10)
            btn.bind('<Enter>', lambda e, b=btn: b.configure(bg=self.colors['accent_green']))
            btn.bind('<Leave>', lambda e, b=btn: b.configure(bg=self.colors['bg_card']))

    def report_captains_efficiency(self):
        try:
            self.cursor.execute("""
                SELECT p.pirate_name, p.rank, COUNT(fe.expedition_key),
                       CAST(AVG(fe.treasure_value_found)/1000000.0 AS REAL),
                       CAST(AVG(fe.roi_percent) AS REAL)
                FROM dim_pirates p
                JOIN fact_expeditions fe ON p.pirate_key = fe.captain_key
                WHERE p.is_current = 1
                GROUP BY p.pirate_key
                HAVING COUNT(fe.expedition_key) >= 3
                ORDER BY 5 DESC
            """)
            data = self.cursor.fetchall()
        except Exception:
            return [['Помилка'], [('Помилка завантаження',)]]

        headers = ['Капітан', 'Ранг', 'Експедицій', 'Сер. скарб (M)', 'Сер. ROI %']
        rows = [(r[0], r[1], r[2], f"{r[3]:.1f}", f"{r[4]:.1f}") for r in data]
        return [headers, rows]

    def report_ships_profitability(self):
        try:
            self.cursor.execute("""
                SELECT s.ship_name, COUNT(fe.expedition_key),
                       CAST(SUM(fe.treasure_value_found)/1000000.0 AS REAL),
                       CAST(AVG(fe.roi_percent) AS REAL)
                FROM dim_ships s
                JOIN fact_expeditions fe ON s.ship_key = fe.ship_key
                WHERE s.is_current = 1
                GROUP BY s.ship_key
                ORDER BY 3 DESC
            """)
            data = self.cursor.fetchall()
        except Exception:
            return [['Помилка'], [('Помилка завантаження',)]]

        headers = ['Корабель', 'Експедицій', 'Скарби (M)', 'Сер. ROI %']
        rows = [(r[0], r[1], f"{r[2]:.1f}", f"{r[3]:.1f}") for r in data]
        return [headers, rows]

    def report_seasonality(self):
        try:
            self.cursor.execute("""
                SELECT d.quarter_name, COUNT(fe.expedition_key),
                       CAST(AVG(fe.success_rate_percent) AS REAL),
                       CAST(SUM(fe.treasure_value_found)/1000000.0 AS REAL)
                FROM fact_expeditions fe
                JOIN dim_date d ON fe.date_key = d.date_key
                GROUP BY d.quarter
                ORDER BY d.quarter
            """)
            data = self.cursor.fetchall()
        except Exception:
            return [['Помилка'], [('Помилка завантаження',)]]

        headers = ['Квартал', 'Експедицій', 'Сер. успіх %', 'Скарби (M)']
        rows = [(r[0], r[1], f"{r[2]:.1f}", f"{r[3]:.1f}") for r in data]
        return [headers, rows]

    def report_risks(self):
        try:
            self.cursor.execute("""
                SELECT l.location_name, l.region, COUNT(fe.expedition_key),
                       CAST(AVG(fe.success_rate_percent) AS REAL),
                       SUM(CASE WHEN fe.success_rate_percent < 50 THEN 1 ELSE 0 END)
                FROM fact_expeditions fe
                JOIN dim_locations l ON fe.location_key = l.location_key
                GROUP BY l.location_key
                HAVING COUNT(fe.expedition_key) >= 3
                ORDER BY 4 ASC
            """)
            data = self.cursor.fetchall()
        except Exception:
            return [['Помилка'], [('Помилка завантаження',)]]

        headers = ['Локація', 'Регіон', 'Експедицій', 'Сер. успіх %', 'Провалів']
        rows = [(r[0], r[1], r[2], f"{r[3]:.1f}", r[4]) for r in data]
        return [headers, rows]

    def report_regions_comparison(self):
        try:
            self.cursor.execute("""
                SELECT l.region, COUNT(fe.expedition_key),
                       CAST(SUM(fe.treasure_value_found)/1000000.0 AS REAL),
                       CAST(AVG(fe.success_rate_percent) AS REAL)
                FROM fact_expeditions fe
                JOIN dim_locations l ON fe.location_key = l.location_key
                GROUP BY l.region
                ORDER BY 3 DESC
            """)
            data = self.cursor.fetchall()
        except Exception:
            return [['Помилка'], [('Помилка завантаження',)]]

        headers = ['Регіон', 'Експедицій', 'Скарби (M)', 'Сер. успіх %']
        rows = [(r[0], r[1], f"{r[2]:.1f}", f"{r[3]:.1f}") for r in data]
        return [headers, rows]

    # ==========================================================================
    # STATS + REFRESH
    # ==========================================================================

    def get_statistics(self):
        stats = {
            'total_expeditions': 0, 'total_treasure': 0, 'avg_success': 0,
            'active_captains': 0, 'total_pirates': 0, 'total_ships': 0,
            'total_locations': 0, 'new_expeditions': 0
        }

        try:
            self.cursor.execute("SELECT COUNT(*) FROM fact_expeditions")
            stats['total_expeditions'] = (self.cursor.fetchone() or [0])[0]

            self.cursor.execute("SELECT COALESCE(SUM(treasure_value_found), 0) FROM fact_expeditions")
            stats['total_treasure'] = (self.cursor.fetchone() or [0])[0] or 0

            self.cursor.execute("SELECT COALESCE(AVG(success_rate_percent), 0) FROM fact_expeditions")
            stats['avg_success'] = (self.cursor.fetchone() or [0])[0] or 0

            self.cursor.execute("SELECT COUNT(DISTINCT captain_key) FROM fact_expeditions")
            stats['active_captains'] = (self.cursor.fetchone() or [0])[0]

            self.cursor.execute("SELECT COUNT(*) FROM dim_pirates WHERE is_current = 1")
            stats['total_pirates'] = (self.cursor.fetchone() or [0])[0]

            self.cursor.execute("SELECT COUNT(*) FROM dim_ships WHERE is_current = 1")
            stats['total_ships'] = (self.cursor.fetchone() or [0])[0]

            self.cursor.execute("SELECT COUNT(*) FROM dim_locations")
            stats['total_locations'] = (self.cursor.fetchone() or [0])[0]

            current_year = datetime.now().year
            self.cursor.execute("""
                SELECT COUNT(*) FROM fact_expeditions fe
                JOIN dim_date d ON fe.date_key = d.date_key
                WHERE d.year = ?
            """, (current_year,))
            stats['new_expeditions'] = (self.cursor.fetchone() or [0])[0] or 0

        except Exception as e:
            print(f"Помилка отримання статистики: {e}")

        return stats

    def refresh_data(self, show_message=True):
        for widget in self.main_frame.winfo_children():
            widget.destroy()

        self.canvas.yview_moveto(0)

        self.create_header()
        self.create_stats_cards()
        self.create_charts()
        self.create_navigation()

        if show_message:
            messagebox.showinfo("Оновлення", "Дані оновлено!")
    # ==========================================================================
    # TREASURE MAP (інтерактивний scatter + zoom)
    # ==========================================================================

    def show_treasure_map(self):
        win = tk.Toplevel(self.root)
        win.title("Інтерактивна Карта Акваторії")
        win.geometry("1400x900")
        win.configure(bg=self.colors['bg_dark'])

        instruction_frame = tk.Frame(win, bg=self.colors['bg_medium'], pady=5)
        instruction_frame.pack(fill='x')
        tk.Label(instruction_frame,
                 text="Використовуйте інструменти під картою для ZOOM. Клікніть на круг для детальної інфо.",
                 font=('Segoe UI', 10, 'italic'),
                 fg=self.colors['accent_blue'],
                 bg=self.colors['bg_medium']).pack()

        content_frame = tk.Frame(win, bg=self.colors['bg_dark'])
        content_frame.pack(fill='both', expand=True, padx=20, pady=10)

        try:
            self.cursor.execute("""
                SELECT l.region,
                       COUNT(fe.expedition_key) as qty,
                       SUM(fe.treasure_value_found) as total_val,
                       AVG(fe.success_rate_percent) as avg_succ,
                       MAX(fe.treasure_value_found) as max_val
                FROM dim_locations l
                LEFT JOIN fact_expeditions fe ON l.location_key = fe.location_key
                GROUP BY l.region
                HAVING total_val > 0
                ORDER BY total_val DESC
            """)
            data = self.cursor.fetchall()

            if not data:
                messagebox.showinfo("Інфо", "Немає даних для аналізу.")
                win.destroy()
                return

            map_container = tk.Frame(content_frame, bg=self.colors['bg_card'])
            map_container.pack(side='left', fill='both', expand=True)

            fig = Figure(figsize=(10, 7), facecolor=self.colors['bg_card'])
            ax = fig.add_subplot(111)
            ax.set_facecolor('#1e293b')

            regions = [r[0] for r in data]
            counts = [r[1] for r in data]
            values = [r[2] / 1000000 for r in data]
            success = [r[3] for r in data]

            cmap = plt.cm.RdYlGn
            colors = cmap(np.array(success) / 100.0)
            sizes = np.array(counts) * 400 + 600

            scatter = ax.scatter(regions, values, s=sizes, c=colors, alpha=0.8,
                                 edgecolors='white', linewidth=2, zorder=3, picker=True)

            ax.set_ylabel("Золото (Мільйони)", color='white', fontsize=12)
            ax.grid(color='#334155', linestyle=':', alpha=0.6)
            ax.tick_params(colors='white', labelsize=10)

            sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin=0, vmax=100))
            cb = fig.colorbar(sm, ax=ax, label='Безпека (%)')
            cb.ax.yaxis.set_tick_params(color='white', labelcolor='white')

            canvas = FigureCanvasTkAgg(fig, map_container)
            canvas.draw()

            toolbar = NavigationToolbar2Tk(canvas, map_container)
            toolbar.update()

            canvas.get_tk_widget().pack(fill='both', expand=True)

            detail_frame = tk.Frame(win, bg=self.colors['bg_card'], bd=2, relief='sunken', height=120)
            detail_frame.pack(fill='x', padx=20, pady=(0, 20))
            detail_frame.pack_propagate(False)

            info_label = tk.Label(detail_frame, text="Оберіть регіон на карті для перегляду розвідданих...",
                                  font=('Segoe UI', 12),
                                  fg=self.colors['text_gray'],
                                  bg=self.colors['bg_card'])
            info_label.pack(expand=True)

            def on_pick(event):
                ind = event.ind[0]
                reg_name = regions[ind]
                reg_data = data[ind]
                info_text = (
                    f"РЕГІОН: {reg_name}   |    ВСЬОГО: {reg_data[2]/1000000:.2f}M   |   "
                    f"ПОХОДІВ: {reg_data[1]}   |    УСПІХ: {reg_data[3]:.1f}%   |   "
                    f"РЕКОРД: {reg_data[4]/1000000:.2f}M"
                )
                info_label.config(text=info_text, fg='white', font=('Segoe UI', 13, 'bold'))

            fig.canvas.mpl_connect('pick_event', on_pick)

        except Exception as e:
            messagebox.showerror("Помилка інтерактивної карти", f"Критичний збій: {e}")

        # ==========================================================================
    # DICTIONARIES (ВИПРАВЛЕНО: методи НЕ вкладені всередину інших)
    # ==========================================================================

    def show_dictionaries_window(self):
        win = tk.Toplevel(self.root)
        win.title("Керування Довідниками")
        win.geometry("800x700")
        win.configure(bg=self.colors['bg_dark'])

        notebook = ttk.Notebook(win)
        notebook.pack(fill='both', expand=True, padx=20, pady=20)

        add_tab = tk.Frame(notebook, bg=self.colors['bg_dark'])
        delete_tab = tk.Frame(notebook, bg=self.colors['bg_dark'])

        notebook.add(add_tab, text='Додати')
        notebook.add(delete_tab, text='Видалити')

        self._create_add_tab(add_tab)
        self._create_delete_tab(delete_tab)

    def _table_columns(self, table):
        self.cursor.execute(f"PRAGMA table_info({table})")
        return [r[1] for r in self.cursor.fetchall()]

    def _safe_insert(self, table, values_dict):
        """Вставка з урахуванням того, які колонки реально існують."""
        cols = self._table_columns(table)
        insert_cols = [k for k in values_dict.keys() if k in cols]
        if not insert_cols:
            raise ValueError(f"Немає жодної колонки для вставки у {table}")

        placeholders = ", ".join(["?"] * len(insert_cols))
        col_sql = ", ".join(insert_cols)
        params = [values_dict[c] for c in insert_cols]
        self.cursor.execute(f"INSERT INTO {table} ({col_sql}) VALUES ({placeholders})", params)

    def _next_key(self, table, key_col):
        self.cursor.execute(f"SELECT COALESCE(MAX({key_col}), 0) FROM {table}")
        return (self.cursor.fetchone() or [0])[0] + 1

    def _create_add_tab(self, parent):
        tk.Label(parent, text="Додати Нові Дані", font=('Segoe UI', 16, 'bold'),
                 fg=self.colors['text_light'], bg=self.colors['bg_dark']).pack(pady=20)

        # використовуємо *_key (не *_id)
        configs = [
            ("Капітан (Ім'я)", "dim_pirates", "pirate_key", "pirate_name", "rank", "Капітан"),
            ("Корабель (Назва)", "dim_ships", "ship_key", "ship_name", None, None),
            ("Регіон", "dim_regions", "region_key", "region_name", None, None),
            ("Локація (Назва)", "dim_locations", "location_key", "location_name", "region", "Карибське море"),
            ("Тип Скарбу (Назва)", "dim_treasure_types", "treasure_type_key", "type_name", "rarity", "Звичайна")
        ]

        for title, table, key_col, name_col, extra_col, def_val in configs:
            frame = tk.LabelFrame(parent, text=title, bg=self.colors['bg_card'],
                                  fg=self.colors['accent_blue'], padx=10, pady=10)
            frame.pack(fill='x', padx=30, pady=10)

            entry = tk.Entry(frame, font=('Segoe UI', 10), width=30)
            entry.pack(side='left', padx=10, pady=5)

            def make_save(t=table, kc=key_col, nc=name_col, ec=extra_col, dv=def_val, ent=entry):
                val = ent.get().strip()
                if not val:
                    messagebox.showwarning("Увага", "Поле не може бути порожнім!")
                    return
                try:
                    new_id = self._next_key(t, kc)
                    now = datetime.now().strftime("%Y-%m-%d")

                    values = {kc: new_id, nc: val}
                    if ec and dv is not None:
                        values[ec] = dv

                    # якщо є SCD-поля — додамо
                    cols = self._table_columns(t)
                    if 'is_current' in cols:
                        values['is_current'] = 1
                    if 'valid_from' in cols:
                        values['valid_from'] = now
                    if 'valid_to' in cols:
                        values['valid_to'] = None

                    self._safe_insert(t, values)
                    self.conn.commit()
                    messagebox.showinfo("Успіх", f"Додано: {val} (ID: {new_id})")
                    ent.delete(0, 'end')
                    self.refresh_data(show_message=False)

                except Exception as ex:
                    self.conn.rollback()
                    messagebox.showerror("Помилка", f"Не вдалося зберегти: {ex}")

            tk.Button(frame, text="+", command=make_save,
                      bg=self.colors['accent_green'], fg='white',
                      font=('Segoe UI', 10, 'bold'), width=4).pack(side='right', padx=5)

    def _create_delete_tab(self, parent):
        tk.Label(parent, text="Видалити Дані", font=('Segoe UI', 16, 'bold'),
                 fg=self.colors['text_light'], bg=self.colors['bg_dark']).pack(pady=20)

        delete_configs = [
            ("Капітани", "dim_pirates", "pirate_key", "pirate_name", "rank"),
            ("Кораблі", "dim_ships", "ship_key", "ship_name", None),
            ("Регіони", "dim_regions", "region_key", "region_name", None),
            ("Локації", "dim_locations", "location_key", "location_name", "region"),
            ("Типи Скарбів", "dim_treasure_types", "treasure_type_key", "type_name", "rarity")
        ]

        for title, table, pk_col, name_col, extra_col in delete_configs:
            frame = tk.LabelFrame(parent, text=title, bg=self.colors['bg_card'],
                                  fg='#ef4444', padx=10, pady=10)
            frame.pack(fill='x', padx=30, pady=10)

            def open_delete_window(t=table, pk=pk_col, nc=name_col, ec=extra_col, title_text=title):
                self._show_delete_selection_window(t, pk, nc, ec, title_text)

            tk.Button(frame, text=f"Видалити {title}", command=open_delete_window,
                      bg='#ef4444', fg='white', font=('Segoe UI', 10, 'bold'),
                      relief='flat', padx=15, pady=8, cursor='hand2').pack(fill='x', padx=10, pady=5)

    def _show_delete_selection_window(self, table, pk_col, name_col, extra_col, title):
        win = tk.Toplevel(self.root)
        win.title(f"Видалити {title}")
        win.geometry("850x520")
        win.configure(bg=self.colors['bg_dark'])

        tk.Label(win, text=f"Виберіть {title} для видалення",
                 font=('Segoe UI', 14, 'bold'),
                 fg=self.colors['text_light'],
                 bg=self.colors['bg_dark']).pack(pady=20)

        try:
            cols = self._table_columns(table)
            where = ""
            if 'is_current' in cols and table in ("dim_pirates", "dim_ships"):
                where = " WHERE is_current = 1"

            if extra_col:
                self.cursor.execute(f"SELECT {pk_col}, {name_col}, {extra_col} FROM {table}{where}")
                columns = ('ID', name_col.replace('_', ' ').title(), extra_col.replace('_', ' ').title())
            else:
                self.cursor.execute(f"SELECT {pk_col}, {name_col} FROM {table}{where}")
                columns = ('ID', name_col.replace('_', ' ').title())

            data = self.cursor.fetchall()
        except Exception as e:
            messagebox.showerror("Помилка", f"Не вдалося завантажити дані: {e}")
            win.destroy()
            return

        tree_frame = tk.Frame(win, bg=self.colors['bg_card'])
        tree_frame.pack(fill='both', expand=True, padx=20, pady=(0, 20))

        scrollbar = ttk.Scrollbar(tree_frame)
        scrollbar.pack(side='right', fill='y')

        tree = ttk.Treeview(tree_frame, columns=columns, show='headings',
                            style="Custom.Treeview", yscrollcommand=scrollbar.set)
        scrollbar.config(command=tree.yview)

        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=220)

        for r in data:
            tree.insert('', 'end', values=r)

        tree.pack(fill='both', expand=True)

        def delete_selected():
            selected = tree.focus()
            if not selected:
                messagebox.showwarning("Увага", "Виберіть запис для видалення")
                return

            values = tree.item(selected, 'values')
            record_id = values[0]
            record_name = values[1]

            # прості перевірки використання (щоб не ламати факт-таблиці)
            try:
                usage_count = 0
                if table == "dim_pirates":
                    self.cursor.execute("SELECT COUNT(*) FROM fact_expeditions WHERE captain_key = ?", (record_id,))
                    usage_count = (self.cursor.fetchone() or [0])[0]
                elif table == "dim_ships":
                    self.cursor.execute("SELECT COUNT(*) FROM fact_expeditions WHERE ship_key = ?", (record_id,))
                    usage_count = (self.cursor.fetchone() or [0])[0]
                elif table == "dim_locations":
                    self.cursor.execute("SELECT COUNT(*) FROM fact_expeditions WHERE location_key = ?", (record_id,))
                    usage_count = (self.cursor.fetchone() or [0])[0]
                elif table == "dim_treasure_types":
                    self.cursor.execute("SELECT COUNT(*) FROM fact_treasure_finds WHERE treasure_type_key = ?", (record_id,))
                    usage_count = (self.cursor.fetchone() or [0])[0]
            except Exception:
                usage_count = 0

            if usage_count > 0:
                if not messagebox.askyesno(
                    "Підтвердження",
                    f"'{record_name}' використовується ({usage_count}) раз(ів)!\n"
                    f"Видалення може порушити дані.\n\nПродовжити?"
                ):
                    return

            if not messagebox.askyesno("Підтвердження", f"Видалити '{record_name}'?\nЦю дію неможливо скасувати!"):
                return

            try:
                self.cursor.execute(f"DELETE FROM {table} WHERE {pk_col} = ?", (record_id,))
                self.conn.commit()
                messagebox.showinfo("Успіх", f"Видалено: {record_name}")
                tree.delete(selected)
                self.refresh_data(show_message=False)
            except Exception as e:
                self.conn.rollback()
                messagebox.showerror("Помилка", f"Не вдалося видалити: {e}")

        tk.Button(win, text="ВИДАЛИТИ ОБРАНИЙ", command=delete_selected,
                  bg='#ef4444', fg='white', font=('Segoe UI', 12, 'bold'),
                  relief='flat', padx=30, pady=12, cursor='hand2').pack(pady=10)

    # ==========================================================================
    # CLEANUP
    # ==========================================================================

    def __del__(self):
        try:
            if hasattr(self, 'conn'):
                self.conn.close()
        except Exception:
            pass


if __name__ == "__main__":
    root = tk.Tk()
    app = ModernTreasureGUI(root)
    root.mainloop()
