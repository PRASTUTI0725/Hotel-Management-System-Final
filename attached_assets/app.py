import os
import logging
import uuid
import requests
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, Admin, Customer, RoomType, MenuItem, FoodOrder
from utils import generate_booking_id

# Setup logging
logging.basicConfig(level=logging.DEBUG)

# Initialize app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "hotel_management_secret")

# Database configuration
database_url = os.environ.get("DATABASE_URL")
if database_url:
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
        "pool_recycle": 300,
        "pool_pre_ping": True,
    }
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    # Initialize the database
    db.init_app(app)
    print(f"Database configured with URL: {database_url}")
else:
    print("WARNING: DATABASE_URL environment variable not set. Using in-memory SQLite database.")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///hotel.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(app)

# Room rates (per night)
ROOM_RATES = {
    "Single": 2500,
    "Double": 3500,
    "Suite": 5000
}

# Create database tables
with app.app_context():
    db.create_all()
    
    # Create admin user if not exists
    admin = Admin.query.filter_by(username="admin").first()
    if not admin:
        admin = Admin(username="admin")
        admin.set_password("admin123")
        db.session.add(admin)
    
    # Initialize default room types if they don't exist
    if RoomType.query.count() == 0:
        room_types = [
            RoomType(type="Single", rate=2500, description="Cozy room with a single bed, perfect for solo travelers."),
            RoomType(type="Double", rate=3500, description="Comfortable room with a double bed, suitable for couples."),
            RoomType(type="Suite", rate=5000, description="Spacious suite with separate living area and premium amenities.")
        ]
        db.session.add_all(room_types)
    
    # Initialize default menu items if they don't exist
    if MenuItem.query.count() == 0:
        menu_items = [
            MenuItem(name="Breakfast Buffet", price=15, category="Breakfast"),
            MenuItem(name="Continental Breakfast", price=10, category="Breakfast"),
            MenuItem(name="Club Sandwich", price=12, category="Lunch"),
            MenuItem(name="Caesar Salad", price=8, category="Lunch"),
            MenuItem(name="Grilled Salmon", price=22, category="Dinner"),
            MenuItem(name="Steak with Vegetables", price=26, category="Dinner"),
            MenuItem(name="Cheesecake", price=8, category="Dessert"),
            MenuItem(name="Ice Cream Sundae", price=6, category="Dessert"),
            MenuItem(name="Soft Drinks", price=3, category="Beverages"),
            MenuItem(name="Coffee/Tea", price=4, category="Beverages")
        ]
        db.session.add_all(menu_items)
    
    db.session.commit()

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'admin_logged_in' not in session:
            flash('Please log in to access this page', 'warning')
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/book_room', methods=['GET', 'POST'])
def book_room():
    room_types = RoomType.query.all()
    
    if request.method == 'POST':
        name = request.form.get('name')
        phone = request.form.get('phone')
        room_type = request.form.get('room_type')
        check_in_date = request.form.get('check_in_date')
        check_out_date = request.form.get('check_out_date')
        
        # Validate input
        if not all([name, phone, room_type, check_in_date, check_out_date]):
            flash('All fields are required!', 'danger')
            return render_template('book_room.html', room_types=room_types)
        
        # Generate booking ID
        booking_id = generate_booking_id()
        
        # Get room rate
        total_bill = ROOM_RATES.get(room_type, 0)
        
        # Create new customer record
        customer = Customer(
            booking_id=booking_id,
            name=name,
            phone=phone,
            room_type=room_type,
            check_in_date=check_in_date,
            check_out_date=check_out_date,
            booking_date=datetime.now(),
            paid=False,
            total_bill=total_bill
        )
        
        # Save to database
        db.session.add(customer)
        db.session.commit()
        
        # Store booking ID in session for bill generation
        session['current_booking_id'] = booking_id
        
        flash('Room booked successfully!', 'success')
        return redirect(url_for('food_menu'))
    
    return render_template('book_room.html', room_types=room_types)

@app.route('/food_menu', methods=['GET', 'POST'])
def food_menu():
    # Get all menu items from database
    menu_items = MenuItem.query.all()
    
    # Group menu items by category
    menu_by_category = {}
    for item in menu_items:
        category = item.category
        if category not in menu_by_category:
            menu_by_category[category] = []
        menu_by_category[category].append(item)
    
    if request.method == 'POST':
        booking_id = session.get('current_booking_id')
        if not booking_id:
            flash('No active booking found. Please book a room first.', 'warning')
            return redirect(url_for('book_room'))
        
        # Find the customer
        customer = Customer.query.filter_by(booking_id=booking_id).first()
        if not customer:
            flash('Booking not found!', 'danger')
            return redirect(url_for('book_room'))
        
        # Get selected food items
        food_total = 0
        for key, value in request.form.items():
            if key.startswith('item_') and value:
                item_id = int(key.replace('item_', ''))
                quantity = int(value)
                
                if quantity > 0:
                    # Find the menu item
                    menu_item = MenuItem.query.get(item_id)
                    if menu_item:
                        subtotal = menu_item.price * quantity
                        
                        # Create a food order
                        food_order = FoodOrder(
                            customer_id=customer.id,
                            menu_item_id=menu_item.id,
                            quantity=quantity,
                            subtotal=subtotal
                        )
                        db.session.add(food_order)
                        
                        # Update total
                        food_total += subtotal
        
        # Update customer's total bill if food was ordered
        if food_total > 0:
            customer.total_bill += food_total
            db.session.commit()
            flash('Food items added to your order!', 'success')
        
        return redirect(url_for('generate_final_bill'))
    
    return render_template('food_menu.html', menu_by_category=menu_by_category)

