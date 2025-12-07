# app.py
import sys
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLineEdit, QTableWidget, QTableWidgetItem,
    QMessageBox, QLabel, QDialog, QFormLayout, QComboBox, QTextEdit, QSpinBox
)
from PyQt5.QtCore import Qt
import database


# ----------------------------------------------------------
# Modern Add/Edit Book Dialog (uses authors table)
# ----------------------------------------------------------
class BookDialog(QDialog):
    def __init__(self, book=None):
        super().__init__()
        self.setWindowTitle("Book Details")
        self.setFixedSize(420, 520)

        layout = QFormLayout()

        self.title_input = QLineEdit()
        self.isbn_input = QLineEdit()
        self.year_input = QLineEdit()
        # Author selector (dropdown)
        self.author_combo = QComboBox()
        self._load_authors_into_combo()

        self.genre_input = QLineEdit()
        self.desc_input = QTextEdit()

        # optional copies inputs (showing them makes UI clearer)
        self.total_copies_input = QSpinBox()
        self.total_copies_input.setMinimum(0)
        self.total_copies_input.setValue(1)
        self.available_copies_input = QSpinBox()
        self.available_copies_input.setMinimum(0)
        self.available_copies_input.setValue(1)

        layout.addRow("Title:", self.title_input)
        layout.addRow("ISBN:", self.isbn_input)
        layout.addRow("Year:", self.year_input)
        layout.addRow("Author:", self.author_combo)
        layout.addRow("Genre:", self.genre_input)
        layout.addRow("Description:", self.desc_input)
        layout.addRow("Total copies:", self.total_copies_input)
        layout.addRow("Available copies:", self.available_copies_input)

        if book:
            # book dict comes from database.get_book_by_id
            self.title_input.setText(book.get("title", ""))
            self.isbn_input.setText(book.get("isbn") or "")
            if book.get("publication_year"):
                self.year_input.setText(str(book.get("publication_year")))
            # select author in combo if author_ids present
            author_ids = book.get("author_ids") or []
            if author_ids and len(author_ids) > 0:
                # author_ids is typically a list/array from DB; take first as primary selection
                try:
                    target_id = int(author_ids[0])
                    index = self._index_for_author_id(target_id)
                    if index >= 0:
                        self.author_combo.setCurrentIndex(index)
                except Exception:
                    pass
            self.genre_input.setText(book.get("genre", "") or "")
            self.desc_input.setText(book.get("description", "") or "")
            if book.get("total_copies") is not None:
                self.total_copies_input.setValue(int(book.get("total_copies")))
            if book.get("available_copies") is not None:
                self.available_copies_input.setValue(int(book.get("available_copies")))

        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self.accept)
        layout.addWidget(save_btn)

        self.setLayout(layout)

    def _load_authors_into_combo(self):
        # load authors from DB and store mapping in combo item data
        self.author_combo.clear()
        authors = database.fetch_all_authors()
        # authors is list of dicts with authorID and fullname
        for a in authors:
            self.author_combo.addItem(a["fullname"], a["authorid"])

    def _index_for_author_id(self, author_id: int) -> int:
        for i in range(self.author_combo.count()):
            data = self.author_combo.itemData(i)
            if data == author_id:
                return i
        return -1

    def get_data(self):
        author_id = self.author_combo.currentData()
        return {
            "title": self.title_input.text().strip(),
            "isbn": self.isbn_input.text().strip() or None,
            "year": int(self.year_input.text().strip()) if self.year_input.text().strip() else None,
            "author_id": int(author_id) if author_id is not None else None,
            "genre": self.genre_input.text().strip() or None,
            "description": self.desc_input.toPlainText().strip() or None,
            "total_copies": int(self.total_copies_input.value()),
            "available_copies": int(self.available_copies_input.value())
        }


