CAMPUS LIBRARY DESK - FLASK PROJECT

FEATURES
- Librarian and student login
- Wrong password message
- Account blocked after 3 incorrect password attempts
- Session-based page protection and logout
- Students can borrow and return books
- Automatic 14-day due date
- Late fine calculated at ₹2 per day when the book is returned
- Librarian can add books, see all loans, and unlock blocked student accounts
- SQLite database is created automatically

1. INSTALL PYTHON
Install Python 3.10 or newer. During installation, select "Add Python to PATH".

2. OPEN THE PROJECT
Extract the ZIP file. Open the extracted campus_library_desk folder in Visual Studio Code.

3. OPEN THE TERMINAL
In VS Code choose Terminal > New Terminal.

4. INSTALL FLASK
Run:
    python -m pip install -r requirements.txt

5. START THE APPLICATION
Run:
    python app.py

6. OPEN IN YOUR BROWSER
Go to:
    http://127.0.0.1:5000

DEMO LOGIN
Librarian:
    Username: librarian
    Password: library123

Student:
    Username: student1
    Password: student123

A second student account is available:
    Username: student2
    Password: student123

IMPORTANT
- The first run creates library.db and inserts sample users and books.
- To test the 3-attempt block, enter the wrong password three times for a demo username.
- Sign in as librarian to unlock the blocked student account from the dashboard.
- Change app.secret_key before deployment and replace demo passwords for real use.
- This is a learning/demo application. Before public deployment, use HTTPS, a strong secret key,
  secure cookie settings, CSRF protection, stronger account administration, and a production WSGI server.
- Loan period and fine amount can be changed near the top of app.py:
      LOAN_DAYS = 14
      FINE_PER_DAY = 2
