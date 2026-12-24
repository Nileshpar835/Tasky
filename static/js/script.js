/**
 * Tasky - Modern Task Manager
 * Production-ready JavaScript for UI interactions
 */

const MIN_PASSWORD_LENGTH = 8;

function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : '';
}

function toggleTheme() {
    const root = document.documentElement;
    const isDark = root.classList.toggle('dark');
    const theme = isDark ? 'dark' : 'light';
    try { localStorage.setItem('tasky-theme', theme); } catch (_) {}

    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', isDark ? '#0f172a' : '#2563eb');

    // Sync to server if user is authenticated (CSRF token present)
    const csrfToken = getCsrfToken();
    const isAuthed = document.body.dataset.authenticated === 'true';
    if (isAuthed && csrfToken) {
        fetch('/profile/theme', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken,
            },
            body: JSON.stringify({ theme })
        }).catch(() => {});
    }
}

function handleNewTaskClick() {
    if (document.getElementById('createTaskModal')) {
        openCreateTaskModal();
    } else {
        window.location.href = '/task/create';
    }
}

// ============================================
// MODAL MANAGEMENT
// ============================================

function openCreateTaskModal() {
    const modal = document.getElementById('createTaskModal');
    if (!modal) return;
    modal.classList.remove('hidden');
    modal.classList.add('flex');
    document.getElementById('createTitle')?.focus();
}

function closeCreateTaskModal() {
    const modal = document.getElementById('createTaskModal');
    if (!modal) return;
    modal.classList.add('hidden');
    modal.classList.remove('flex');
    document.getElementById('createTaskForm')?.reset();
}

function openEditTaskModal() {
    const modal = document.getElementById('editTaskModal');
    if (!modal) return;
    modal.classList.remove('hidden');
    modal.classList.add('flex');
    document.getElementById('editTitle')?.focus();
}

function closeEditTaskModal() {
    const modal = document.getElementById('editTaskModal');
    if (!modal) return;
    modal.classList.add('hidden');
    modal.classList.remove('flex');
    document.getElementById('editTaskForm')?.reset();
}

// Open edit modal safely from data-* attributes (prevents XSS / quote breakage)
function openEditModalFromButton(button) {
    if (!button) return;
    openEditModal(
        button.dataset.taskId || '',
        button.dataset.taskTitle || '',
        button.dataset.taskDescription || '',
        button.dataset.taskPriority || 'Medium',
        button.dataset.taskDeadline || '',
        button.dataset.taskTags || ''
    );
}

// Open edit modal with task data
function openEditModal(taskId, title, description, priority, deadline, tags) {
    const idField = document.getElementById('editTaskId');
    const titleField = document.getElementById('editTitle');
    const descField = document.getElementById('editDescription');
    const priorityField = document.getElementById('editPriority');
    const deadlineField = document.getElementById('editDeadline');
    const tagsField = document.getElementById('editTags');
    if (!idField || !titleField) return;

    idField.value = taskId;
    titleField.value = title;
    if (descField) descField.value = description || '';
    if (priorityField) priorityField.value = priority || 'Medium';
    if (deadlineField) deadlineField.value = deadline || '';
    if (tagsField) tagsField.value = tags || '';
    openEditTaskModal();
}

// Keyboard shortcuts: Esc closes modals, N opens New Task, / focuses search
document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
        closeCreateTaskModal();
        closeEditTaskModal();
        return;
    }

    const tag = (e.target.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea' || tag === 'select' || e.target.isContentEditable) {
        return;
    }
    if (e.ctrlKey || e.metaKey || e.altKey) return;

    if (e.key === 'n' || e.key === 'N') {
        if (document.getElementById('createTaskModal')) {
            e.preventDefault();
            openCreateTaskModal();
        }
    } else if (e.key === '/') {
        const search = document.getElementById('dashboardSearch');
        if (search) {
            e.preventDefault();
            search.focus();
        }
    }
});

// Close modal when clicking outside
document.getElementById('createTaskModal')?.addEventListener('click', function(e) {
    if (e.target === this) closeCreateTaskModal();
});

document.getElementById('editTaskModal')?.addEventListener('click', function(e) {
    if (e.target === this) closeEditTaskModal();
});

// ============================================
// TASK MANAGEMENT
// ============================================

function submitCreateTask(event) {
    event.preventDefault();

    const form = document.getElementById('createTaskForm');
    if (!form) return;
    const submitBtn = event.currentTarget || form.querySelector('button[type="submit"]');
    const formData = new FormData(form);
    const data = {
        title: formData.get('title'),
        description: formData.get('description'),
        priority: formData.get('priority'),
        deadline: formData.get('deadline'),
        tags: formData.get('tags') || ''
    };

    if (!data.title || data.title.trim() === '') {
        showToast('Please enter a task title', 'error');
        return;
    }

    if (submitBtn) submitBtn.disabled = true;

    fetch('/task/create', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken(),
        },
        body: JSON.stringify(data)
    })
    .then(response => response.json())
    .then(result => {
        if (result.success) {
            closeCreateTaskModal();
            window.location.reload();
        } else {
            throw new Error(result.message || 'Failed to create task');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showToast(error.message || 'Failed to create task', 'error');
        if (submitBtn) submitBtn.disabled = false;
    });
}

