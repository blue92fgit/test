import csv
import sqlite3
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

DB_FILE = "thu_vien.db"


class LibraryDatabase:
    """Lớp xử lý toàn bộ kết nối, quan hệ bảng và truy vấn SQLite."""

    def __init__(self, db_name):
        self.conn = sqlite3.connect(db_name)
        self.cursor = self.conn.cursor()
        
        self.cursor.execute("PRAGMA foreign_keys = ON;")
        self.create_tables()

    def create_tables(self):
        
        self.cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                isbn TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                category TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK(quantity >= 0)
            )
            """
        )
      
        self.cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS borrow_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id INTEGER NOT NULL,
                borrower_name TEXT NOT NULL,
                borrower_code TEXT,
                borrow_date TEXT NOT NULL,
                return_date TEXT,
                status TEXT NOT NULL DEFAULT 'Đang mượn',
                FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
            )
            """
        )
        self.conn.commit()

    def insert_book(self, isbn, title, author, category, quantity):
        self.cursor.execute(
            """
            INSERT INTO books (isbn, title, author, category, quantity)
            VALUES (?, ?, ?, ?, ?)
            """,
            (isbn, title, author, category, quantity),
        )
        self.conn.commit()

    def update_book(self, book_id, isbn, title, author, category, quantity):
        self.cursor.execute(
            """
            UPDATE books
            SET isbn = ?, title = ?, author = ?, category = ?, quantity = ?
            WHERE id = ?
            """,
            (isbn, title, author, category, quantity, book_id),
        )
        self.conn.commit()

    def fetch_books(self, keyword="", category="Tất cả"):
        query = "SELECT id, isbn, title, author, category, quantity FROM books WHERE 1=1"
        params = []

        if keyword:
            query += " AND (isbn LIKE ? OR title LIKE ? OR author LIKE ?)"
            like_kw = f"%{keyword}%"
            params.extend([like_kw, like_kw, like_kw])

        if category != "Tất cả":
            query += " AND category = ?"
            params.append(category)

        query += " ORDER BY id DESC"
        self.cursor.execute(query, params)
        return self.cursor.fetchall()

    def restock_book(self, book_id, delta=1):
        self.cursor.execute(
            "UPDATE books SET quantity = quantity + ? WHERE id = ?",
            (delta, book_id),
        )
        self.conn.commit()

    def has_active_borrows(self, book_id):
        self.cursor.execute(
            "SELECT COUNT(*) FROM borrow_records WHERE book_id = ? AND status = 'Đang mượn'",
            (book_id,),
        )
        return self.cursor.fetchone()[0] > 0

    def delete_book(self, book_id):
        self.cursor.execute("DELETE FROM books WHERE id = ?", (book_id,))
        self.conn.commit()

    def borrow_book(self, book_id, borrower_name, borrower_code):
        """Giao dịch nguyên tử: Giảm tồn kho 1 và ghi phiếu mượn."""
        self.cursor.execute("SELECT quantity FROM books WHERE id = ?", (book_id,))
        row = self.cursor.fetchone()
        if not row or row[0] <= 0:
            return False

        now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
        self.cursor.execute(
            "UPDATE books SET quantity = quantity - 1 WHERE id = ?", (book_id,)
        )
        self.cursor.execute(
            """
            INSERT INTO borrow_records (book_id, borrower_name, borrower_code, borrow_date, status)
            VALUES (?, ?, ?, ?, 'Đang mượn')
            """,
            (book_id, borrower_name, borrower_code, now_str),
        )
        self.conn.commit()
        return True

    def return_book(self, record_id):
        """Giao dịch nguyên tử: Cập nhật ngày trả và cộng lại tồn kho 1."""
        self.cursor.execute(
            "SELECT book_id, status FROM borrow_records WHERE id = ?", (record_id,)
        )
        row = self.cursor.fetchone()
        if not row or row[1] == "Đã trả":
            return False

        book_id = row[0]
        now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
        self.cursor.execute(
            """
            UPDATE borrow_records
            SET status = 'Đã trả', return_date = ?
            WHERE id = ?
            """,
            (now_str, record_id),
        )
        self.cursor.execute(
            "UPDATE books SET quantity = quantity + 1 WHERE id = ?", (book_id,)
        )
        self.conn.commit()
        return True

    def fetch_borrow_records(self, keyword="", status_filter="Tất cả"):
        query = """
            SELECT r.id, b.isbn, b.title, r.borrower_name, r.borrower_code,
                   r.borrow_date, COALESCE(r.return_date, '—'), r.status
            FROM borrow_records r
            JOIN books b ON r.book_id = b.id
            WHERE 1=1
        """
        params = []

        if keyword:
            query += " AND (b.isbn LIKE ? OR b.title LIKE ? OR r.borrower_name LIKE ? OR r.borrower_code LIKE ?)"
            like_kw = f"%{keyword}%"
            params.extend([like_kw, like_kw, like_kw, like_kw])

        if status_filter != "Tất cả":
            query += " AND r.status = ?"
            params.append(status_filter)

        query += " ORDER BY r.id DESC"
        self.cursor.execute(query, params)
        return self.cursor.fetchall()

    def get_stats(self):
        self.cursor.execute("SELECT COUNT(*), COALESCE(SUM(quantity), 0) FROM books")
        total_titles, total_copies = self.cursor.fetchone()
        self.cursor.execute(
            "SELECT COUNT(*) FROM borrow_records WHERE status = 'Đang mượn'"
        )
        active_borrows = self.cursor.fetchone()[0]
        return total_titles, total_copies, active_borrows

    def close(self):
        self.conn.close()


