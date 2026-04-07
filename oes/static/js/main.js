
document.addEventListener('DOMContentLoaded', () => {
    // Theme Toggle
    const themeToggle = document.getElementById('theme-toggle');
    const body = document.body;
    const icon = themeToggle ? themeToggle.querySelector('i') : null;

    if (themeToggle) {
        // Load saved theme
        const savedTheme = localStorage.getItem('theme') || 'light-mode';
        body.className = savedTheme;
        updateIcon(savedTheme === 'dark-mode');

        themeToggle.addEventListener('click', () => {
            const isDarkMode = body.classList.toggle('dark-mode');
            body.classList.toggle('light-mode', !isDarkMode);
            const currentTheme = isDarkMode ? 'dark-mode' : 'light-mode';
            localStorage.setItem('theme', currentTheme);
            updateIcon(isDarkMode);
        });
    }

    function updateIcon(isDarkMode) {
        if (icon) {
            icon.className = isDarkMode ? 'fas fa-sun' : 'fas fa-moon';
        }
    }

    // Password Visibility Toggle
    const togglePasswords = document.querySelectorAll('.toggle-password');
    togglePasswords.forEach(icon => {
        icon.addEventListener('click', () => {
            const targetId = icon.getAttribute('data-target');
            const input = document.getElementById(targetId);
            if (input) {
                if (input.type === 'password') {
                    input.type = 'text';
                    icon.classList.replace('fa-eye', 'fa-eye-slash');
                } else {
                    input.type = 'password';
                    icon.classList.replace('fa-eye-slash', 'fa-eye');
                }
            }
        });
    });

    // Exam Page Security
    const examPage = document.querySelector('.exam-page');
    if (examPage) {
        let strikeCount = 0;
        const maxStrikes = 3;
        const strikeEl = document.getElementById('strike-counter');

        const addStrike = (reason) => {
            strikeCount++;
            if (strikeEl) strikeEl.textContent = `${strikeCount} / ${maxStrikes}`;
            
            showToast(`Security Alert: ${reason} detected! Strike ${strikeCount}/${maxStrikes}`, 'error');
            
            if (strikeCount >= maxStrikes) {
                showToast('Maximum strikes reached. Auto-submitting exam...', 'error');
                setTimeout(() => {
                    document.getElementById('exam-form').submit();
                }, 2000);
            }
        };

        // Fullscreen mode
        const startBtn = document.getElementById('start-exam-btn');
        if (startBtn) {
            startBtn.addEventListener('click', () => {
                document.documentElement.requestFullscreen().catch(err => {
                    console.log(`Error attempting to enable full-screen mode: ${err.message}`);
                });
                document.getElementById('exam-pre-screen').style.display = 'none';
                document.getElementById('exam-questions').style.display = 'block';
                startTimer();
            });
        }

        // Detect Fullscreen Exit
        document.addEventListener('fullscreenchange', () => {
            if (!document.fullscreenElement && document.getElementById('exam-questions').style.display === 'block') {
                addStrike('Exiting Fullscreen');
            }
        });

        // Tab Switch Detection
        document.addEventListener('visibilitychange', () => {
            if (document.visibilityState === 'hidden' && document.getElementById('exam-questions').style.display === 'block') {
                addStrike('Tab Switching');
            }
        });

        // Disable Copy-Paste & Right Click
        document.addEventListener('contextmenu', (e) => e.preventDefault());
        document.addEventListener('copy', (e) => e.preventDefault());
        document.addEventListener('paste', (e) => e.preventDefault());
    }

    // Timer Logic
    function startTimer() {
        const timerElement = document.getElementById('timer');
        if (!timerElement) return;

        let totalSeconds = parseInt(timerElement.dataset.time) * 60;
        
        const updateTimer = () => {
            const minutes = Math.floor(totalSeconds / 60);
            const seconds = totalSeconds % 60;
            timerElement.textContent = `${minutes}:${seconds < 10 ? '0' : ''}${seconds}`;

            // Color changes
            if (totalSeconds < 60) {
                timerElement.className = 'timer-red';
            } else if (totalSeconds < 300) {
                timerElement.className = 'timer-yellow';
            } else {
                timerElement.className = 'timer-green';
            }

            if (totalSeconds <= 0) {
                clearInterval(timerInterval);
                showToast('Time is up! Auto-submitting...', 'error');
                document.getElementById('exam-form').submit();
            }
            totalSeconds--;
        };

        const timerInterval = setInterval(updateTimer, 1000);
        updateTimer();
    }
});

// Toast notification function
function showToast(message, type = 'success') {
    const toast = document.createElement('div');
    toast.className = `alert ${type} glass toast`;
    toast.style.position = 'fixed';
    toast.style.bottom = '20px';
    toast.style.right = '20px';
    toast.style.zIndex = '10000';
    toast.textContent = message;
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
}