function submitEditTask(event) {
    event.preventDefault();

    const form = document.getElementById('editTaskForm');
    if (!form) return;
    const submitBtn = event.currentTarget || form.querySelector('button[type="submit"]');
    const formData = new FormData(form);
    const taskId = formData.get('task_id');
    const data = {
        title: formData.get('title'),
        description: formData.get('description'),
        priority: formData.get('priority'),
        deadline: formData.get('deadline'),
        tags: formData.get('tags') || ''
    };

    if (!data.title || data.title.trim() === '') {
        showToast('Please enter a task title', 'error');
        return;
    }

    if (submitBtn) submitBtn.disabled = true;

    fetch(`/task/edit/${encodeURIComponent(taskId)}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken(),
        },
        body: JSON.stringify(data)
    })
    .then(response => response.json())
    .then(result => {
        if (result.success) {
            closeEditTaskModal();
            window.location.reload();
        } else {
            throw new Error(result.message || 'Failed to update task');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showToast(error.message || 'Failed to update task', 'error');
        if (submitBtn) submitBtn.disabled = false;
    });
}

function toggleTask(taskId) {
    const taskCard = document.querySelector(`[data-task-id="${taskId}"]`);
    if (!taskCard) return;

    const button = taskCard.querySelector('.flex-1 button') || taskCard.querySelector('button[onclick*="toggleTask"]');
    if (!button) return;

    const titleEl = taskCard.querySelector('h3');
    const originalHTML = button.innerHTML;
    const originalClass = button.className;
    const wasCompleted = taskCard.classList.contains('opacity-75');

    button.disabled = true;
    button.innerHTML = '<svg class="animate-spin w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg>';

    fetch(`/task/toggle/${encodeURIComponent(taskId)}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken(),
        }
    })
    .then(response => response.json())
    .then(data => {
        if (!data.success) {
            throw new Error(data.message || 'Failed to update task');
        }

        const completed = Boolean(data.completed);
        taskCard.classList.toggle('opacity-75', completed);
        if (titleEl) {
            titleEl.classList.toggle('line-through', completed);
            titleEl.classList.toggle('text-slate-500', completed);
            titleEl.classList.toggle('dark:text-slate-400', completed);
        }

        if (completed) {
            button.className = 'flex-1 flex items-center justify-center space-x-2 px-4 py-2.5 bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-200 font-medium rounded-xl hover:bg-slate-200 dark:hover:bg-slate-600';
            button.innerHTML = '<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg><span>Undo</span>';
        } else {
            button.className = 'flex-1 flex items-center justify-center space-x-2 px-4 py-2.5 bg-green-600 text-white font-medium rounded-xl hover:bg-green-700 shadow-sm';
            button.innerHTML = '<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg><span>Complete</span>';
        }
        button.disabled = false;

        // Update stat counters in-place if present (zero page reload!)
        if (completed !== wasCompleted) {
            const delta = completed ? 1 : -1;
            const compEl = document.getElementById('stat-completed');
            const pendEl = document.getElementById('stat-pending');
            const overEl = document.getElementById('stat-overdue');
            if (compEl) compEl.textContent = String(Math.max(0, (parseInt(compEl.textContent, 10) || 0) + delta));
            if (pendEl) pendEl.textContent = String(Math.max(0, (parseInt(pendEl.textContent, 10) || 0) - delta));
            if (overEl && taskCard.dataset.overdue === 'true') {
                overEl.textContent = String(Math.max(0, (parseInt(overEl.textContent, 10) || 0) - delta));
            }
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showToast('Failed to update task', 'error');
        button.className = originalClass;
        button.innerHTML = originalHTML;
        button.disabled = false;
    });
}

// ============================================
// BULK ACTIONS
// ============================================

function getSelectedTaskIds() {
    return Array.from(document.querySelectorAll('.task-select:checked')).map(cb => cb.value);
}

function updateBulkSelection() {
    const ids = getSelectedTaskIds();
    const bar = document.getElementById('bulkActionBar');
    const count = document.getElementById('bulkSelectedCount');
    if (!bar || !count) return;
    count.textContent = String(ids.length);
    if (ids.length > 0) {
        bar.classList.remove('hidden');
    } else {
        bar.classList.add('hidden');
    }
}

function clearBulkSelection() {
    document.querySelectorAll('.task-select:checked').forEach(cb => { cb.checked = false; });
    updateBulkSelection();
}