# ----------------------------------------------------------
# Main Modern UI
# ----------------------------------------------------------
class LibraryApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("📚 Modern Library System")
        self.resize(950, 620)

        self.setStyleSheet(self.modern_style())

        main_layout = QVBoxLayout()

        # Top Navigation Bar
        nav = QHBoxLayout()
        title_label = QLabel("📚 Library Management")
        title_label.setStyleSheet("font-size: 22px; font-weight: bold;")

        nav.addWidget(title_label)
        nav.addStretch()

        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("Search books...")
        self.search_bar.textChanged.connect(self.search_books)
        self.search_bar.setFixedWidth(300)

        nav.addWidget(self.search_bar)

        main_layout.addLayout(nav)

        # Buttons Row
        btns = QHBoxLayout()
        self.load_btn = QPushButton("Load Books")
        self.add_btn = QPushButton("Add Book")
        self.edit_btn = QPushButton("Edit Book")
        self.delete_btn = QPushButton("Delete Book")

        self.load_btn.clicked.connect(self.load_books)
        self.add_btn.clicked.connect(self.add_book)
        self.edit_btn.clicked.connect(self.edit_book)
        self.delete_btn.clicked.connect(self.delete_book)

        btns.addWidget(self.load_btn)
        btns.addWidget(self.add_btn)
        btns.addWidget(self.edit_btn)
        btns.addWidget(self.delete_btn)
        btns.addStretch()

        main_layout.addLayout(btns)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "ID", "Title", "Authors", "Primary Author", "ISBN", "Year", "Genre", "Description"
        ])
        self.table.doubleClicked.connect(self.edit_book)

        main_layout.addWidget(self.table)
        self.setLayout(main_layout)

        # initial load
        self.load_books()

    # ----------------------------------------------------------
    # Load Books
    # ----------------------------------------------------------
    def load_books(self):
        books = database.fetch_all_books()
        self.table.setRowCount(len(books))

        for row, book in enumerate(books):
            data = [
                book.get("book_id"),
                book.get("title"),
                book.get("authors") or book.get("primary_author") or "",
                book.get("primary_author") or "",
                book.get("isbn") or "",
                book.get("publication_year") or "",
                book.get("genre") or "",
                book.get("description") or ""
            ]

            for col, value in enumerate(data):
                self.table.setItem(row, col, QTableWidgetItem(str(value)))

    # ----------------------------------------------------------
    # Search Books
    # ----------------------------------------------------------
    def search_books(self):
        keyword = self.search_bar.text().strip()
        if keyword == "":
            self.load_books()
            return

        books = database.search_book(keyword)
        self.table.setRowCount(len(books))

        for row, book in enumerate(books):
            data = [
                book.get("book_id"),
                book.get("title"),
                book.get("authors") or "",
                book.get("authors") or "",
                book.get("isbn") or "",
                book.get("publication_year") or ""
            ]
            for col, value in enumerate(data[:self.table.columnCount()]):
                self.table.setItem(row, col, QTableWidgetItem(str(value)))

    # ----------------------------------------------------------
    # Add Book
    # ----------------------------------------------------------
    def add_book(self):
        dialog = BookDialog()
        if dialog.exec_():
            data = dialog.get_data()
            try:
                new_id = database.add_new_book(
                    data["title"],
                    data["author_id"],
                    data["isbn"],
                    data["year"],
                    genre=data.get("genre"),
                    description=data.get("description")
                )
                QMessageBox.information(self, "Success", f"Book added successfully (ID: {new_id})!")
                self.load_books()
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to add book:\n{e}")

    # ----------------------------------------------------------
    # Edit Book
    # ----------------------------------------------------------
    def edit_book(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Select", "Please select a book to edit.")
            return
        try:
            book_id = int(self.table.item(row, 0).text())
        except Exception:
            QMessageBox.warning(self, "Error", "Could not read selected book ID.")
            return

        book = database.get_book_by_id(book_id)
        if not book:
            QMessageBox.warning(self, "Error", "Book not found in database.")
            self.load_books()
            return

        dialog = BookDialog(book)
        if dialog.exec_():
            data = dialog.get_data()
            try:
                database.update_book(
                    book_id,
                    data["title"],
                    data["author_id"],
                    data["isbn"],
                    data["year"],
                    genre=data.get("genre"),
                    description=data.get("description")
                )
                QMessageBox.information(self, "Success", "Book updated successfully!")
                self.load_books()
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to update book:\n{e}")

    # ----------------------------------------------------------
    # Delete Book
    # ----------------------------------------------------------
    def delete_book(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Select", "Please select a book to delete.")
            return

        try:
            book_id = int(self.table.item(row, 0).text())
        except Exception:
            QMessageBox.warning(self, "Error", "Could not read selected book ID.")
            return

        confirm = QMessageBox.question(self, "Confirm", f"Delete book ID {book_id}?", QMessageBox.Yes | QMessageBox.No)
        if confirm == QMessageBox.Yes:
            try:
                database.delete_book(book_id)
                QMessageBox.information(self, "Deleted", "Book removed.")
                self.load_books()
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to delete book:\n{e}")

    # ----------------------------------------------------------
    # Modern Stylesheet
    # ----------------------------------------------------------
    def modern_style(self):
        return """
        QWidget {
            background: #f5f6fa;
            font-family: Segoe UI;
            color: #333;
        }
        QLineEdit {
            background: white;
            padding: 10px;
            border-radius: 15px;
            border: 1px solid #ccc;
        }
        QPushButton {
            padding: 10px 18px;
            border-radius: 20px;
            background: #0078ff;
            color: white;
            font-weight: bold;
        }
        QPushButton:hover {
            background: #3392ff;
        }
        QTableWidget {
            background: white;
            border-radius: 10px;
            padding: 10px;
        }
        """

# ----------------------------------------------------------
# Main
# ----------------------------------------------------------
if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = LibraryApp()
    window.show()
    sys.exit(app.exec_())
