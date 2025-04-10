import json
import random
import string
import os

def load_data(file_path):
    """Load data from a JSON file"""
    if os.path.exists(file_path):
        try:
            with open(file_path, 'r') as f:
                return json.load(f)
        except json.JSONDecodeError:
            # Return empty list if file is empty or has invalid JSON
            return []
    return []

def save_data(file_path, data):
    """Save data to a JSON file"""
    with open(file_path, 'w') as f:
        json.dump(data, f, indent=4)

def generate_booking_id(length=6):
    """Generate a random booking ID"""
    letters = string.ascii_uppercase
    digits = string.digits
    
    # Mix letters and digits
    characters = letters + digits
    
    # Generate ID: 2 letters followed by 4 digits
    booking_id = ''.join(random.choice(letters) for _ in range(2))
    booking_id += ''.join(random.choice(digits) for _ in range(4))
    
    return booking_id
