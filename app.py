import os
import logging
import uuid
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, Admin, Customer, RoomType, MenuItem, FoodOrder, Room
from utils import generate_booking_id, calculate_date_difference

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

# Room inventory counts
ROOM_INVENTORY = {
    "Single": 20,
    "Double": 15,
    "Suite": 10
}

# Email configuration
SMTP_SERVER = os.environ.get("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", 587))
EMAIL_USER = os.environ.get("EMAIL_USER", "")
EMAIL_PASSWORD = os.environ.get("EMAIL_PASSWORD", "")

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
            RoomType(type="Single", rate=2500, description="Cozy room with a single bed, perfect for solo travelers.", total_rooms=ROOM_INVENTORY["Single"]),
            RoomType(type="Double", rate=3500, description="Comfortable room with a double bed, suitable for couples.", total_rooms=ROOM_INVENTORY["Double"]),
            RoomType(type="Suite", rate=5000, description="Spacious suite with separate living area and premium amenities.", total_rooms=ROOM_INVENTORY["Suite"])
        ]
        db.session.add_all(room_types)
        db.session.commit()
        
        # Create room entries if they don't exist
        for room_type in room_types:
            for i in range(1, room_type.total_rooms + 1):
                # Use different prefixes for each room type to avoid collisions
                if room_type.type == "Single":
                    prefix = "S"
                elif room_type.type == "Double":
                    prefix = "D"
                elif room_type.type == "Suite":
                    prefix = "ST"
                else:
                    prefix = room_type.type[0]  # Fallback
                
                room_num = f"{prefix}{i:03d}"  # Format: S001, D001, ST001, etc.
                
                # Check if room already exists
                existing_room = Room.query.filter_by(room_number=room_num).first()
                if not existing_room:
                    room = Room(room_number=room_num, room_type_id=room_type.id)
                    db.session.add(room)
    
    # Initialize default menu items if they don't exist or update with new categories
    if MenuItem.query.count() < 20:  # Ensure we have at least 20 items
        # We're adding new items - no need to delete existing ones
        # Just check if each item already exists before adding
        
        # Define the menu items we want to ensure exist
        menu_item_data = [
            # North Indian
            {"name": "Butter Chicken", "price": 320, "category": "Main Course", "cuisine": "North Indian", "description": "Tender chicken in a rich, buttery tomato sauce"},
            {"name": "Paneer Tikka", "price": 220, "category": "Starters", "cuisine": "North Indian", "description": "Grilled cottage cheese with spices"},
            {"name": "Dal Makhani", "price": 180, "category": "Main Course", "cuisine": "North Indian", "description": "Black lentils cooked with butter and cream"},
            {"name": "Naan", "price": 50, "category": "Breads", "cuisine": "North Indian", "description": "Leavened flatbread baked in tandoor"},
            {"name": "Malai Kofta", "price": 250, "category": "Main Course", "cuisine": "North Indian", "description": "Potato and cheese dumplings in creamy sauce"},
            {"name": "Chicken Biryani", "price": 280, "category": "Rice", "cuisine": "North Indian", "description": "Fragrant rice dish with chicken and spices"},
            {"name": "Tandoori Roti", "price": 30, "category": "Breads", "cuisine": "North Indian", "description": "Whole wheat flatbread baked in tandoor"},
            {"name": "Rajma Chawal", "price": 180, "category": "Main Course", "cuisine": "North Indian", "description": "Kidney beans curry with rice"},
            
            # South Indian
            {"name": "Masala Dosa", "price": 120, "category": "Breakfast", "cuisine": "South Indian", "description": "Crispy rice crepe filled with spiced potatoes"},
            {"name": "Idli Sambar", "price": 90, "category": "Breakfast", "cuisine": "South Indian", "description": "Steamed rice cakes with lentil soup"},
            {"name": "Medu Vada", "price": 80, "category": "Breakfast", "cuisine": "South Indian", "description": "Savory fried donuts made from lentil batter"},
            {"name": "Chettinad Chicken", "price": 280, "category": "Main Course", "cuisine": "South Indian", "description": "Spicy chicken dish from Chettinad region"},
            {"name": "Uttapam", "price": 130, "category": "Breakfast", "cuisine": "South Indian", "description": "Thick pancake topped with vegetables"},
            {"name": "Rasam", "price": 70, "category": "Soups", "cuisine": "South Indian", "description": "Tangy and spicy tamarind soup"},
            {"name": "Coconut Rice", "price": 140, "category": "Rice", "cuisine": "South Indian", "description": "Rice cooked with fresh coconut"},
            
            # Snacks
            {"name": "Samosa", "price": 40, "category": "Snacks", "cuisine": "Indian", "description": "Crispy pastry filled with spiced potatoes"},
            {"name": "Aloo Tikki", "price": 60, "category": "Snacks", "cuisine": "Indian", "description": "Spiced potato patties"},
            {"name": "Pav Bhaji", "price": 110, "category": "Snacks", "cuisine": "Indian", "description": "Spiced vegetable mash with buttered rolls"},
            {"name": "Panipuri", "price": 70, "category": "Snacks", "cuisine": "Indian", "description": "Hollow crisp filled with flavored water"},
            {"name": "Bhel Puri", "price": 80, "category": "Snacks", "cuisine": "Indian", "description": "Puffed rice mixed with vegetables and chutneys"},
            
            # Desserts
            {"name": "Gulab Jamun", "price": 80, "category": "Desserts", "cuisine": "Indian", "description": "Milk-solid dumplings soaked in sugar syrup"},
            {"name": "Rasgulla", "price": 90, "category": "Desserts", "cuisine": "Indian", "description": "Cheese balls soaked in sugar syrup"},
            {"name": "Kheer", "price": 100, "category": "Desserts", "cuisine": "Indian", "description": "Rice pudding with nuts and cardamom"},
            {"name": "Gajar Halwa", "price": 110, "category": "Desserts", "cuisine": "Indian", "description": "Carrot pudding with nuts"},
            {"name": "Jalebi", "price": 70, "category": "Desserts", "cuisine": "Indian", "description": "Spiral-shaped sweet soaked in sugar syrup"},
            
            # Beverages
            {"name": "Masala Chai", "price": 40, "category": "Beverages", "cuisine": "Indian", "description": "Spiced tea with milk"},
            {"name": "Lassi", "price": 60, "category": "Beverages", "cuisine": "Indian", "description": "Yogurt-based sweet or savory drink"},
            {"name": "Mango Shake", "price": 80, "category": "Beverages", "cuisine": "Indian", "description": "Refreshing mango milkshake"},
            {"name": "Filter Coffee", "price": 50, "category": "Beverages", "cuisine": "South Indian", "description": "Strong, aromatic coffee with milk"},
            {"name": "Nimbu Pani", "price": 40, "category": "Beverages", "cuisine": "Indian", "description": "Fresh lime water with mint"},
            
            # International Options (keeping a few)
            {"name": "Continental Breakfast", "price": 250, "category": "Breakfast", "cuisine": "Continental", "description": "Assortment of bread, jam, eggs, and coffee"},
            {"name": "Club Sandwich", "price": 200, "category": "Snacks", "cuisine": "International", "description": "Triple-decker sandwich with chicken and vegetables"},
            {"name": "Grilled Salmon", "price": 450, "category": "Main Course", "cuisine": "International", "description": "Salmon fillet with herbs and lemon"},
            {"name": "Spaghetti Bolognese", "price": 280, "category": "Main Course", "cuisine": "Italian", "description": "Pasta with rich meat sauce"},
            {"name": "Caesar Salad", "price": 180, "category": "Salads", "cuisine": "International", "description": "Romaine lettuce with Caesar dressing and croutons"}
        ]
        
        # Check each item and add only if it doesn't exist
        menu_items = []
        for item_data in menu_item_data:
            # Check if item already exists
            existing_item = MenuItem.query.filter_by(name=item_data['name']).first()
            if not existing_item:
                menu_item = MenuItem(
                    name=item_data['name'],
                    price=item_data['price'],
                    category=item_data['category'],
                    cuisine=item_data['cuisine'],
                    description=item_data['description']
                )
                menu_items.append(menu_item)
        
        if menu_items:  # Only add items if there are new ones
            db.session.add_all(menu_items)
            print(f"Added {len(menu_items)} new menu items.")
    
    db.session.commit()

