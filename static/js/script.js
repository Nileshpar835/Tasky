/**
 * Tasky - Modern Task Manager
 * Production-ready JavaScript for UI interactions
 */

// ============================================
// MODAL MANAGEMENT
// ============================================

function openCreateTaskModal() {
    document.getElementById('createTaskModal').classList.remove('hidden');
    document.getElementById('createTaskModal').classList.add('flex');
    document.getElementById('createTitle').focus();
}

function closeCreateTaskModal() {
    document.getElementById('createTaskModal').classList.add('hidden');
    document.getElementById('createTaskModal').classList.remove('flex');
    document.getElementById('createTaskForm').reset();
}

function openEditTaskModal() {
    document.getElementById('editTaskModal').classList.remove('hidden');
    document.getElementById('editTaskModal').classList.add('flex');
    document.getElementById('editTitle').focus();
}

function closeEditTaskModal() {
    document.getElementById('editTaskModal').classList.add('hidden');
    document.getElementById('editTaskModal').classList.remove('flex');
    document.getElementById('editTaskForm').reset();
}

// Open edit modal with task data
function openEditModal(taskId, title, description, priority, deadline) {
    document.getElementById('editTaskId').value = taskId;
    document.getElementById('editTitle').value = title;
    document.getElementById('editDescription').value = description || '';
    document.getElementById('editPriority').value = priority;
    document.getElementById('editDeadline').value = deadline || '';
    openEditTaskModal();
}

// Close modal on ESC key
document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
        closeCreateTaskModal();
        closeEditTaskModal();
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
    const formData = new FormData(form);
    const data = {
        title: formData.get('title'),
        description: formData.get('description'),
        priority: formData.get('priority'),
        deadline: formData.get('deadline')
    };
    
    // Validate
    if (!data.title || data.title.trim() === '') {
        showToast('Please enter a task title', 'error');
        return;
    }
    
    // Send to backend using traditional route
    fetch('/task/create', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(data)
    })
    .then(response => response.json())
    .then(result => {
        if (result.success) {
            showToast('Task created successfully! 🎉', 'success');
            closeCreateTaskModal();
            setTimeout(() => window.location.reload(), 1000);
        } else {
            throw new Error(result.message || 'Failed to create task');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showToast(error.message || 'Failed to create task', 'error');
    });
}

function submitEditTask(event) {
    event.preventDefault();
    
    const form = document.getElementById('editTaskForm');
    const formData = new FormData(form);
    const taskId = formData.get('task_id');
    const data = {
        title: formData.get('title'),
        description: formData.get('description'),
        priority: formData.get('priority'),
        deadline: formData.get('deadline')
    };
    
    // Validate
    if (!data.title || data.title.trim() === '') {
        showToast('Please enter a task title', 'error');
        return;
    }
    
    // Send to backend using traditional route
    fetch(`/task/edit/${taskId}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(data)
    })
    .then(response => response.json())
    .then(result => {
        if (result.success) {
            showToast('Task updated successfully!', 'success');
            closeEditTaskModal();
            setTimeout(() => window.location.reload(), 1000);
        } else {
            throw new Error(result.message || 'Failed to update task');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showToast(error.message || 'Failed to update task', 'error');
    });
}

function toggleTask(taskId) {
    const taskCard = document.querySelector(`[data-task-id="${taskId}"]`);
    if (!taskCard) return;
    
    const button = taskCard.querySelector('.flex-1 button') || taskCard.querySelector('button[onclick*="toggleTask"]');
    if (!button) return;
    
    const originalHTML = button.innerHTML;
    button.innerHTML = '<svg class="animate-spin w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg>';
    button.disabled = true;
    
    fetch(`/task/toggle/${taskId}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        }
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showToast(data.completed ? 'Task completed! 🎉' : 'Task marked as incomplete', 'success');
            setTimeout(() => window.location.reload(), 1000);
        } else {
            throw new Error(data.message || 'Failed to update task');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showToast('Failed to update task', 'error');
        button.innerHTML = originalHTML;
        button.disabled = false;
    });
}

// ============================================
// DROPDOWN MANAGEMENT
// ============================================

function toggleDropdown(taskId) {
    const dropdown = document.getElementById(`dropdown-${taskId}`);
    if (!dropdown) return;
    
    // Close all other dropdowns
    document.querySelectorAll('[id^="dropdown-"]').forEach(d => {
        if (d !== dropdown) d.classList.add('hidden');
    });
    
    dropdown.classList.toggle('hidden');
}

// Close dropdowns when clicking outside
document.addEventListener('click', function(e) {
    if (!e.target.closest('button[onclick*="toggleDropdown"]') && !e.target.closest('[id^="dropdown-"]')) {
        document.querySelectorAll('[id^="dropdown-"]').forEach(d => d.classList.add('hidden'));
    }
});

// ============================================
// TOAST NOTIFICATIONS
// ============================================

function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `fixed bottom-4 right-4 z-50 max-w-md animate-slide-up`;
    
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
    
    toast.innerHTML = `
        <div class="${bgColors[type]} text-white px-6 py-4 rounded-xl shadow-2xl flex items-center space-x-3">
            <svg class="w-6 h-6 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                ${icons[type]}
            </svg>
            <p class="font-medium">${message}</p>
            <button onclick="this.parentElement.parentElement.remove()" class="ml-4 hover:opacity-75">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/>
                </svg>
            </button>
        </div>
    `;
    
    document.body.appendChild(toast);
    
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateY(20px)';
        setTimeout(() => toast.remove(), 300);
    }, 5000);
}

// ============================================
// MOBILE SIDEBAR
// ============================================
// ============================================
// FORM VALIDATION
// ============================================

document.addEventListener('DOMContentLoaded', function() {
    // Password confirmation validation for registration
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
            
            if (password && password.length < 6) {
                e.preventDefault();
                showToast('Password must be at least 6 characters', 'error');
                return false;
            }
        });
    }
    
    // Password change validation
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
            
            if (newPassword && newPassword.length < 6) {
                e.preventDefault();
                showToast('Password must be at least 6 characters', 'error');
                return false;
            }
        });
    }
});

// ============================================
// ANIMATIONS
// ============================================

// Add animation classes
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

console.log('✅ Tasky UI initialized successfully');

