// Form validation utilities
document.addEventListener('DOMContentLoaded', function() {
    // Input validation for name (no numbers)
    const nameInput = document.getElementById('name');
    if (nameInput) {
        nameInput.addEventListener('input', function() {
            validateName(this);
        });
    }
    
    // Input validation for phone (only digits)
    const phoneInput = document.getElementById('phone');
    if (phoneInput) {
        phoneInput.addEventListener('input', function() {
            validatePhone(this);
        });
    }
    
    // Email validation
    const emailInput = document.getElementById('email');
    if (emailInput) {
        emailInput.addEventListener('input', function() {
            validateEmail(this);
        });
    }
    
    // Check-in date validation
    const checkInInput = document.getElementById('check_in_date');
    if (checkInInput) {
        checkInInput.addEventListener('change', function() {
            validateCheckInDate(this);
            
            // Update check-out date minimum
            const checkOutInput = document.getElementById('check_out_date');
            if (checkOutInput) {
                updateCheckOutDateMin(this.value, checkOutInput);
            }
        });
    }
    
    // Check-out date validation
    const checkOutInput = document.getElementById('check_out_date');
    if (checkOutInput && checkInInput) {
        checkOutInput.addEventListener('change', function() {
            validateCheckOutDate(this, checkInInput.value);
        });
    }
    
    // Check all validation on form submit
    const bookingForm = document.getElementById('bookingForm');
    if (bookingForm) {
        bookingForm.addEventListener('submit', function(event) {
            let isValid = true;
            
            // Validate name
            if (nameInput && !validateName(nameInput)) {
                isValid = false;
            }
            
            // Validate phone
            if (phoneInput && !validatePhone(phoneInput)) {
                isValid = false;
            }
            
            // Validate email if provided
            if (emailInput && emailInput.value && !validateEmail(emailInput)) {
                isValid = false;
            }
            
            // Validate check-in date
            if (checkInInput && !validateCheckInDate(checkInInput)) {
                isValid = false;
            }
            
            // Validate check-out date
            if (checkOutInput && checkInInput && !validateCheckOutDate(checkOutInput, checkInInput.value)) {
                isValid = false;
            }
            
            // Prevent form submission if validation fails
            if (!isValid) {
                event.preventDefault();
                
                // Show alert for validation errors
                const alertDiv = document.createElement('div');
                alertDiv.className = 'alert alert-danger alert-dismissible fade show mt-3';
                alertDiv.role = 'alert';
                alertDiv.innerHTML = `
                    <strong>Please fix the errors in the form!</strong>
                    <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
                `;
                
                // Insert alert at top of form
                bookingForm.prepend(alertDiv);
                
                // Scroll to top of form
                window.scrollTo({
                    top: bookingForm.offsetTop - 100,
                    behavior: 'smooth'
                });
            }
        });
    }
});

// Validation functions
function validateName(input) {
    const nameError = document.getElementById('nameError');
    
    // Required validation
    if (!input.value.trim()) {
        input.classList.add('is-invalid');
        nameError.textContent = 'Name is required';
        return false;
    }
    
    // Check if name contains numbers
    if (/\d/.test(input.value)) {
        input.classList.add('is-invalid');
        nameError.textContent = 'Name should not contain numbers';
        return false;
    } 
    
    // Check min length
    if (input.value.trim().length < 3) {
        input.classList.add('is-invalid');
        nameError.textContent = 'Name should be at least 3 characters';
        return false;
    }
    
    // Valid input
    input.classList.remove('is-invalid');
    input.classList.add('is-valid');
    nameError.textContent = '';
    return true;
}

function validatePhone(input) {
    const phoneError = document.getElementById('phoneError');
    
    // Required validation
    if (!input.value.trim()) {
        input.classList.add('is-invalid');
        phoneError.textContent = 'Phone number is required';
        return false;
    }
    
    // Check if phone contains non-digit characters
    if (!/^\d+$/.test(input.value)) {
        input.classList.add('is-invalid');
        phoneError.textContent = 'Phone number should only contain digits';
        return false;
    }
    
    // Check phone length (assuming Indian number format)
    if (input.value.length !== 10) {
        input.classList.add('is-invalid');
        phoneError.textContent = 'Phone number should be 10 digits';
        return false;
    }
    
    // Valid input
    input.classList.remove('is-invalid');
    input.classList.add('is-valid');
    phoneError.textContent = '';
    return true;
}

function validateEmail(input) {
    const emailError = document.getElementById('emailError');
    
    // Skip validation if empty and not required
    if (!input.value.trim() && !input.required) {
        input.classList.remove('is-invalid');
        input.classList.remove('is-valid');
        return true;
    }
    
    // Email regex pattern
    const emailPattern = /^[a-zA-Z0-9._-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/;
    
    if (!emailPattern.test(input.value)) {
        input.classList.add('is-invalid');
        emailError.textContent = 'Please enter a valid email address';
        return false;
    }
    
    // Valid input
    input.classList.remove('is-invalid');
    input.classList.add('is-valid');
    emailError.textContent = '';
    return true;
}

function validateCheckInDate(input) {
    const checkInError = document.getElementById('checkInError');
    
    // Required validation
    if (!input.value) {
        input.classList.add('is-invalid');
        checkInError.textContent = 'Check-in date is required';
        return false;
    }
    
    // Ensure date is not in the past
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const selectedDate = new Date(input.value);
    
    if (selectedDate < today) {
        input.classList.add('is-invalid');
        checkInError.textContent = 'Check-in date cannot be in the past';
        return false;
    }
    
    // Valid input
    input.classList.remove('is-invalid');
    input.classList.add('is-valid');
    checkInError.textContent = '';
    return true;
}

function validateCheckOutDate(input, checkInValue) {
    const checkOutError = document.getElementById('checkOutError');
    
    // Required validation
    if (!input.value) {
        input.classList.add('is-invalid');
        checkOutError.textContent = 'Check-out date is required';
        return false;
    }
    
    // Check if check-in date is provided
    if (!checkInValue) {
        input.classList.add('is-invalid');
        checkOutError.textContent = 'Please select check-in date first';
        return false;
    }
    
    // Ensure check-out date is after check-in date
    const checkInDate = new Date(checkInValue);
    const checkOutDate = new Date(input.value);
    
    if (checkOutDate <= checkInDate) {
        input.classList.add('is-invalid');
        checkOutError.textContent = 'Check-out date must be after check-in date';
        return false;
    }
    
    // Valid input
    input.classList.remove('is-invalid');
    input.classList.add('is-valid');
    checkOutError.textContent = '';
    return true;
}

function updateCheckOutDateMin(checkInValue, checkOutInput) {
    if (!checkInValue) return;
    
    const checkInDate = new Date(checkInValue);
    checkInDate.setDate(checkInDate.getDate() + 1);
    const minCheckOutDate = checkInDate.toISOString().split('T')[0];
    
    // Set minimum date attribute
    checkOutInput.setAttribute('min', minCheckOutDate);
    
    // If current check-out date is before new minimum, update it
    if (checkOutInput.value && checkOutInput.value < minCheckOutDate) {
        checkOutInput.value = minCheckOutDate;
        validateCheckOutDate(checkOutInput, checkInValue);
    }
}