function applyBulkAction(action) {
    const taskIds = getSelectedTaskIds();
    if (!taskIds.length) return;
    if (action === 'delete' && !confirm(`Delete ${taskIds.length} selected task(s)?`)) return;

    fetch('/task/bulk', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken(),
        },
        body: JSON.stringify({ task_ids: taskIds, action })
    })
    .then(response => response.json())
    .then(result => {
        if (result.success) {
            window.location.reload();
        } else {
            throw new Error(result.message || 'Bulk action failed');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showToast(error.message || 'Bulk action failed', 'error');
    });
}

// ============================================
// DROPDOWN MANAGEMENT
// ============================================

function toggleDropdown(taskId) {
    const dropdown = document.getElementById(`dropdown-${taskId}`);
    if (!dropdown) return;

    document.querySelectorAll('[id^="dropdown-"]').forEach(d => {
        if (d !== dropdown) d.classList.add('hidden');
    });

    dropdown.classList.toggle('hidden');
}

document.addEventListener('click', function(e) {
    if (!e.target.closest('button[onclick*="toggleDropdown"]') && !e.target.closest('[id^="dropdown-"]')) {
        document.querySelectorAll('[id^="dropdown-"]').forEach(d => d.classList.add('hidden'));
    }
});

// ============================================
// TOAST NOTIFICATIONS (XSS-safe)
// ============================================

function showToast(message, type = 'info') {
    const bgColors = {
        success: 'bg-green-500',
        error: 'bg-red-500',
        warning: 'bg-yellow-500',
        info: 'bg-blue-500'
    };

    const icons = {
        success: '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/>',
        error: '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2m7-2a9 9 0 11-18 0 9 9 0 0118 0z"/>',
        warning: '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/>',
        info: '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>'
    };

    const safeType = Object.prototype.hasOwnProperty.call(bgColors, type) ? type : 'info';

    const toast = document.createElement('div');
    toast.className = 'fixed bottom-4 right-4 z-50 max-w-md animate-slide-up';

    const box = document.createElement('div');
    box.className = `${bgColors[safeType]} text-white px-6 py-4 rounded-xl shadow-2xl flex items-center space-x-3`;

    const iconWrap = document.createElement('span');
    iconWrap.className = 'w-6 h-6 flex-shrink-0 inline-block';
    iconWrap.innerHTML = `<svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">${icons[safeType]}</svg>`;

    const text = document.createElement('p');
    text.className = 'font-medium';
    text.textContent = String(message ?? '');

    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'ml-4 hover:opacity-75';
    closeBtn.setAttribute('aria-label', 'Close notification');
    closeBtn.innerHTML = '<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>';
    closeBtn.addEventListener('click', () => toast.remove());

    box.appendChild(iconWrap);
    box.appendChild(text);
    box.appendChild(closeBtn);
    toast.appendChild(box);
    document.body.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateY(20px)';
        setTimeout(() => toast.remove(), 300);
    }, 5000);
}

// ============================================
// FORM VALIDATION
// ============================================

document.addEventListener('DOMContentLoaded', function() {
    const registerForm = document.querySelector('form[action*="register"]');
    if (registerForm) {
        registerForm.addEventListener('submit', function(e) {
            const password = document.getElementById('password')?.value;
            const confirmPassword = document.getElementById('confirm_password')?.value;

            if (password !== confirmPassword) {
                e.preventDefault();
                showToast('Passwords do not match', 'error');
                return false;
            }

            if (password && password.length < MIN_PASSWORD_LENGTH) {
                e.preventDefault();
                showToast(`Password must be at least ${MIN_PASSWORD_LENGTH} characters`, 'error');
                return false;
            }
        });
    }

    const passwordChangeForm = document.querySelector('form[action*="change-password"], form[action*="change_password"]');
    if (passwordChangeForm) {
        passwordChangeForm.addEventListener('submit', function(e) {
            const newPassword = document.getElementById('new_password')?.value;
            const confirmPassword = document.getElementById('confirm_password')?.value;

            if (newPassword !== confirmPassword) {
                e.preventDefault();
                showToast('Passwords do not match', 'error');
                return false;
            }

            if (newPassword && newPassword.length < MIN_PASSWORD_LENGTH) {
                e.preventDefault();
                showToast(`Password must be at least ${MIN_PASSWORD_LENGTH} characters`, 'error');
                return false;
            }
        });
    }
});

// ============================================
// ANIMATIONS
// ============================================

const style = document.createElement('style');
style.textContent = `
    @keyframes slide-up {
        from {
            opacity: 0;
            transform: translateY(20px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }

    .animate-slide-up {
        animation: slide-up 0.3s ease-out;
    }

    @supports (backdrop-filter: blur(10px)) {
        .backdrop-blur-sm {
            backdrop-filter: blur(4px);
        }
    }
`;
document.head.appendChild(style);
