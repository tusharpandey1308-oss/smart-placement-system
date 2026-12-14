// Main Javascript for Smart Placement Preparation & Skill Assessment System

document.addEventListener('DOMContentLoaded', function () {
    // 1. Theme Toggle Initialization
    initTheme();

    // 2. Auto-dismiss flash alerts after 5 seconds
    const alerts = document.querySelectorAll('.alert-dismissible');
    alerts.forEach(function (alert) {
        setTimeout(function () {
            try {
                const bsAlert = new bootstrap.Alert(alert);
                bsAlert.close();
            } catch (e) {
                // Ignore if already closed
            }
        }, 5000);
    });

    // 3. Initialize Bootstrap tooltips if any
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });

    // 4. Confirm Delete Handlers
    const deleteButtons = document.querySelectorAll('.btn-confirm-delete');
    deleteButtons.forEach(button => {
        button.addEventListener('click', function (e) {
            if (!confirm('Are you sure you want to delete this item? This action cannot be undone.')) {
                e.preventDefault();
            }
        });
    });

    // 5. Password Visibility Toggle Handlers
    const passwordToggles = document.querySelectorAll('.btn-toggle-password');
    passwordToggles.forEach(btn => {
        btn.addEventListener('click', function () {
            const targetId = this.getAttribute('data-target');
            const input = document.getElementById(targetId);
            const icon = this.querySelector('i');
            if (!input) return;

            if (input.type === 'password') {
                input.type = 'text';
                if (icon) icon.className = 'bi bi-eye-slash';
                this.setAttribute('aria-label', 'Hide password');
            } else {
                input.type = 'password';
                if (icon) icon.className = 'bi bi-eye';
                this.setAttribute('aria-label', 'Show password');
            }
        });
    });
});

// ========================================================
// Theme Toggle Management (Light / Dark Mode)
// ========================================================
function initTheme() {
    var savedTheme = 'light';
    try {
        var stored = localStorage.getItem('smartplacement_theme');
        if (stored === 'dark' || stored === 'light') {
            savedTheme = stored;
        }
    } catch (e) {}

    document.documentElement.setAttribute('data-bs-theme', savedTheme);
    applyThemeUI(savedTheme);

    const toggleBtn = document.getElementById('themeToggle');
    if (toggleBtn) {
        toggleBtn.addEventListener('click', function () {
            const currentTheme = document.documentElement.getAttribute('data-bs-theme') || 'light';
            const nextTheme = currentTheme === 'dark' ? 'light' : 'dark';

            try {
                localStorage.setItem('smartplacement_theme', nextTheme);
            } catch (e) {}
            document.documentElement.setAttribute('data-bs-theme', nextTheme);
            applyThemeUI(nextTheme);

            // Notify dynamic components (like Chart.js) that theme has changed
            window.dispatchEvent(new CustomEvent('themeChanged', { detail: { theme: nextTheme } }));
        });
    }
}

function applyThemeUI(theme) {
    const themeIcon = document.getElementById('themeIcon');
    const themeText = document.getElementById('themeText');

    if (theme === 'dark') {
        if (themeIcon) {
            themeIcon.className = 'bi bi-sun-fill text-warning';
        }
        if (themeText) {
            themeText.textContent = 'Light';
        }
    } else {
        if (themeIcon) {
            themeIcon.className = 'bi bi-moon-stars-fill text-primary';
        }
        if (themeText) {
            themeText.textContent = 'Dark';
        }
    }
}