@app.route('/generate_final_bill')
def generate_final_bill():
    booking_id = session.get('current_booking_id')
    
    if not booking_id:
        flash('No active booking found. Please book a room first.', 'warning')
        return redirect(url_for('book_room'))
    
    # Find customer's booking
    customer = Customer.query.filter_by(booking_id=booking_id).first()
    
    if not customer:
        flash('Booking not found!', 'danger')
        return redirect(url_for('home'))
    
    # Calculate room charge
    room_rate = ROOM_RATES.get(customer.room_type, 0)
    
    # Get food orders
    food_orders = FoodOrder.query.filter_by(customer_id=customer.id).all()
    
    # Calculate food total
    food_total = sum(order.subtotal for order in food_orders)
    
    # Get food items with details
    food_items = []
    for order in food_orders:
        menu_item = MenuItem.query.get(order.menu_item_id)
        if menu_item:
            food_items.append({
                'name': menu_item.name,
                'price': menu_item.price,
                'quantity': order.quantity,
                'subtotal': order.subtotal
            })
    
    # Ensure total bill is up to date
    total_bill = room_rate + food_total
    if customer.total_bill != total_bill:
        customer.total_bill = total_bill
        db.session.commit()
    
    return render_template('generate_final_bill.html', 
                           customer=customer, 
                           room_rate=room_rate,
                           food_items=food_items, 
                           food_total=food_total,
                           total_bill=total_bill)

@app.route('/pay_online/<booking_id>')
def pay_online(booking_id):
    """Process payment for booking directly (no external payment gateway)"""
    # Find customer's booking
    customer = Customer.query.filter_by(booking_id=booking_id).first()
    
    if not customer:
        flash('Booking not found!', 'danger')
        return redirect(url_for('home'))
    
    if customer.paid:
        flash('This booking has already been paid!', 'info')
        return redirect(url_for('generate_final_bill'))
    
    # Generate a transaction ID for the receipt
    transaction_id = f"TXN{uuid.uuid4().hex[:8].upper()}"
    
    # Mark the booking as paid
    customer.paid = True
    customer.transaction_id = transaction_id
    customer.payment_date = datetime.now()
    db.session.commit()
    
    # Show success message with transaction details
    flash(f'Payment successful! Transaction ID: {transaction_id}', 'success')
    return redirect(url_for('payment_success', booking_id=booking_id))

@app.route('/payment_success/<booking_id>')
def payment_success(booking_id):
    """Display receipt after successful payment"""
    # Find customer's booking
    customer = Customer.query.filter_by(booking_id=booking_id).first()
    
    if not customer:
        flash('Booking not found!', 'danger')
        return redirect(url_for('home'))
    
    # Calculate room charge
    room_rate = ROOM_RATES.get(customer.room_type, 0)
    
    # Get food orders
    food_orders = FoodOrder.query.filter_by(customer_id=customer.id).all()
    
    # Get food items with details
    food_items = []
    for order in food_orders:
        menu_item = MenuItem.query.get(order.menu_item_id)
        if menu_item:
            food_items.append({
                'name': menu_item.name,
                'price': menu_item.price,
                'quantity': order.quantity,
                'subtotal': order.subtotal
            })
    
    # Calculate food total
    food_total = sum(order.subtotal for order in food_orders)
    
    # Total bill
    total_bill = room_rate + food_total
    
    return render_template('payment_success.html', 
                          customer=customer, 
                          room_rate=room_rate,
                          food_items=food_items,
                          food_total=food_total,
                          total_bill=total_bill)

# Removed external payment gateway routes as they are no longer needed

@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        # Find admin in database
        admin = Admin.query.filter_by(username=username).first()
        
        if admin and admin.check_password(password):
            session['admin_logged_in'] = True
            flash('Logged in successfully!', 'success')
            return redirect(url_for('admin_panel'))
        else:
            flash('Invalid username or password!', 'danger')
    
    return render_template('admin_login.html')

@app.route('/admin_logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    flash('Logged out successfully!', 'success')
    return redirect(url_for('home'))

@app.route('/admin_panel')
@login_required
def admin_panel():
    customers = Customer.query.all()
    return render_template('admin_panel.html', customers=customers)

@app.route('/mark_as_paid/<booking_id>')
@login_required
def mark_as_paid(booking_id):
    customer = Customer.query.filter_by(booking_id=booking_id).first()
    
    if customer:
        customer.paid = True
        # Generate a transaction ID for the admin marking it as paid
        transaction_id = f"ADM{uuid.uuid4().hex[:8].upper()}"
        customer.transaction_id = transaction_id
        customer.payment_date = datetime.now()
        db.session.commit()
        flash(f'Booking {booking_id} marked as paid!', 'success')
    
    return redirect(url_for('admin_panel'))

@app.route('/delete_booking/<booking_id>')
@login_required
def delete_booking(booking_id):
    customer = Customer.query.filter_by(booking_id=booking_id).first()
    
    if customer:
        db.session.delete(customer)
        db.session.commit()
        flash(f'Booking {booking_id} deleted!', 'success')
    
    return redirect(url_for('admin_panel'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
