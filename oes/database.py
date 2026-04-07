
import mysql.connector
from mysql.connector import errorcode
import os
import psycopg2
from urllib.parse import urlparse

class Config:
    # Local MySQL Configuration
    MYSQL_HOST = os.getenv('MYSQL_HOST', 'localhost')
    MYSQL_USER = os.getenv('MYSQL_USER', 'root')
    MYSQL_PASSWORD = os.getenv('MYSQL_PASSWORD', 'Nitin@123')
    MYSQL_DB = os.getenv('MYSQL_DB', 'oes_db')
    
    # PostgreSQL Configuration (for Render)
    DATABASE_URL = os.getenv('DATABASE_URL') # Render provides this
    
    SECRET_KEY = os.getenv('SECRET_KEY', 'super_secret_key_for_oes')
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', 'AIzaSyCsS6loJyhVfVrZDLdRrqToqXRr4OpPZtU')
    GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-flash-latest')

def get_db_connection():
    if Config.DATABASE_URL: # Use PostgreSQL for Render deployment
        url = urlparse(Config.DATABASE_URL)
        conn = psycopg2.connect(
            database=url.path[1:],
            user=url.username,
            password=url.password,
            host=url.hostname,
            port=url.port
        )
        return conn
    else: # Use MySQL for local development
        try:
            conn = mysql.connector.connect(
                host=Config.MYSQL_HOST,
                user=Config.MYSQL_USER,
                password=Config.MYSQL_PASSWORD,
                database=Config.MYSQL_DB
            )
            return conn
        except mysql.connector.Error as err:
            if err.errno == errorcode.ER_BAD_DB_ERROR:
                create_database()
                return get_db_connection()
            else:
                print(f"Error: {err}")
                return None

def create_database():
    if Config.DATABASE_URL: # For PostgreSQL, tables are initialized directly
        print("Using PostgreSQL, database creation handled by Render.")
        initialize_tables()
    else: # For MySQL, create database if not exists
        try:
            conn = mysql.connector.connect(
                host=Config.MYSQL_HOST,
                user=Config.MYSQL_USER,
                password=Config.MYSQL_PASSWORD
            )
            cursor = conn.cursor()
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {Config.MYSQL_DB}")
            conn.commit()
            cursor.close()
            conn.close()
            print(f"Database {Config.MYSQL_DB} created successfully.")
            initialize_tables()
        except mysql.connector.Error as err:
            print(f"Failed creating database: {err}")

