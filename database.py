import sqlite3
from datetime import datetime
from config import DB_NAME

class Database:
    def __init__(self):
        self.db_name = DB_NAME
        self.init_database()
    
    def init_database(self):
        """Crear la tabla orders si no existe"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                dish_name TEXT NOT NULL,
                comments TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
        print("✅ Base de datos inicializada correctamente")
    
    def save_order(self, customer_name, phone, dish_name, comments):
        """Guardar una nueva orden en la base de datos"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO orders (customer_name, phone, dish_name, comments)
                VALUES (?, ?, ?, ?)
            ''', (customer_name, phone, dish_name, comments))
            
            order_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            return order_id
        except Exception as e:
            print(f"❌ Error al guardar en la base de datos: {e}")
            return None
    
    def get_order_by_id(self, order_id):
        """Obtener una orden por ID"""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM orders WHERE id = ?', (order_id,))
            order = cursor.fetchone()
            conn.close()
            
            return order
        except Exception as e:
            print(f"❌ Error al consultar la base de datos: {e}")
            return None