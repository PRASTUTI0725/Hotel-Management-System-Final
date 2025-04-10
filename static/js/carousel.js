/**
 * Room Image Carousel functionality
 */
document.addEventListener('DOMContentLoaded', function() {
    // Initialize all carousels with data-interval
    document.querySelectorAll('.carousel').forEach(carousel => {
        const interval = carousel.getAttribute('data-interval') || 5000;
        
        // Create Bootstrap carousel instance with custom interval
        const carouselInstance = new bootstrap.Carousel(carousel, {
            interval: parseInt(interval),
            wrap: true,
            touch: true
        });
        
        // Control buttons
        const prevButton = carousel.querySelector('.carousel-control-prev');
        const nextButton = carousel.querySelector('.carousel-control-next');
        
        if (prevButton) {
            prevButton.addEventListener('click', function() {
                carouselInstance.prev();
            });
        }
        
        if (nextButton) {
            nextButton.addEventListener('click', function() {
                carouselInstance.next();
            });
        }
        
        // Pause on hover
        carousel.addEventListener('mouseenter', function() {
            carouselInstance.pause();
        });
        
        carousel.addEventListener('mouseleave', function() {
            carouselInstance.cycle();
        });
        
        // Handle indicator clicks
        const indicators = carousel.querySelectorAll('[data-bs-slide-to]');
        indicators.forEach(indicator => {
            indicator.addEventListener('click', function() {
                const slideIndex = this.getAttribute('data-bs-slide-to');
                carouselInstance.to(parseInt(slideIndex));
            });
        });
    });
});