def initialize_tables():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if Config.DATABASE_URL: # PostgreSQL table definitions
        tables = {
            'batches': """
                CREATE TABLE IF NOT EXISTS batches (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(50) UNIQUE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """,
            'users': """
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    email VARCHAR(100) UNIQUE,
                    roll_number VARCHAR(20) UNIQUE,
                    batch_id INT,
                    password VARCHAR(255) NOT NULL,
                    role VARCHAR(10) NOT NULL,
                    ip_address VARCHAR(45),
                    last_login TIMESTAMP NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (batch_id) REFERENCES batches(id) ON DELETE SET NULL
                )
            """,
            'tests': """
                CREATE TABLE IF NOT EXISTS tests (
                    id SERIAL PRIMARY KEY,
                    title VARCHAR(100) NOT NULL,
                    description TEXT,
                    start_time TIMESTAMP NOT NULL,
                    end_time TIMESTAMP NOT NULL,
                    duration INT DEFAULT 60,
                    result_behavior VARCHAR(10) DEFAULT 'instant',
                    is_results_released BOOLEAN DEFAULT FALSE,
                    created_by INT,
                    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE CASCADE
                )
            """,
            'questions': """
                CREATE TABLE IF NOT EXISTS questions (
                    id SERIAL PRIMARY KEY,
                    test_id INT,
                    question_text TEXT NOT NULL,
                    question_type VARCHAR(20) NOT NULL,
                    options TEXT,
                    correct_answer TEXT,
                    points INT DEFAULT 1,
                    FOREIGN KEY (test_id) REFERENCES tests(id) ON DELETE CASCADE
                )
            """,
            'submissions': """
                CREATE TABLE IF NOT EXISTS submissions (
                    id SERIAL PRIMARY KEY,
                    test_id INT,
                    student_id INT,
                    start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    end_time TIMESTAMP NULL,
                    score FLOAT DEFAULT 0,
                    ai_feedback TEXT,
                    status VARCHAR(20) DEFAULT 'in_progress',
                    tab_switches INT DEFAULT 0,
                    fullscreen_exits INT DEFAULT 0,
                    ip_address VARCHAR(45),
                    proctoring_log TEXT,
                    FOREIGN KEY (test_id) REFERENCES tests(id) ON DELETE CASCADE,
                    FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE
                )
            """,
            'student_answers': """
                CREATE TABLE IF NOT EXISTS student_answers (
                    id SERIAL PRIMARY KEY,
                    submission_id INT,
                    question_id INT,
                    answer_text TEXT,
                    is_correct BOOLEAN,
                    points_earned FLOAT,
                    FOREIGN KEY (submission_id) REFERENCES submissions(id) ON DELETE CASCADE,
                    FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
                )
            """
        }
    else: # MySQL table definitions
        tables = {
            'batches': """
                CREATE TABLE IF NOT EXISTS batches (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(50) UNIQUE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """,
            'users': """
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    email VARCHAR(100) UNIQUE,
                    roll_number VARCHAR(20) UNIQUE,
                    batch_id INT,
                    password VARCHAR(255) NOT NULL,
                    role ENUM('admin', 'student') NOT NULL,
                    ip_address VARCHAR(45),
                    last_login TIMESTAMP NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (batch_id) REFERENCES batches(id) ON DELETE SET NULL
                )
            """,
            'tests': """
                CREATE TABLE IF NOT EXISTS tests (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    title VARCHAR(100) NOT NULL,
                    description TEXT,
                    start_time DATETIME NOT NULL,
                    end_time DATETIME NOT NULL,
                    duration INT DEFAULT 60,
                    result_behavior ENUM('instant', 'manual') DEFAULT 'instant',
                    is_results_released BOOLEAN DEFAULT FALSE,
                    created_by INT,
                    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE CASCADE
                )
            """,
            'questions': """
                CREATE TABLE IF NOT EXISTS questions (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    test_id INT,
                    question_text TEXT NOT NULL,
                    question_type ENUM('MCQ', 'FIB', 'TF', 'Descriptive') NOT NULL,
                    options JSON,
                    correct_answer TEXT,
                    points INT DEFAULT 1,
                    FOREIGN KEY (test_id) REFERENCES tests(id) ON DELETE CASCADE
                )
            """,
            'submissions': """
                CREATE TABLE IF NOT EXISTS submissions (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    test_id INT,
                    student_id INT,
                    start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    end_time TIMESTAMP NULL,
                    score FLOAT DEFAULT 0,
                    ai_feedback TEXT,
                    status ENUM('in_progress', 'completed') DEFAULT 'in_progress',
                    tab_switches INT DEFAULT 0,
                    fullscreen_exits INT DEFAULT 0,
                    ip_address VARCHAR(45),
                    proctoring_log JSON,
                    FOREIGN KEY (test_id) REFERENCES tests(id) ON DELETE CASCADE,
                    FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE
                )
            """,
            'student_answers': """
                CREATE TABLE IF NOT EXISTS student_answers (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    submission_id INT,
                    question_id INT,
                    answer_text TEXT,
                    is_correct BOOLEAN,
                    points_earned FLOAT,
                    FOREIGN KEY (submission_id) REFERENCES submissions(id) ON DELETE CASCADE,
                    FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
                )
            """
        }
    
    for name, query in tables.items():
        try:
            cursor.execute(query)
            print(f"Table {name} checked/initialized.")
        except (mysql.connector.Error, psycopg2.Error) as err:
            print(f"Error creating table {name}: {err}")
            
    # Add missing columns if they don't exist (Handling schema updates)
    # Note: Alterations for PostgreSQL need to be carefully handled for ENUM and JSON types
    if not Config.DATABASE_URL: # Only apply MySQL specific alterations
        alterations = [
            ("users", "email", "ALTER TABLE users ADD COLUMN email VARCHAR(100) UNIQUE"),
            ("users", "roll_number", "ALTER TABLE users ADD COLUMN roll_number VARCHAR(20) UNIQUE"),
            ("users", "batch_id", "ALTER TABLE users ADD COLUMN batch_id INT, ADD FOREIGN KEY (batch_id) REFERENCES batches(id) ON DELETE SET NULL"),
            ("users", "ip_address", "ALTER TABLE users ADD COLUMN ip_address VARCHAR(45)"),
            ("users", "last_login", "ALTER TABLE users ADD COLUMN last_login TIMESTAMP NULL"),
            ("tests", "duration", "ALTER TABLE tests ADD COLUMN duration INT DEFAULT 60"),
            ("tests", "is_results_released", "ALTER TABLE tests ADD COLUMN is_results_released BOOLEAN DEFAULT FALSE"),
            ("submissions", "tab_switches", "ALTER TABLE submissions ADD COLUMN tab_switches INT DEFAULT 0"),
            ("submissions", "fullscreen_exits", "ALTER TABLE submissions ADD COLUMN fullscreen_exits INT DEFAULT 0"),
            ("submissions", "ip_address", "ALTER TABLE submissions ADD COLUMN ip_address VARCHAR(45)"),
            ("submissions", "proctoring_log", "ALTER TABLE submissions ADD COLUMN proctoring_log JSON")
        ]
        
        for table, column, alter_query in alterations:
            try:
                cursor.execute(f"SHOW COLUMNS FROM {table} LIKE '{column}'")
                if not cursor.fetchone():
                    cursor.execute(alter_query)
                    print(f"Added column {column} to {table}.")
            except mysql.connector.Error as err:
                print(f"Error altering table {table} for column {column}: {err}")

    conn.commit()
    cursor.close()
    conn.close()

if __name__ == "__main__":
    create_database()
