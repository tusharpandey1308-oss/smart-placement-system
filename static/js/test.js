// Interactive Test Module JavaScript

document.addEventListener('DOMContentLoaded', function () {
    const testForm = document.getElementById('test-form');
    if (!testForm) return;

    const timerElement = document.getElementById('timer-display');
    const answeredCountEl = document.getElementById('answered-count');
    const totalQuestions = parseInt(testForm.dataset.totalQuestions || '10', 10);
    let timeRemaining = parseInt(testForm.dataset.timeLimit || '600', 10);

    // ----------------------------------------------------
    // 1. Timer Countdown Logic
    // ----------------------------------------------------
    function updateTimerDisplay() {
        const minutes = Math.floor(timeRemaining / 60);
        const seconds = timeRemaining % 60;
        const formattedTime = `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;

        if (timerElement) {
            timerElement.textContent = formattedTime;

            // Visual warning when less than 2 minutes remain
            if (timeRemaining <= 120) {
                const timerBadge = document.getElementById('timer-badge');
                if (timerBadge && !timerBadge.classList.contains('warning')) {
                    timerBadge.classList.add('warning');
                }
            }
        }

        if (timeRemaining <= 0) {
            clearInterval(timerInterval);
            alert('Time is up! Your test answers are being submitted automatically.');
            testForm.submit();
        } else {
            timeRemaining--;
        }
    }

    updateTimerDisplay();
    const timerInterval = setInterval(updateTimerDisplay, 1000);

    // ----------------------------------------------------
    // 2. Track Answered Questions & Update Palette
    // ----------------------------------------------------
    function refreshAnsweredStatus() {
        let answeredCount = 0;
        const questionCards = document.querySelectorAll('.question-box');

        questionCards.forEach((card, index) => {
            const qid = card.dataset.questionId;
            const selectedRadio = card.querySelector(`input[name="q_${qid}"]:checked`);
            const paletteBtns = document.querySelectorAll(`.palette-btn[data-palette-question-id="${qid}"], #palette-btn-${qid}`);

            if (selectedRadio) {
                answeredCount++;
                paletteBtns.forEach(btn => btn.classList.add('answered'));
            } else {
                paletteBtns.forEach(btn => btn.classList.remove('answered'));
            }
        });

        if (answeredCountEl) {
            answeredCountEl.textContent = answeredCount;
        }

        // Update top progress bar
        const progressBar = document.getElementById('test-progress-bar');
        if (progressBar && totalQuestions > 0) {
            const pct = Math.round((answeredCount / totalQuestions) * 100);
            progressBar.style.width = `${pct}%`;
        }

        // Update modal unattempted count
        const modalUnattempted = document.getElementById('modal-unattempted-count');
        if (modalUnattempted) {
            modalUnattempted.textContent = totalQuestions - answeredCount;
        }
    }

    // Attach change listener to all radio buttons
    const radioInputs = testForm.querySelectorAll('.option-input');
    radioInputs.forEach(input => {
        input.addEventListener('change', refreshAnsweredStatus);
    });

    // ----------------------------------------------------
    // 3. Clear Choice Button Logic
    // ----------------------------------------------------
    const clearButtons = document.querySelectorAll('.btn-clear-choice');
    clearButtons.forEach(btn => {
        btn.addEventListener('click', function () {
            const qid = this.dataset.questionId;
            const radios = testForm.querySelectorAll(`input[name="q_${qid}"]`);
            radios.forEach(radio => {
                radio.checked = false;
            });
            refreshAnsweredStatus();
        });
    });

    // Initial check on page load
    refreshAnsweredStatus();

    // Prevent accidental page leave
    let isSubmitting = false;
    testForm.addEventListener('submit', function () {
        isSubmitting = true;
    });

    const modalSubmitBtn = document.getElementById('modal-submit-btn');
    if (modalSubmitBtn) {
        modalSubmitBtn.addEventListener('click', function () {
            isSubmitting = true;
        });
    }

    window.addEventListener('beforeunload', function (e) {
        if (!isSubmitting && timeRemaining > 0) {
            e.preventDefault();
            e.returnValue = 'Your test is still in progress. Leaving this page will discard your answers!';
        }
    });
});