class LibraryApp:
    CATEGORIES = ["Công nghệ", "Toán học", "Kinh tế", "Văn học", "Ngoại ngữ"]

    def __init__(self, root):
        self.root = root
        self.root.title("Hệ Thống Quản Lý Thư Viện Nâng Cao (SQLite + Python)")
        self.root.geometry("940x610")
        self.root.geometry("940x610")
        self.root.resizable(True, True)  
        self.root.minsize(940, 610)  
        
        try:
            self.root.state("zoomed")  
        except tk.TclError:
            self.root.attributes("-zoomed", True)  

        
        self.is_fullscreen = False
        self.root.bind("<F11>", self.toggle_fullscreen)
        self.root.bind("<Escape>", self.exit_fullscreen)
        self.root.configure(bg="#f0f2f5")

        self.db = LibraryDatabase(DB_FILE)
        self.sort_reverse = {}

        self.setup_styles()
        self.create_widgets()
        self.seed_sample_data_if_empty()
        self.refresh_all()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
    def toggle_fullscreen(self, event=None):
        self.is_fullscreen = not self.is_fullscreen
        self.root.attributes("-fullscreen", self.is_fullscreen)

    def exit_fullscreen(self, event=None):
        self.is_fullscreen = False
        self.root.attributes("-fullscreen", False)
    def setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Treeview",
            background="#ffffff",
            foreground="#1f2937",
            rowheight=28,
            fieldbackground="#ffffff",
            font=("Segoe UI", 10),
        )
        style.configure(
            "Treeview.Heading",
            font=("Segoe UI", 10, "bold"),
            background="#1e3a8a",
            foreground="#ffffff",
        )
        style.map("Treeview", background=[("selected", "#2563eb")])

        style.configure("TNotebook", background="#f0f2f5", borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            font=("Segoe UI", 10, "bold"),
            padding=[16, 6],
        )

    def seed_sample_data_if_empty(self):
        total_titles, _, _ = self.db.get_stats()
        if total_titles == 0:
            samples = [
                ("978-604-1", "Cấu trúc Dữ liệu và Giải thuật", "Nguyễn Đức Nghĩa", "Công nghệ", 5),
                ("978-604-2", "Đại số Tuyến tính", "Nguyễn Hữu Việt Hưng", "Toán học", 8),
                ("978-604-3", "Giải tích 1", "Trần Bình", "Toán học", 4),
                ("978-604-4", "Lập trình Python Cơ bản", "Phạm Văn Ất", "Công nghệ", 6),
            ]
            for s in samples:
                self.db.insert_book(*s)

    def create_widgets(self):
        
        header = tk.Frame(self.root, bg="#1e3a8a", height=56)
        header.pack(fill=tk.X)
        tk.Label(
            header,
            text="HỆ THỐNG QUẢN LÝ THƯ VIỆN (SQLITE)",
            font=("Segoe UI", 14, "bold"),
            bg="#1e3a8a",
            fg="#ffffff",
        ).pack(side=tk.LEFT, padx=20, pady=12)

        self.lbl_stats = tk.Label(
            header,
            text="Đầu sách: 0 | Tồn kho: 0 | Đang mượn: 0",
            font=("Segoe UI", 10, "bold"),
            bg="#1e3a8a",
            fg="#dbeafe",
        )
        self.lbl_stats.pack(side=tk.RIGHT, padx=20)

        
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=14, pady=10)

        self.tab_books = tk.Frame(self.notebook, bg="#f0f2f5")
        self.tab_borrows = tk.Frame(self.notebook, bg="#f0f2f5")

        self.notebook.add(self.tab_books, text="  1. Kho Sách & Nhập Xuất  ")
        self.notebook.add(self.tab_borrows, text="  2. Phiếu Mượn & Lịch Sử Trả  ")

        self.build_books_tab()
        self.build_borrows_tab()


    def build_books_tab(self):
        form_frame = tk.LabelFrame(
            self.tab_books,
            text=" Thêm đầu sách mới vào CSDL ",
            font=("Segoe UI", 10, "bold"),
            bg="#ffffff",
            fg="#1e3a8a",
            padx=14,
            pady=10,
        )
        form_frame.pack(fill=tk.X, padx=8, pady=(10, 8))

        tk.Label(form_frame, text="Mã ISBN:", bg="#ffffff", font=("Segoe UI", 9)).grid(
            row=0, column=0, sticky="w"
        )
        self.entry_isbn = tk.Entry(form_frame, width=16, font=("Segoe UI", 10))
        self.entry_isbn.grid(row=0, column=1, padx=(4, 14))

        tk.Label(form_frame, text="Tên sách:", bg="#ffffff", font=("Segoe UI", 9)).grid(
            row=0, column=2, sticky="w"
        )
        self.entry_title = tk.Entry(form_frame, width=32, font=("Segoe UI", 10))
        self.entry_title.grid(row=0, column=3, padx=(4, 14))

        tk.Label(form_frame, text="Tác giả:", bg="#ffffff", font=("Segoe UI", 9)).grid(
            row=0, column=4, sticky="w"
        )
        self.entry_author = tk.Entry(form_frame, width=22, font=("Segoe UI", 10))
        self.entry_author.grid(row=0, column=5, padx=(4, 0))

        tk.Label(form_frame, text="Thể loại:", bg="#ffffff", font=("Segoe UI", 9)).grid(
            row=1, column=0, sticky="w", pady=(10, 0)
        )
        self.cat_var = tk.StringVar(value=self.CATEGORIES[0])
        ttk.Combobox(
            form_frame,
            textvariable=self.cat_var,
            values=self.CATEGORIES,
            state="readonly",
            width=14,
            font=("Segoe UI", 10),
        ).grid(row=1, column=1, padx=(4, 14), pady=(10, 0))

        tk.Label(form_frame, text="Số lượng:", bg="#ffffff", font=("Segoe UI", 9)).grid(
            row=1, column=2, sticky="w", pady=(10, 0)
        )
        self.entry_qty = tk.Entry(form_frame, width=10, font=("Segoe UI", 10))
        self.entry_qty.insert(0, "1")
        self.entry_qty.grid(row=1, column=3, sticky="w", padx=(4, 14), pady=(10, 0))

        tk.Button(
            form_frame,
            text="+ Thêm đầu sách",
            command=self.handle_add_book,
            bg="#16a34a",
            fg="#ffffff",
            font=("Segoe UI", 10, "bold"),
            relief=tk.FLAT,
            cursor="hand2",
            padx=14,
            pady=3,
        ).grid(row=1, column=5, sticky="e", pady=(10, 0))

        search_frame = tk.Frame(self.tab_books, bg="#f0f2f5")
        search_frame.pack(fill=tk.X, padx=8, pady=(2, 6))

        tk.Label(
            search_frame,
            text="Tìm kiếm (ISBN/Tên/Tác giả):",
            bg="#f0f2f5",
            font=("Segoe UI", 9, "bold"),
        ).pack(side=tk.LEFT)

        self.search_book_var = tk.StringVar()
        self.search_book_var.trace_add("write", lambda *args: self.refresh_books_table())
        tk.Entry(
            search_frame, textvariable=self.search_book_var, width=32, font=("Segoe UI", 10)
        ).pack(side=tk.LEFT, padx=(6, 16))

        tk.Label(
            search_frame, text="Lọc thể loại:", bg="#f0f2f5", font=("Segoe UI", 9, "bold")
        ).pack(side=tk.LEFT)

        self.filter_cat_var = tk.StringVar(value="Tất cả")
        filter_combo = ttk.Combobox(
            search_frame,
            textvariable=self.filter_cat_var,
            values=["Tất cả"] + self.CATEGORIES,
            state="readonly",
            width=14,
            font=("Segoe UI", 10),
        )
        filter_combo.pack(side=tk.LEFT, padx=6)
        filter_combo.bind("<<ComboboxSelected>>", lambda e: self.refresh_books_table())

        tk.Label(
            search_frame,
            text="(Mẹo: Nhấp đúp dòng để Sửa | Bấm tiêu đề cột để Sắp xếp)",
            bg="#f0f2f5",
            fg="#4b5563",
            font=("Segoe UI", 8, "italic"),
        ).pack(side=tk.RIGHT)

        table_frame = tk.Frame(self.tab_books, bg="#f0f2f5")
        table_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        cols = ("id", "isbn", "title", "author", "category", "quantity", "status")
        self.tree_books = ttk.Treeview(
            table_frame, columns=cols, show="headings", selectmode="browse"
        )

        headers = {
            "id": ("ID", 45, "center", True),
            "isbn": ("Mã ISBN", 110, "center", False),
            "title": ("Tên sách", 280, "w", False),
            "author": ("Tác giả", 170, "w", False),
            "category": ("Thể loại", 105, "center", False),
            "quantity": ("Tồn kho", 70, "center", True),
            "status": ("Trạng thái", 95, "center", False),
        }
        for col, (text, width, anchor, is_num) in headers.items():
            self.tree_books.heading(
                col,
                text=text,
                command=lambda c=col, n=is_num: self.sort_treeview(self.tree_books, c, n),
            )
            self.tree_books.column(col, width=width, anchor=anchor)

        self.tree_books.tag_configure("out_of_stock", background="#fee2e2", foreground="#991b1b")

        scrollbar = ttk.Scrollbar(
            table_frame, orient=tk.VERTICAL, command=self.tree_books.yview
        )
        self.tree_books.configure(yscroll=scrollbar.set)
        self.tree_books.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree_books.bind("<Double-1>", lambda e: self.open_edit_book_dialog())

        action_frame = tk.Frame(self.tab_books, bg="#f0f2f5")
        action_frame.pack(fill=tk.X, padx=8, pady=(6, 10))

        tk.Button(
            action_frame,
            text="Cho mượn sách...",
            command=self.open_borrow_dialog,
            bg="#d97706",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            cursor="hand2",
            padx=12,
            pady=5,
        ).pack(side=tk.LEFT)

        tk.Button(
            action_frame,
            text="Nhập thêm (+1)",
            command=self.handle_restock,
            bg="#2563eb",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            cursor="hand2",
            padx=12,
            pady=5,
        ).pack(side=tk.LEFT, padx=8)

        tk.Button(
            action_frame,
            text="Sửa thông tin",
            command=self.open_edit_book_dialog,
            bg="#4f46e5",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            cursor="hand2",
            padx=12,
            pady=5,
        ).pack(side=tk.LEFT)

        tk.Button(
            action_frame,
            text="Xóa đầu sách",
            command=self.handle_delete_book,
            bg="#dc2626",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            cursor="hand2",
            padx=12,
            pady=5,
        ).pack(side=tk.RIGHT)

        tk.Button(
            action_frame,
            text="Xuất Excel (CSV)",
            command=self.export_books_csv,
            bg="#0d9488",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            cursor="hand2",
            padx=12,
            pady=5,
        ).pack(side=tk.RIGHT, padx=8)


    def build_borrows_tab(self):
        top_bar = tk.Frame(self.tab_borrows, bg="#f0f2f5")
        top_bar.pack(fill=tk.X, padx=8, pady=(12, 8))

        tk.Label(
            top_bar,
            text="Tìm (Người mượn / Mã SV / Tên sách):",
            bg="#f0f2f5",
            font=("Segoe UI", 9, "bold"),
        ).pack(side=tk.LEFT)

        self.search_borrow_var = tk.StringVar()
        self.search_borrow_var.trace_add(
            "write", lambda *args: self.refresh_borrows_table()
        )
        tk.Entry(
            top_bar, textvariable=self.search_borrow_var, width=32, font=("Segoe UI", 10)
        ).pack(side=tk.LEFT, padx=(6, 16))

        tk.Label(
            top_bar, text="Trạng thái:", bg="#f0f2f5", font=("Segoe UI", 9, "bold")
        ).pack(side=tk.LEFT)

        self.filter_status_var = tk.StringVar(value="Tất cả")
        status_combo = ttk.Combobox(
            top_bar,
            textvariable=self.filter_status_var,
            values=["Tất cả", "Đang mượn", "Đã trả"],
            state="readonly",
            width=14,
            font=("Segoe UI", 10),
        )
        status_combo.pack(side=tk.LEFT, padx=6)
        status_combo.bind("<<ComboboxSelected>>", lambda e: self.refresh_borrows_table())

        # Bảng phiếu mượn
        table_frame = tk.Frame(self.tab_borrows, bg="#f0f2f5")
        table_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        cols = (
            "rec_id",
            "isbn",
            "title",
            "borrower",
            "code",
            "borrow_date",
            "return_date",
            "status",
        )
        self.tree_borrows = ttk.Treeview(
            table_frame, columns=cols, show="headings", selectmode="browse"
        )

        headers = {
            "rec_id": ("Mã phiếu", 65, "center", True),
            "isbn": ("ISBN", 90, "center", False),
            "title": ("Tên sách", 210, "w", False),
            "borrower": ("Người mượn", 145, "w", False),
            "code": ("Mã SV / SĐT", 95, "center", False),
            "borrow_date": ("Ngày mượn", 110, "center", False),
            "return_date": ("Ngày trả", 110, "center", False),
            "status": ("Trạng thái", 80, "center", False),
        }
        for col, (text, width, anchor, is_num) in headers.items():
            self.tree_borrows.heading(
                col,
                text=text,
                command=lambda c=col, n=is_num: self.sort_treeview(self.tree_borrows, c, n),
            )
            self.tree_borrows.column(col, width=width, anchor=anchor)

        self.tree_borrows.tag_configure("borrowing", background="#fef3c7", foreground="#92400e")
        self.tree_borrows.tag_configure("returned", background="#dcfce7", foreground="#166534")

        scrollbar = ttk.Scrollbar(
            table_frame, orient=tk.VERTICAL, command=self.tree_borrows.yview
        )
        self.tree_borrows.configure(yscroll=scrollbar.set)
        self.tree_borrows.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        bottom_bar = tk.Frame(self.tab_borrows, bg="#f0f2f5")
        bottom_bar.pack(fill=tk.X, padx=8, pady=(6, 10))

        tk.Button(
            bottom_bar,
            text="Xác nhận Trả sách (+1 tồn kho)",
            command=self.handle_return_book,
            bg="#16a34a",
            fg="#ffffff",
            font=("Segoe UI", 10, "bold"),
            relief=tk.FLAT,
            cursor="hand2",
            padx=14,
            pady=5,
        ).pack(side=tk.LEFT)

    def center_popup(self, popup, w, h):
        x = self.root.winfo_x() + (self.root.winfo_width() - w) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - h) // 2
        popup.geometry(f"{w}x{h}+{x}+{y}")

    def open_borrow_dialog(self):
        selected = self.tree_books.selection()
        if not selected:
            messagebox.showinfo("Chưa chọn sách", "Vui lòng chọn một cuốn sách trong bảng trước.")
            return

        values = self.tree_books.item(selected[0])["values"]
        book_id, isbn, title, _, _, qty, _ = values
        if int(qty) <= 0:
            messagebox.showwarning("Hết sách", f"Sách '{title}' đã hết trong kho, không thể cho mượn!")
            return

        popup = tk.Toplevel(self.root)
        popup.title("Tạo Phiếu Mượn Sách")
        popup.resizable(False, False)
        popup.configure(bg="#ffffff")
        popup.transient(self.root)
        popup.grab_set()
        self.center_popup(popup, 400, 230)

        tk.Label(
            popup,
            text=f"Mượn sách: {title}",
            font=("Segoe UI", 10, "bold"),
            bg="#ffffff",
            fg="#1e3a8a",
            wraplength=360,
        ).pack(pady=(14, 10), padx=16)

        form = tk.Frame(popup, bg="#ffffff")
        form.pack(padx=20, fill=tk.X)

        tk.Label(form, text="Họ tên người mượn (*):", bg="#ffffff", font=("Segoe UI", 9)).grid(
            row=0, column=0, sticky="w", pady=6
        )
        entry_name = tk.Entry(form, width=26, font=("Segoe UI", 10))
        entry_name.grid(row=0, column=1, padx=(8, 0), pady=6)
        entry_name.focus()

        tk.Label(form, text="Mã SV / SĐT:", bg="#ffffff", font=("Segoe UI", 9)).grid(
            row=1, column=0, sticky="w", pady=6
        )
        entry_code = tk.Entry(form, width=26, font=("Segoe UI", 10))
        entry_code.grid(row=1, column=1, padx=(8, 0), pady=6)

        def confirm_borrow():
            name = entry_name.get().strip()
            code = entry_code.get().strip() or "N/A"
            if not name:
                messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập họ tên người mượn.", parent=popup)
                return
            if self.db.borrow_book(book_id, name, code):
                popup.destroy()
                self.refresh_all()
                messagebox.showinfo("Thành công", f"Đã lập phiếu mượn sách '{title}' cho {name}.")

        btn_frame = tk.Frame(popup, bg="#ffffff")
        btn_frame.pack(pady=16)
        tk.Button(
            btn_frame,
            text="Xác nhận cho mượn",
            command=confirm_borrow,
            bg="#d97706",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            padx=14,
            pady=5,
        ).pack(side=tk.LEFT, padx=6)
        tk.Button(
            btn_frame,
            text="Hủy",
            command=popup.destroy,
            bg="#6b7280",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            padx=14,
            pady=5,
        ).pack(side=tk.LEFT, padx=6)

    def open_edit_book_dialog(self):
        selected = self.tree_books.selection()
        if not selected:
            messagebox.showinfo("Chưa chọn sách", "Hãy chọn một đầu sách cần sửa thông tin.")
            return

        book_id, isbn, title, author, category, qty, _ = self.tree_books.item(selected[0])["values"]

        popup = tk.Toplevel(self.root)
        popup.title(f"Sửa Thông Tin Sách (ID: {book_id})")
        popup.resizable(False, False)
        popup.configure(bg="#ffffff")
        popup.transient(self.root)
        popup.grab_set()
        self.center_popup(popup, 420, 290)

        form = tk.Frame(popup, bg="#ffffff")
        form.pack(padx=20, pady=16, fill=tk.X)

        fields = [
            ("Mã ISBN:", str(isbn)),
            ("Tên sách:", str(title)),
            ("Tác giả:", str(author)),
        ]
        entries = {}
        for idx, (label, val) in enumerate(fields):
            tk.Label(form, text=label, bg="#ffffff", font=("Segoe UI", 9)).grid(
                row=idx, column=0, sticky="w", pady=6
            )
            ent = tk.Entry(form, width=30, font=("Segoe UI", 10))
            ent.insert(0, val)
            ent.grid(row=idx, column=1, padx=(10, 0), pady=6)
            entries[label] = ent

        tk.Label(form, text="Thể loại:", bg="#ffffff", font=("Segoe UI", 9)).grid(
            row=3, column=0, sticky="w", pady=6
        )
        edit_cat_var = tk.StringVar(value=category)
        ttk.Combobox(
            form,
            textvariable=edit_cat_var,
            values=self.CATEGORIES,
            state="readonly",
            width=28,
            font=("Segoe UI", 10),
        ).grid(row=3, column=1, padx=(10, 0), pady=6)

        tk.Label(form, text="Số lượng tồn:", bg="#ffffff", font=("Segoe UI", 9)).grid(
            row=4, column=0, sticky="w", pady=6
        )
        ent_qty = tk.Entry(form, width=14, font=("Segoe UI", 10))
        ent_qty.insert(0, str(qty))
        ent_qty.grid(row=4, column=1, sticky="w", padx=(10, 0), pady=6)

        def save_changes():
            new_isbn = entries["Mã ISBN:"].get().strip()
            new_title = entries["Tên sách:"].get().strip()
            new_author = entries["Tác giả:"].get().strip()
            new_cat = edit_cat_var.get()
            new_qty = ent_qty.get().strip()

            if not new_isbn or not new_title or not new_author:
                messagebox.showwarning("Thiếu thông tin", "Không được để trống ISBN, Tên sách hoặc Tác giả.", parent=popup)
                return
            if not new_qty.isdigit() or int(new_qty) < 0:
                messagebox.showwarning("Sai định dạng", "Số lượng phải là số nguyên >= 0.", parent=popup)
                return

            try:
                self.db.update_book(
                    book_id, new_isbn, new_title, new_author, new_cat, int(new_qty)
                )
                popup.destroy()
                self.refresh_all()
            except sqlite3.IntegrityError:
                messagebox.showerror("Trùng ISBN", f"Mã ISBN '{new_isbn}' đã thuộc về một sách khác!", parent=popup)

        btn_frame = tk.Frame(popup, bg="#ffffff")
        btn_frame.pack(pady=8)
        tk.Button(
            btn_frame,
            text="Lưu thay đổi",
            command=save_changes,
            bg="#4f46e5",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            padx=14,
            pady=5,
        ).pack(side=tk.LEFT, padx=6)
        tk.Button(
            btn_frame,
            text="Hủy",
            command=popup.destroy,
            bg="#6b7280",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            padx=14,
            pady=5,
        ).pack(side=tk.LEFT, padx=6)


    def handle_add_book(self):
        isbn = self.entry_isbn.get().strip()
        title = self.entry_title.get().strip()
        author = self.entry_author.get().strip()
        category = self.cat_var.get()
        qty_str = self.entry_qty.get().strip()

        if not isbn or not title or not author:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập đầy đủ ISBN, Tên sách và Tác giả.")
            return
        if not qty_str.isdigit() or int(qty_str) < 0:
            messagebox.showwarning("Sai định dạng", "Số lượng phải là số nguyên không âm.")
            return

        try:
            self.db.insert_book(isbn, title, author, category, int(qty_str))
            self.entry_isbn.delete(0, tk.END)
            self.entry_title.delete(0, tk.END)
            self.entry_author.delete(0, tk.END)
            self.entry_qty.delete(0, tk.END)
            self.entry_qty.insert(0, "1")
            self.refresh_all()
        except sqlite3.IntegrityError:
            messagebox.showerror("Trùng khóa UNIQUE", f"Mã ISBN '{isbn}' đã tồn tại trong CSDL!")

    def handle_restock(self):
        selected = self.tree_books.selection()
        if not selected:
            messagebox.showinfo("Chưa chọn sách", "Hãy chọn một đầu sách để nhập thêm.")
            return
        book_id = self.tree_books.item(selected[0])["values"][0]
        self.db.restock_book(book_id, 1)
        self.refresh_all()

    def handle_delete_book(self):
        selected = self.tree_books.selection()
        if not selected:
            messagebox.showinfo("Chưa chọn sách", "Hãy chọn đầu sách cần xóa.")
            return

        book_id, _, title, _, _, _, _ = self.tree_books.item(selected[0])["values"]
        if self.db.has_active_borrows(book_id):
            messagebox.showerror(
                "Không thể xóa",
                f"Sách '{title}' đang có người mượn chưa trả. Hãy xác nhận trả sách trước khi xóa!",
            )
            return

        if messagebox.askyesno("Xác nhận xóa", f"Xóa vĩnh viễn sách '{title}' và toàn bộ lịch sử liên quan?"):
            self.db.delete_book(book_id)
            self.refresh_all()

    def handle_return_book(self):
        selected = self.tree_borrows.selection()
        if not selected:
            messagebox.showinfo("Chưa chọn phiếu", "Vui lòng chọn một phiếu mượn trong bảng.")
            return

        values = self.tree_borrows.item(selected[0])["values"]
        rec_id, _, title, borrower, _, _, _, status = values
        if status == "Đã trả":
            messagebox.showinfo("Thông báo", "Phiếu mượn này đã được trả trước đó.")
            return

        if messagebox.askyesno("Xác nhận trả sách", f"Xác nhận '{borrower}' đã trả sách '{title}'?"):
            self.db.return_book(rec_id)
            self.refresh_all()

    def export_books_csv(self):
        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files (Excel)", "*.csv")],
            initialfile=f"bao_cao_kho_sach_{datetime.now().strftime('%Y%m%d')}.csv",
            title="Lưu báo cáo kho sách",
        )
        if not file_path:
            return

        rows = self.db.fetch_books(
            keyword=self.search_book_var.get().strip(),
            category=self.filter_cat_var.get(),
        )
        # Dùng utf-8-sig để Excel hiển thị chuẩn tiếng Việt có dấu
        with open(file_path, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["ID", "Mã ISBN", "Tên sách", "Tác giả", "Thể loại", "Tồn kho", "Trạng thái"])
            for r in rows:
                status = "Sẵn sàng" if r[5] > 0 else "Hết sách"
                writer.writerow([r[0], r[1], r[2], r[3], r[4], r[5], status])

        messagebox.showinfo("Xuất thành công", f"Đã xuất {len(rows)} đầu sách ra file:\n{file_path}")

    def sort_treeview(self, tree, col, is_numeric):
        data = [(tree.set(child, col), child) for child in tree.get_children("")]
        reverse = self.sort_reverse.get((tree, col), False)

        if is_numeric:
            data.sort(key=lambda t: int(t[0]), reverse=reverse)
        else:
            data.sort(key=lambda t: str(t[0]).lower(), reverse=reverse)

        for idx, (_, child) in enumerate(data):
            tree.move(child, "", idx)

        self.sort_reverse[(tree, col)] = not reverse

    def refresh_books_table(self):
        for row in self.tree_books.get_children():
            self.tree_books.delete(row)

        rows = self.db.fetch_books(
            keyword=self.search_book_var.get().strip(),
            category=self.filter_cat_var.get(),
        )
        for row in rows:
            book_id, isbn, title, author, category, qty = row
            status = "Sẵn sàng" if qty > 0 else "Hết sách"
            tag = ("out_of_stock",) if qty == 0 else ()
            self.tree_books.insert(
                "", tk.END, values=(book_id, isbn, title, author, category, qty, status), tags=tag
            )

    def refresh_borrows_table(self):
        for row in self.tree_borrows.get_children():
            self.tree_borrows.delete(row)

        rows = self.db.fetch_borrow_records(
            keyword=self.search_borrow_var.get().strip(),
            status_filter=self.filter_status_var.get(),
        )
        for row in rows:
            tag = ("borrowing",) if row[7] == "Đang mượn" else ("returned",)
            self.tree_borrows.insert("", tk.END, values=row, tags=tag)

    def refresh_all(self):
        self.refresh_books_table()
        self.refresh_borrows_table()
        total_titles, total_copies, active_borrows = self.db.get_stats()
        self.lbl_stats.config(
            text=f"Đầu sách: {total_titles} | Tồn kho: {total_copies} | Đang mượn: {active_borrows}"
        )

    def on_close(self):
        self.db.close()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = LibraryApp(root)
    root.mainloop()