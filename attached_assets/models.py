from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.String(10), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    room_type = db.Column(db.String(20), nullable=False)
    check_in_date = db.Column(db.String(20), nullable=False)
    check_out_date = db.Column(db.String(20), nullable=False)
    booking_date = db.Column(db.DateTime, default=datetime.now)
    paid = db.Column(db.Boolean, default=False)
    total_bill = db.Column(db.Float, nullable=False)
    transaction_id = db.Column(db.String(32), nullable=True)
    payment_date = db.Column(db.DateTime, nullable=True)
    
    # Relationship with food orders
    food_orders = db.relationship('FoodOrder', backref='customer', lazy=True, cascade="all, delete-orphan")

class RoomType(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(20), unique=True, nullable=False)
    rate = db.Column(db.Float, nullable=False)
    description = db.Column(db.Text, nullable=True)

class MenuItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(50), nullable=False)
    
    # Relationship with food orders
    orders = db.relationship('FoodOrder', backref='menu_item', lazy=True)

class FoodOrder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'), nullable=False)
    menu_item_id = db.Column(db.Integer, db.ForeignKey('menu_item.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    subtotal = db.Column(db.Float, nullable=False)
    
    # Helper property to get item name
    @property
    def item_name(self):
        return self.menu_item.name if self.menu_item else "Unknown Item"