import sqlite3
from werkzeug.security import generate_password_hash

DB_PATH = 'library.db'

def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=20)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()

    # 建表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            real_name TEXT NOT NULL,
            id_card TEXT UNIQUE NOT NULL,
            phone TEXT UNIQUE NOT NULL,
            email TEXT,
            role TEXT DEFAULT 'reader',
            points INTEGER DEFAULT 0,
            deleted INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS points_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            change INTEGER NOT NULL,
            reason TEXT,
            related_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            publisher TEXT,
            isbn TEXT UNIQUE,
            cover TEXT,
            category_id INTEGER,
            quantity INTEGER DEFAULT 1,
            borrowed INTEGER DEFAULT 0,
            borrow_count INTEGER DEFAULT 0,
            deleted INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (category_id) REFERENCES categories(id)
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS borrow_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            book_id INTEGER NOT NULL,
            borrow_date DATE NOT NULL,
            due_date DATE NOT NULL,
            return_date DATE,
            renew_count INTEGER DEFAULT 0,
            fine REAL DEFAULT 0,
            status TEXT DEFAULT 'borrowed',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (book_id) REFERENCES books(id)
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reservations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            book_id INTEGER NOT NULL,
            reservation_date DATE NOT NULL,
            status TEXT DEFAULT 'waiting',
            notified INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (book_id) REFERENCES books(id)
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS system_config (
            key TEXT PRIMARY KEY,
            value TEXT,
            description TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_id INTEGER,
            action TEXT,
            target_type TEXT,
            target_id INTEGER,
            details TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS login_fails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            ip TEXT,
            fail_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 默认分类
    default_cats = [
        ('文学小说', '各类文学作品和小说'),
        ('科学技术', '自然科学和技术类书籍'),
        ('历史地理', '历史、地理类书籍'),
        ('艺术设计', '艺术、设计类书籍'),
        ('经济管理', '经济、管理类书籍'),
        ('教育考试', '教育、考试类书籍')
    ]
    for name, desc in default_cats:
        cursor.execute('INSERT OR IGNORE INTO categories (name, description) VALUES (?, ?)', (name, desc))

    # 示例图书
    sample_books = [
        ('红楼梦', '曹雪芹', '人民文学出版社', '9787020002207', 1, 3),
        ('三体', '刘慈欣', '重庆出版社', '9787536692930', 2, 2),
        ('中国通史', '吕思勉', '中华书局', '9787101116890', 3, 1),
        ('设计心理学', '唐纳德·诺曼', '中信出版社', '9787508654577', 4, 2),
        ('从0到1', '彼得·蒂尔', '中信出版社', '9787508641874', 5, 1),
        ('Python编程', 'Eric Matthes', '人民邮电出版社', '9787115428028', 2, 3)
    ]
    for title, author, pub, isbn, cat_id, qty in sample_books:
        cursor.execute('SELECT id FROM books WHERE isbn = ?', (isbn,))
        if not cursor.fetchone():
            cursor.execute('''
                INSERT INTO books (title, author, publisher, isbn, category_id, quantity, borrowed)
                VALUES (?, ?, ?, ?, ?, ?, 0)
            ''', (title, author, pub, isbn, cat_id, qty))

    # 系统配置
    configs = [
        ('max_borrow_per_user', '4', '最大借阅数量'),
        ('loan_days', '30', '借阅天数'),
        ('renew_days', '15', '续借增加天数'),
        ('renew_times', '1', '最大续借次数'),
        ('fine_per_day', '0.1', '逾期罚款（元/天）'),
        ('points_per_borrow', '1', '每次借阅获得积分'),
        ('points_overdue_penalty', '-2', '逾期扣分'),
        ('enable_mail', '0', '是否启用邮件通知'),
        ('reminder_days', '3', '提前几天发送到期提醒')
    ]
    for k, v, d in configs:
        cursor.execute('INSERT OR IGNORE INTO system_config (key, value, description) VALUES (?, ?, ?)', (k, v, d))

    # 管理员
    admin_pw = generate_password_hash('admin123')
    cursor.execute('''
        INSERT OR IGNORE INTO users (username, password, real_name, id_card, phone, role)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', ('admin', admin_pw, '系统管理员', '11010119900307663X', '13800000000', 'admin'))

    # 测试读者
    test_pw = generate_password_hash('123456')
    cursor.execute('''
        INSERT OR IGNORE INTO users (username, password, real_name, id_card, phone, role)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', ('test', test_pw, '测试读者', '11010119900307663X', '13912345678', 'reader'))

    conn.commit()
    conn.close()
    print("数据库初始化完成！")