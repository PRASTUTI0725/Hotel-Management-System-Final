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
            
            // Prevent form submission if validation fails
            if (!isValid) {
                event.preventDefault();
            }
        });
    }
});

// Validation functions
function validateName(input) {
    const nameError = document.getElementById('nameError');
    
    // Check if name contains numbers
    if (/\d/.test(input.value)) {
        input.classList.add('is-invalid');
        nameError.textContent = 'Name should not contain numbers';
        return false;
    } else {
        input.classList.remove('is-invalid');
        nameError.textContent = '';
        return true;
    }
}

function validatePhone(input) {
    const phoneError = document.getElementById('phoneError');
    
    // Check if phone contains non-digit characters
    if (!/^\d*$/.test(input.value)) {
        input.classList.add('is-invalid');
        phoneError.textContent = 'Phone number should only contain digits';
        return false;
    } else {
        input.classList.remove('is-invalid');
        phoneError.textContent = '';
        return true;
    }
}