### ---------------------2
# app.py - Add these routes

# Customer login required decorator
def customer_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'customer_id' not in session:
            flash('Please log in to access this page', 'warning')
            return redirect(url_for('customer_login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/signup', methods=['GET', 'POST'])
def customer_signup():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        name = request.form.get('name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        
        # Server-side validation
        errors = []
        
        if not username or len(username) < 4:
            errors.append('Username must be at least 4 characters long')
            
        if not password or len(password) < 8:
            errors.append('Password must be at least 8 characters long')
            
        if password != confirm_password:
            errors.append('Passwords do not match')
            
        if not name or len(name) < 3:
            errors.append('Name must be at least 3 characters long')
            
        if not email or '@' not in email:
            errors.append('Please enter a valid email address')
            
        if not phone or not phone.isdigit() or len(phone) != 10:
            errors.append('Please enter a valid 10-digit phone number')
        
        # Check if username already exists
        existing_user = Customer.query.filter_by(username=username).first()
        if existing_user:
            errors.append('Username already exists. Please choose another one.')
        
        # Check if email already exists
        existing_email = Customer.query.filter_by(email=email, is_registered=True).first()
        if existing_email:
            errors.append('Email already registered. Please use a different email or login.')
        
        # If there are validation errors, show them
        if errors:
            for error in errors:
                flash(error, 'danger')
            return render_template('customer_signup.html')
        
        # Generate a unique booking_id (for compatibility with existing model)
        booking_id = generate_booking_id()
        
        # Create new customer
        new_customer = Customer(
            booking_id=booking_id,
            name=name,
            phone=phone,
            email=email,
            username=username,
            room_type="None",  # placeholder values for required fields
            check_in_date="2000-01-01",
            check_out_date="2000-01-01",
            total_bill=0,
            is_registered=True
        )
        new_customer.set_password(password)
        
        db.session.add(new_customer)
        db.session.commit()
        
        flash('Account created successfully! Please log in.', 'success')
        return redirect(url_for('customer_login'))
        
    return render_template('customer_signup.html')

@app.route('/login', methods=['GET', 'POST'])
def customer_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        customer = Customer.query.filter_by(username=username).first()
        
        if customer and customer.is_registered and customer.check_password(password):
            session['customer_id'] = customer.id
            session['customer_name'] = customer.name
            
            flash('Login successful!', 'success')
            return redirect(url_for('customer_dashboard'))
        else:
            flash('Invalid username or password', 'danger')
            
    return render_template('customer_login.html')

@app.route('/customer_dashboard')
@customer_login_required
def customer_dashboard():
    customer_id = session.get('customer_id')
    customer = Customer.query.get(customer_id)
    
    # Get bookings for this customer
    bookings = Customer.query.filter_by(
        email=customer.email, 
        phone=customer.phone
    ).all()
    
    # Get food orders for this customer
    food_orders = FoodOrder.query.filter_by(customer_id=customer_id).all()
    
    return render_template(
        'customer_dashboard.html', 
        customer=customer, 
        bookings=bookings, 
        food_orders=food_orders
    )

@app.route('/customer_logout')
def customer_logout():
    session.pop('customer_id', None)
    session.pop('customer_name', None)
    flash('You have been logged out', 'info')
    return redirect(url_for('home'))
# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'admin_logged_in' not in session:
            flash('Please log in to access this page', 'warning')
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

def send_email(to_email, subject, body_html):
    """Send confirmation email to customer"""
    if not EMAIL_USER or not EMAIL_PASSWORD:
        logging.warning("Email credentials not set. Email not sent.")
        return False
    
    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = EMAIL_USER
        msg['To'] = to_email
        
        html_part = MIMEText(body_html, 'html')
        msg.attach(html_part)
        
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(EMAIL_USER, EMAIL_PASSWORD)
            server.sendmail(EMAIL_USER, to_email, msg.as_string())
        return True
    except Exception as e:
        logging.error(f"Failed to send email: {str(e)}")
        return False

@app.route('/')
def home():
    # Get room types for the carousel
    room_types = RoomType.query.all()
    
    # Get actual available room counts
    for room_type in room_types:
        available_count = Room.query.filter_by(room_type_id=room_type.id, is_booked=False).count()
        room_type.available_rooms = available_count
        
    return render_template('home.html', room_types=room_types)

@app.route('/book_room', methods=['GET', 'POST'])
def book_room():
    # Get all room types
    room_types = RoomType.query.all()
    
    # Get actual available room counts
    for room_type in room_types:
        available_count = Room.query.filter_by(room_type_id=room_type.id, is_booked=False).count()
        room_type.available_rooms = available_count
    
    if request.method == 'POST':
        name = request.form.get('name')
        phone = request.form.get('phone')
        email = request.form.get('email')
        room_type = request.form.get('room_type')
        check_in_date = request.form.get('check_in_date')
        check_out_date = request.form.get('check_out_date')
        
        # Server-side validation
        errors = {}
        
        # Validate name
        if not name or len(name.strip()) < 3:
            errors['name'] = 'Name is required and should be at least 3 characters'
        elif any(char.isdigit() for char in name):
            errors['name'] = 'Name should not contain numbers'
            
        # Validate phone
        if not phone:
            errors['phone'] = 'Phone number is required'
        elif not phone.isdigit():
            errors['phone'] = 'Phone number should only contain digits'
        elif len(phone) != 10:
            errors['phone'] = 'Phone number should be 10 digits'
            
        # Validate email if provided
        if email and '@' not in email:
            errors['email'] = 'Invalid email format'
            
        # Validate room type
        if not room_type:
            errors['room_type'] = 'Room type is required'
            
        # Validate dates
        if not check_in_date:
            errors['check_in_date'] = 'Check-in date is required'
            
        if not check_out_date:
            errors['check_out_date'] = 'Check-out date is required'
        elif check_in_date and check_out_date and check_in_date >= check_out_date:
            errors['check_out_date'] = 'Check-out date must be after check-in date'
            
        # If there are validation errors, return to form with error messages
        if errors:
            for field, message in errors.items():
                flash(f"{field.replace('_', ' ').title()}: {message}", 'danger')
            return render_template('book_room.html', room_types=room_types)
        
        # Find available room
        room_type_obj = RoomType.query.filter_by(type=room_type).first()
        if not room_type_obj:
            flash(f'Invalid room type selected', 'danger')
            return render_template('book_room.html', room_types=room_types)
            
        available_room = Room.query.filter_by(room_type_id=room_type_obj.id, is_booked=False).first()
        
        if not available_room:
            flash(f'Sorry, no {room_type} rooms are available for the selected dates', 'danger')
            return render_template('book_room.html', room_types=room_types)
        
        # Check for previous bookings with this phone number
        previous_customer = Customer.query.filter_by(phone=phone).first()
        if previous_customer:
            # Store previous booking ID in session for history display
            session['previous_phone'] = phone
            
        # Generate booking ID
        booking_id = generate_booking_id()
        
        # Calculate stay duration
        stay_duration = calculate_date_difference(check_in_date, check_out_date)
        
        # Get room rate and calculate total
        room_rate = room_type_obj.rate
        total_bill = room_rate * stay_duration
        
        # Create new customer record
        customer = Customer(
            booking_id=booking_id,
            name=name,
            phone=phone,
            email=email,
            room_type=room_type,
            check_in_date=check_in_date,
            check_out_date=check_out_date,
            booking_date=datetime.now(),
            paid=False,
            total_bill=total_bill
        )
        
        # Update room booking status
        available_room.is_booked = True
        available_room.current_booking_id = booking_id
        
        try:
            # Save to database
            db.session.add(customer)
            db.session.commit()
            
            # Store booking ID in session for bill generation
            session['current_booking_id'] = booking_id
            
            # Send email confirmation if email provided
            if email and EMAIL_USER and EMAIL_PASSWORD:
                email_subject = f"Hotel Haven - Booking Confirmation #{booking_id}"
                email_body = f"""
                <html>
                <body>
                    <h2>Booking Confirmation</h2>
                    <p>Dear {name},</p>
                    <p>Thank you for booking with Hotel Haven. Your booking has been confirmed.</p>
                    <p><strong>Booking Details:</strong></p>
                    <ul>
                        <li>Booking ID: {booking_id}</li>
                        <li>Room Type: {room_type}</li>
                        <li>Check-in: {check_in_date}</li>
                        <li>Check-out: {check_out_date}</li>
                        <li>Duration: {stay_duration} night(s)</li>
                        <li>Room Rate: ₹{room_rate}/night</li>
                        <li>Total: ₹{total_bill}</li>
                    </ul>
                    <p>We look forward to welcoming you to Hotel Haven!</p>
                </body>
                </html>
                """
                send_email(email, email_subject, email_body)
            
            # Show booking history if this customer has made previous bookings
            if 'previous_phone' in session:
                flash('Room booked successfully! We found previous bookings under this phone number.', 'success')
                return redirect(url_for('booking_history'))
            
            flash('Room booked successfully!', 'success')
            return redirect(url_for('food_menu'))
            
        except Exception as e:
            db.session.rollback()
            logging.error(f"Error during booking: {str(e)}")
            flash(f'An error occurred during booking. Please try again.', 'danger')
            return render_template('book_room.html', room_types=room_types)
    
    # For GET requests
    today = datetime.now().strftime('%Y-%m-%d')
    
    return render_template('book_room.html', room_types=room_types, today=today)

@app.route('/booking_history')
def booking_history():
    """Display history of bookings for a returning customer"""
    phone = session.get('previous_phone')
    if not phone:
        flash('No booking history found', 'warning')
        return redirect(url_for('book_room'))
    
    # Get all bookings for this phone number
    previous_bookings = Customer.query.filter_by(phone=phone).order_by(Customer.booking_date.desc()).all()
    
    # Get current booking ID
    current_booking_id = session.get('current_booking_id')
    
    return render_template(
        'booking_history.html', 
        bookings=previous_bookings,
        current_booking_id=current_booking_id,
        customer_name=previous_bookings[0].name if previous_bookings else ""
    )

@app.route('/food_menu', methods=['GET', 'POST'])
def food_menu():
    # Get all menu items from database
    menu_items = MenuItem.query.all()
    
    # Get unique categories and cuisines
    categories = sorted(set(item.category for item in menu_items))
    cuisines = sorted(set(item.cuisine for item in menu_items if item.cuisine))
    
    # Group menu items by category and cuisine
    menu_by_category = {}
    for category in categories:
        menu_by_category[category] = {}
        for cuisine in cuisines:
            items = MenuItem.query.filter_by(category=category, cuisine=cuisine).all()
            if items:
                menu_by_category[category][cuisine] = items
    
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
    
    return render_template('food_menu.html', menu_by_category=menu_by_category, categories=categories)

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
    stay_duration = calculate_date_difference(customer.check_in_date, customer.check_out_date)
    room_total = room_rate * stay_duration
    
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
    total_bill = room_total + food_total
    if customer.total_bill != total_bill:
        customer.total_bill = total_bill
        db.session.commit()
    
    return render_template('generate_final_bill.html', 
                           customer=customer, 
                           room_rate=room_rate,
                           stay_duration=stay_duration,
                           room_total=room_total,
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
    
    # Send confirmation email if email is provided
    if customer.email:
        # Calculate date difference
        stay_duration = calculate_date_difference(customer.check_in_date, customer.check_out_date)
        
        # Prepare email content
        subject = f"Hotel Haven - Booking Confirmation #{customer.booking_id}"
        
        # Create HTML email body
        email_body = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background-color: #3498db; color: white; padding: 10px; text-align: center; }}
                .content {{ padding: 20px; }}
                .footer {{ background-color: #f4f4f4; padding: 10px; text-align: center; font-size: 12px; }}
                .info {{ margin-bottom: 20px; }}
                .info-label {{ font-weight: bold; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>Booking Confirmation</h1>
                </div>
                <div class="content">
                    <p>Dear {customer.name},</p>
                    <p>Thank you for choosing Hotel Haven. Your booking has been confirmed and paid successfully.</p>
                    
                    <div class="info">
                        <p><span class="info-label">Booking ID:</span> {customer.booking_id}</p>
                        <p><span class="info-label">Transaction ID:</span> {transaction_id}</p>
                        <p><span class="info-label">Room Type:</span> {customer.room_type}</p>
                        <p><span class="info-label">Check-in Date:</span> {customer.check_in_date}</p>
                        <p><span class="info-label">Check-out Date:</span> {customer.check_out_date}</p>
                        <p><span class="info-label">Duration of Stay:</span> {stay_duration} night(s)</p>
                        <p><span class="info-label">Total Amount Paid:</span> ₹{customer.total_bill:.2f}</p>
                    </div>
                    
                    <p>We look forward to welcoming you to Hotel Haven. If you have any questions or special requests, please feel free to contact us.</p>
                    
                    <p>Best Regards,<br>The Hotel Haven Team</p>
                </div>
                <div class="footer">
                    <p>This is an automated email. Please do not reply to this message.</p>
                    <p>© 2023 Hotel Haven. All rights reserved.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        # Send the email
        email_sent = send_email(customer.email, subject, email_body)
        if email_sent:
            flash(f'Payment successful! Transaction ID: {transaction_id}. A confirmation email has been sent to {customer.email}', 'success')
        else:
            flash(f'Payment successful! Transaction ID: {transaction_id}. Unable to send confirmation email.', 'success')
    else:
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
    stay_duration = calculate_date_difference(customer.check_in_date, customer.check_out_date)
    room_total = room_rate * stay_duration
    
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
    total_bill = room_total + food_total
    
    return render_template('payment_success.html', 
                          customer=customer, 
                          room_rate=room_rate,
                          stay_duration=stay_duration,
                          room_total=room_total,
                          food_items=food_items,
                          food_total=food_total,
                          total_bill=total_bill)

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
    # Get room statistics
    room_types = RoomType.query.all()
    total_rooms = sum(rt.total_rooms for rt in room_types)
    room_stats = {}
    
    for room_type in room_types:
        booked_rooms = Room.query.filter_by(room_type_id=room_type.id, is_booked=True).count()
        room_stats[room_type.type] = {
            'total': room_type.total_rooms,
            'booked': booked_rooms,
            'available': room_type.total_rooms - booked_rooms,
            'occupancy_rate': (booked_rooms / room_type.total_rooms * 100) if room_type.total_rooms > 0 else 0
        }
    
    # Get all bookings
    customers = Customer.query.order_by(Customer.booking_date.desc()).all()
    
    # Add duration of stay for each booking
    for customer in customers:
        customer.duration = calculate_date_difference(customer.check_in_date, customer.check_out_date)
    
    total_booked_rooms = Room.query.filter_by(is_booked=True).count()
    
    return render_template('admin_panel.html', 
                          customers=customers, 
                          room_stats=room_stats,
                          total_rooms=total_rooms,
                          total_booked=total_booked_rooms,
                          total_available=total_rooms - total_booked_rooms)

@app.route('/occupancy_report', methods=['GET', 'POST'])
@login_required
def occupancy_report():
    """Generate occupancy report for a date range"""
    # Get form parameters
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    # Default date range (current month)
    if not start_date or not end_date:
        today = datetime.now()
        start_date = datetime(today.year, today.month, 1).strftime('%Y-%m-%d')
        end_date = today.strftime('%Y-%m-%d')
        report_generated = False
    else:
        report_generated = True
    
    # Parse dates for calculations
    start_date_obj = datetime.strptime(start_date, '%Y-%m-%d')
    end_date_obj = datetime.strptime(end_date, '%Y-%m-%d')
    
    # Check date range
    if start_date_obj > end_date_obj:
        flash('Start date must be before end date', 'warning')
        return render_template('occupancy_report.html', 
                              start_date=start_date,
                              end_date=end_date,
                              report_generated=False)
    
    # Calculate total days in the range
    total_days = (end_date_obj - start_date_obj).days + 1
    
    # Get all room types and rooms
    room_types = RoomType.query.all()
    rooms = Room.query.all()
    
    # Get all bookings that overlap with the date range
    bookings = Customer.query.filter(
        Customer.check_in_date <= end_date,
        Customer.check_out_date >= start_date
    ).all()
    
    # Calculate occupancy by room type
    room_type_occupancy = {}
    total_room_nights = 0
    total_revenue = 0
    
    for room_type in room_types:
        # Get all rooms of this type
        type_rooms = Room.query.filter_by(room_type_id=room_type.id).all()
        total_rooms_of_type = len(type_rooms)
        
        # Get bookings for this room type
        type_bookings = [b for b in bookings if b.room_type == room_type.type]
        
        # Calculate total nights booked
        room_nights = 0
        revenue = 0
        
        for booking in type_bookings:
            # Calculate overlap with the requested date range
            booking_start = max(start_date_obj, datetime.strptime(booking.check_in_date, '%Y-%m-%d'))
            booking_end = min(end_date_obj, datetime.strptime(booking.check_out_date, '%Y-%m-%d'))
            nights = (booking_end - booking_start).days + 1
            
            if nights > 0:
                room_nights += nights
                
                # Calculate revenue (only count the portion within our date range)
                stay_duration = calculate_date_difference(booking.check_in_date, booking.check_out_date)
                daily_rate = booking.total_bill / stay_duration if stay_duration > 0 else 0
                revenue += daily_rate * nights
        
        # Maximum possible room nights for this type
        max_room_nights = total_rooms_of_type * total_days
        
        # Calculate occupancy rate
        occupancy_rate = (room_nights / max_room_nights * 100) if max_room_nights > 0 else 0
        
        # Store the data
        room_type_occupancy[room_type.type] = {
            'total': total_rooms_of_type,
            'room_nights': room_nights,
            'max_room_nights': max_room_nights,
            'occupancy_rate': occupancy_rate,
            'revenue': revenue
        }
        
        # Update totals
        total_room_nights += room_nights
        total_revenue += revenue
    
    # Calculate daily occupancy
    daily_occupancy = {}
    
    # Create a list of all dates in the range
    current_date = start_date_obj
    while current_date <= end_date_obj:
        date_str = current_date.strftime('%Y-%m-%d')
        # Count bookings active on this date
        active_bookings = 0
        for booking in bookings:
            if booking.check_in_date <= date_str and booking.check_out_date >= date_str:
                active_bookings += 1
        
        # Calculate occupancy for this day
        daily_rate = (active_bookings / len(rooms) * 100) if rooms else 0
        daily_occupancy[date_str] = daily_rate
        
        # Move to next day
        current_date += timedelta(days=1)
    
    # Room details for the report
    room_details = {}
    for room_type in room_types:
        type_rooms = Room.query.filter_by(room_type_id=room_type.id).all()
        room_details[room_type.type] = []
        
        for room in type_rooms:
            # Calculate this room's occupancy in the date range
            room_bookings = 0
            for booking in bookings:
                if (booking.room_type == room_type.type and 
                    room.current_booking_id == booking.booking_id):
                    # Count overlap days
                    booking_start = max(start_date_obj, datetime.strptime(booking.check_in_date, '%Y-%m-%d'))
                    booking_end = min(end_date_obj, datetime.strptime(booking.check_out_date, '%Y-%m-%d'))
                    room_bookings += (booking_end - booking_start).days + 1
            
            # Calculate occupancy rate for this room
            room_occupancy_rate = (room_bookings / total_days * 100) if total_days > 0 else 0
            
            room_details[room_type.type].append({
                'room_number': room.room_number,
                'is_booked': room.is_booked,
                'occupancy_rate': room_occupancy_rate
            })
    
    # Overall occupancy rate
    total_possible_room_nights = len(rooms) * total_days
    overall_occupancy_rate = (total_room_nights / total_possible_room_nights * 100) if total_possible_room_nights > 0 else 0
    
    return render_template(
        'occupancy_report.html',
        start_date=start_date,
        end_date=end_date,
        bookings=bookings,
        room_type_occupancy=room_type_occupancy,
        daily_occupancy=daily_occupancy,
        room_details=room_details,
        total_room_nights=total_room_nights,
        maximum_room_nights=total_possible_room_nights,
        overall_occupancy_rate=overall_occupancy_rate,
        total_revenue=total_revenue,
        total_bookings=len(bookings),
        report_generated=report_generated
    )

@app.route('/mark_as_paid/<booking_id>')
@login_required
def mark_as_paid(booking_id):
    customer = Customer.query.filter_by(booking_id=booking_id).first()
    
    if customer:
        if not customer.paid:
            customer.paid = True
            customer.transaction_id = f"ADMIN-{uuid.uuid4().hex[:8].upper()}"
            customer.payment_date = datetime.now()
            db.session.commit()
            flash(f'Booking {booking_id} marked as paid successfully', 'success')
        else:
            flash(f'Booking {booking_id} is already marked as paid', 'info')
    else:
        flash(f'Booking {booking_id} not found', 'danger')
        
    return redirect(url_for('admin_panel'))

@app.route('/mark_as_unpaid/<booking_id>')
@login_required
def mark_as_unpaid(booking_id):
    customer = Customer.query.filter_by(booking_id=booking_id).first()
    
    if customer:
        if customer.paid:
            customer.paid = False
            customer.transaction_id = None
            customer.payment_date = None
            db.session.commit()
            flash(f'Booking {booking_id} marked as unpaid', 'success')
        else:
            flash(f'Booking {booking_id} is already marked as unpaid', 'info')
    else:
        flash(f'Booking {booking_id} not found', 'danger')
        
    return redirect(url_for('admin_panel'))

@app.route('/delete_booking/<booking_id>')
@login_required
def delete_booking(booking_id):
    customer = Customer.query.filter_by(booking_id=booking_id).first()
    
    if customer:
        # Find room with this booking ID and mark as available
        room = Room.query.filter_by(current_booking_id=booking_id).first()
        if room:
            room.is_booked = False
            room.current_booking_id = None
        
        # Delete the customer record (cascade will delete food orders)
        db.session.delete(customer)
        db.session.commit()
        flash(f'Booking {booking_id} deleted successfully', 'success')
    else:
        flash(f'Booking {booking_id} not found', 'danger')
        
    return redirect(url_for('admin_panel'))
