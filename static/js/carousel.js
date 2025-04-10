// Carousel configuration
document.addEventListener('DOMContentLoaded', function() {
    const carouselElement = document.getElementById('roomCarousel');
    
    if (carouselElement) {
        // Create a Bootstrap carousel instance
        const carousel = new bootstrap.Carousel(carouselElement, {
            interval: 5000,  // Change slides every 5 seconds
            wrap: true,      // Loop back to first slide
            ride: 'carousel' // Auto-play
        });
        
        // You can add additional event listeners or customizations here
        carouselElement.addEventListener('slide.bs.carousel', function (event) {
            // Actions to take when slide changes
            // console.log('Sliding to index', event.to);
        });
    }
});
