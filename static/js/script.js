/**
 * Task Manager - JavaScript
 * Features: Dark Mode, AJAX Updates, Animations
 */

// ========== Dark Mode Toggle ==========
document.addEventListener('DOMContentLoaded', function() {
    // Initialize theme from localStorage or user preference
    const savedTheme = localStorage.getItem('theme') || 'light';
    setTheme(savedTheme);
    
    // Theme toggle button
    const themeToggle = document.getElementById('themeToggle');
    if (themeToggle) {
        themeToggle.addEventListener('click', function() {
            const currentTheme = document.documentElement.getAttribute('data-theme');
            const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
            setTheme(newTheme);
        });
    }
});

/**
 * Set theme and save to localStorage
 */
function setTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('theme', theme);
    
    // Update icon
    const themeIcon = document.querySelector('.theme-icon');
    if (themeIcon) {
        if (theme === 'dark') {
            themeIcon.classList.remove('bi-moon-fill');
            themeIcon.classList.add('bi-sun-fill');
        } else {
            themeIcon.classList.remove('bi-sun-fill');
            themeIcon.classList.add('bi-moon-fill');
        }
    }
}

// ========== Task Toggle (AJAX) ==========
/**
 * Toggle task completion status without page reload
 */
function toggleTask(taskId) {
    const taskCard = document.querySelector(`[data-task-id="${taskId}"]`);
    
    if (!taskCard) {
        console.error('Task card not found');
        return;
    }
    
    // Show loading state - find the button (either complete or incomplete button)
    const button = taskCard.querySelector('.task-footer button');
    
    if (!button) {
        console.error('Button not found in task footer');
        return;
    }
    
    const originalHTML = button.innerHTML;
    const originalClass = button.className;
    button.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Updating...';
    button.disabled = true;
    
    // Send AJAX request
    fetch(`/task/toggle/${taskId}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        }
    })
    .then(response => response.json())
    .then(data => {
        console.log('Toggle task response:', data);
        
        if (data.success) {
            // Update UI
            if (data.completed) {
                // Task completed - keep it visible but mark as completed
                showNotification('Task completed! 🎉', 'success');
                
                // Add completed class to show visual difference
                taskCard.classList.add('completed');
                
                // Update task title to show strikethrough
                const taskTitle = taskCard.querySelector('.task-title');
                if (taskTitle && !taskTitle.style.textDecoration) {
                    taskTitle.style.textDecoration = 'line-through';
                }
                
                // Update task footer to show undo button
                const taskFooter = taskCard.querySelector('.task-footer');
                if (taskFooter) {
                    taskFooter.innerHTML = `
                        <button class="btn btn-sm btn-outline-secondary w-100" onclick="toggleTask('${taskId}')">
                            <i class="bi bi-arrow-counterclockwise"></i> Mark Incomplete
                        </button>
                    `;
                }
                
                // Update statistics after a short delay
                setTimeout(() => {
                    window.location.reload();
                }, 1500);
            } else {
                // Task marked as incomplete
                taskCard.classList.remove('completed');
                
                // Remove strikethrough from title
                const taskTitle = taskCard.querySelector('.task-title');
                if (taskTitle) {
                    taskTitle.style.textDecoration = 'none';
                }
                
                // Restore the complete button
                const taskFooter = taskCard.querySelector('.task-footer');
                if (taskFooter) {
                    taskFooter.innerHTML = `
                        <button class="btn btn-sm btn-toggle-complete" onclick="toggleTask('${taskId}')">
                            <i class="bi bi-check-circle"></i> Mark Complete
                        </button>
                    `;
                }
                
                showNotification('Task marked as incomplete', 'info');
                
                // Reload to update statistics
                setTimeout(() => {
                    window.location.reload();
                }, 1500);
            }
        } else {
            throw new Error(data.message || 'Failed to update task');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showNotification('Failed to update task. Please try again.', 'danger');
        
        // Restore button to original state
        const currentButton = taskCard.querySelector('.task-footer button');
        if (currentButton) {
            currentButton.innerHTML = originalHTML;
            currentButton.disabled = false;
        }
    });
}

// ========== Notifications ==========
/**
 * Show notification toast
 */
function showNotification(message, type = 'info') {
    // Create notification element
    const notification = document.createElement('div');
    notification.className = `alert alert-${type} alert-dismissible fade show position-fixed top-0 end-0 m-3`;
    notification.style.zIndex = '9999';
    notification.style.maxWidth = '350px';
    notification.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    // Add to page
    document.body.appendChild(notification);
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        notification.classList.remove('show');
        setTimeout(() => notification.remove(), 150);
    }, 5000);
}

// ========== Form Validation ==========
document.addEventListener('DOMContentLoaded', function() {
    // Password confirmation validation
    const passwordForm = document.querySelector('form[action*="change-password"]');
    if (passwordForm) {
        passwordForm.addEventListener('submit', function(e) {
            const newPassword = document.getElementById('new_password').value;
            const confirmPassword = document.getElementById('confirm_password').value;
            
            if (newPassword !== confirmPassword) {
                e.preventDefault();
                showNotification('Passwords do not match', 'danger');
            }
        });
    }
    
    // Registration form validation
    const registerForm = document.querySelector('form[action*="register"]');
    if (registerForm) {
        registerForm.addEventListener('submit', function(e) {
            const password = document.getElementById('password').value;
            const confirmPassword = document.getElementById('confirm_password').value;
            
            if (password !== confirmPassword) {
                e.preventDefault();
                showNotification('Passwords do not match', 'danger');
                return;
            }
            
            if (password.length < 6) {
                e.preventDefault();
                showNotification('Password must be at least 6 characters', 'danger');
                return;
            }
        });
    }
});

// ========== Search Debouncing ==========
let searchTimeout;
const searchInput = document.querySelector('input[name="search"]');

if (searchInput) {
    searchInput.addEventListener('input', function() {
        clearTimeout(searchTimeout);
        searchTimeout = setTimeout(() => {
            // Auto-submit search form after 500ms of no typing
            const form = this.closest('form');
            if (form && this.value.length > 2) {
                form.submit();
            }
        }, 500);
    });
}

// ========== Smooth Scroll ==========
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function(e) {
        const href = this.getAttribute('href');
        if (href !== '#' && href !== '') {
            e.preventDefault();
            const target = document.querySelector(href);
            if (target) {
                target.scrollIntoView({
                    behavior: 'smooth',
                    block: 'start'
                });
            }
        }
    });
});

// ========== Auto-hide Alerts ==========
document.addEventListener('DOMContentLoaded', function() {
    const alerts = document.querySelectorAll('.alert:not(.alert-permanent)');
    alerts.forEach(alert => {
        setTimeout(() => {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        }, 5000);
    });
});

// ========== Task Card Animations ==========
document.addEventListener('DOMContentLoaded', function() {
    const taskCards = document.querySelectorAll('.task-card');
    
    // Animate cards on load
    taskCards.forEach((card, index) => {
        card.style.opacity = '0';
        card.style.transform = 'translateY(20px)';
        
        setTimeout(() => {
            card.style.transition = 'all 0.5s ease';
            card.style.opacity = '1';
            card.style.transform = 'translateY(0)';
        }, index * 100);
    });
});

// ========== Confirm Delete ==========
document.addEventListener('DOMContentLoaded', function() {
    const deleteForms = document.querySelectorAll('form[action*="delete"]');
    
    deleteForms.forEach(form => {
        form.addEventListener('submit', function(e) {
            if (!confirm('Are you sure you want to delete this task?')) {
                e.preventDefault();
            }
        });
    });
});

// ========== Deadline Validation ==========
document.addEventListener('DOMContentLoaded', function() {
    const deadlineInputs = document.querySelectorAll('input[type="date"][name="deadline"]');
    
    deadlineInputs.forEach(input => {
        // Set minimum date to today
        const today = new Date().toISOString().split('T')[0];
        input.setAttribute('min', today);
        
        // Validate on change
        input.addEventListener('change', function() {
            const selectedDate = new Date(this.value);
            const todayDate = new Date(today);
            
            if (selectedDate < todayDate) {
                showNotification('Deadline cannot be in the past', 'warning');
                this.value = '';
            }
        });
    });
});

// ========== Character Counter ==========
document.addEventListener('DOMContentLoaded', function() {
    const textareas = document.querySelectorAll('textarea[maxlength]');
    
    textareas.forEach(textarea => {
        const maxLength = textarea.getAttribute('maxlength');
        if (maxLength) {
            const counter = document.createElement('small');
            counter.className = 'form-text text-muted';
            counter.textContent = `0 / ${maxLength} characters`;
            textarea.parentNode.appendChild(counter);
            
            textarea.addEventListener('input', function() {
                const length = this.value.length;
                counter.textContent = `${length} / ${maxLength} characters`;
                
                if (length > maxLength * 0.9) {
                    counter.classList.add('text-warning');
                } else {
                    counter.classList.remove('text-warning');
                }
            });
        }
    });
});

// ========== Loading State for Forms ==========
document.addEventListener('DOMContentLoaded', function() {
    const forms = document.querySelectorAll('form');
    
    forms.forEach(form => {
        form.addEventListener('submit', function() {
            const submitBtn = this.querySelector('button[type="submit"]');
            if (submitBtn && !submitBtn.disabled) {
                const originalText = submitBtn.innerHTML;
                submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Loading...';
                submitBtn.disabled = true;
                
                // Re-enable after 5 seconds as fallback
                setTimeout(() => {
                    submitBtn.innerHTML = originalText;
                    submitBtn.disabled = false;
                }, 5000);
            }
        });
    });
});

// ========== Priority Color Preview ==========
document.addEventListener('DOMContentLoaded', function() {
    const prioritySelect = document.getElementById('priority');
    
    if (prioritySelect) {
        const updatePriorityColor = () => {
            const value = prioritySelect.value.toLowerCase();
            prioritySelect.className = 'form-select';
            
            if (value === 'high') {
                prioritySelect.style.borderColor = '#dc3545';
            } else if (value === 'medium') {
                prioritySelect.style.borderColor = '#ffc107';
            } else if (value === 'low') {
                prioritySelect.style.borderColor = '#0dcaf0';
            }
        };
        
        prioritySelect.addEventListener('change', updatePriorityColor);
        updatePriorityColor(); // Initial call
    }
});

// ========== Statistics Animation ==========
document.addEventListener('DOMContentLoaded', function() {
    const statCards = document.querySelectorAll('.stat-card h3');
    
    statCards.forEach(stat => {
        const finalValue = parseInt(stat.textContent);
        let currentValue = 0;
        const increment = Math.ceil(finalValue / 20);
        const duration = 1000;
        const stepTime = duration / 20;
        
        const timer = setInterval(() => {
            currentValue += increment;
            if (currentValue >= finalValue) {
                currentValue = finalValue;
                clearInterval(timer);
            }
            stat.textContent = currentValue;
        }, stepTime);
    });
});

// ========== Keyboard Shortcuts ==========
document.addEventListener('keydown', function(e) {
    // Ctrl/Cmd + K: Focus search
    if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault();
        const searchInput = document.querySelector('input[name="search"]');
        if (searchInput) {
            searchInput.focus();
        }
    }
    
    // Ctrl/Cmd + N: New task (on dashboard)
    if ((e.ctrlKey || e.metaKey) && e.key === 'n' && window.location.pathname === '/dashboard') {
        e.preventDefault();
        window.location.href = '/task/create';
    }
    
    // ESC: Close modals/dropdowns
    if (e.key === 'Escape') {
        const dropdowns = document.querySelectorAll('.dropdown-menu.show');
        dropdowns.forEach(dropdown => {
            const bsDropdown = bootstrap.Dropdown.getInstance(dropdown);
            if (bsDropdown) {
                bsDropdown.hide();
            }
        });
    }
});

// ========== Tooltip Initialization ==========
document.addEventListener('DOMContentLoaded', function() {
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function(tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
});

// ========== Console Welcome Message ==========
console.log('%c⚡ Task Manager', 'color: #0d6efd; font-size: 24px; font-weight: bold;');
console.log('%c Built with Flask, MongoDB, and ❤️', 'color: #6c757d; font-size: 12px;');
console.log('%c Happy task managing! 🚀', 'color: #198754; font-size: 14px;');

// ========== Touch Device Enhancements ==========
// Detect touch device and improve touch interactions
if ('ontouchstart' in window || navigator.maxTouchPoints > 0) {
    document.body.classList.add('touch-device');
    
    // Add touch-friendly tap targets
    document.addEventListener('DOMContentLoaded', function() {
        const style = document.createElement('style');
        style.textContent = `
            .touch-device .btn {
                min-height: 44px;
                padding: 0.75rem 1.5rem;
            }
            
            .touch-device .task-card {
                cursor: default;
            }
            
            .touch-device .nav-link {
                min-height: 44px;
            }
            
            .touch-device .dropdown-toggle {
                min-height: 44px;
                padding: 0.75rem 1rem;
            }
        `;
        document.head.appendChild(style);
    });
}

// ========== Priority Select Enhancement ==========
/**
 * Add dynamic styling to priority dropdown based on selection
 */
document.addEventListener('DOMContentLoaded', function() {
    const prioritySelects = document.querySelectorAll('.priority-select');
    
    prioritySelects.forEach(select => {
        // Set initial border color
        updatePriorityBorder(select);
        
        // Update border color on change
        select.addEventListener('change', function() {
            updatePriorityBorder(this);
            
            // Add subtle animation
            this.style.transform = 'scale(1.02)';
            setTimeout(() => {
                this.style.transform = 'scale(1)';
            }, 200);
        });
        
        // Add hover effect enhancement
        select.addEventListener('mouseenter', function() {
            this.style.transition = 'all 0.3s ease';
        });
    });
});

/**
 * Update priority select border color based on selected priority
 */
function updatePriorityBorder(selectElement) {
    const selectedOption = selectElement.options[selectElement.selectedIndex];
    const priority = selectedOption.getAttribute('data-priority');
    
    // Remove existing priority classes
    selectElement.classList.remove('priority-border-low', 'priority-border-medium', 'priority-border-high');
    
    // Add new priority class
    if (priority) {
        selectElement.classList.add(`priority-border-${priority}`);
        
        // Check if dark mode is active
        const isDarkMode = document.documentElement.getAttribute('data-theme') === 'dark';
        
        // Set border color based on priority (black and white theme)
        switch(priority) {
            case 'low':
                selectElement.style.borderColor = isDarkMode ? 'rgba(150, 150, 150, 0.8)' : 'rgba(200, 200, 200, 0.8)';
                selectElement.style.borderWidth = '2px';
                break;
            case 'medium':
                selectElement.style.borderColor = isDarkMode ? 'rgba(180, 180, 180, 0.8)' : 'rgba(100, 100, 100, 0.8)';
                selectElement.style.borderWidth = '2px';
                break;
            case 'high':
                selectElement.style.borderColor = isDarkMode ? 'rgba(255, 255, 255, 0.8)' : 'rgba(0, 0, 0, 0.8)';
                selectElement.style.borderWidth = '2px';
                break;
        }
    }
}

// ========== Task Modal Functions ==========
/**
 * Submit create task form via AJAX
 */
function submitCreateTask(event) {
    const form = document.getElementById('createTaskForm');
    const formData = new FormData(form);
    
    // Get submit button
    const submitBtn = event ? event.target : document.querySelector('#createTaskModal .btn-primary');
    const originalHTML = submitBtn.innerHTML;
    submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Creating...';
    submitBtn.disabled = true;
    
    // Convert FormData to JSON
    const data = {};
    formData.forEach((value, key) => {
        data[key] = value;
    });
    
    console.log('Creating task with data:', data);
    
    // Send AJAX request
    fetch('/task/create', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(data)
    })
    .then(response => response.json())
    .then(result => {
        console.log('Create task response:', result);
        
        if (result.success) {
            showNotification('Task created successfully! 🎉', 'success');
            
            // Close modal
            const modal = bootstrap.Modal.getInstance(document.getElementById('createTaskModal'));
            modal.hide();
            
            // Reset form
            form.reset();
            
            // Reload page to show new task
            setTimeout(() => {
                window.location.reload();
            }, 1000);
        } else {
            showNotification(result.message || 'Failed to create task', 'danger');
            submitBtn.innerHTML = originalHTML;
            submitBtn.disabled = false;
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showNotification('Failed to create task. Please try again.', 'danger');
        submitBtn.innerHTML = originalHTML;
        submitBtn.disabled = false;
    });
}

/**
 * Open edit modal with task data from data attributes
 */
function openEditModalFromData(element) {
    const taskId = element.getAttribute('data-task-id');
    const title = element.getAttribute('data-task-title');
    const description = element.getAttribute('data-task-description');
    const priority = element.getAttribute('data-task-priority');
    const deadline = element.getAttribute('data-task-deadline');
    
    openEditModal(taskId, title, description, priority, deadline);
}

/**
 * Open edit modal with task data
 */
function openEditModal(taskId, title, description, priority, deadline) {
    // Set form values
    document.getElementById('editTaskId').value = taskId;
    document.getElementById('editTitle').value = title;
    document.getElementById('editDescription').value = description || '';
    document.getElementById('editPriority').value = priority;
    document.getElementById('editDeadline').value = deadline || '';
    
    // Trigger priority border update
    const prioritySelect = document.getElementById('editPriority');
    updatePriorityBorder(prioritySelect);
    
    // Show modal
    const modal = new bootstrap.Modal(document.getElementById('editTaskModal'));
    modal.show();
}

/**
 * Submit edit task form via AJAX
 */
function submitEditTask(event) {
    const form = document.getElementById('editTaskForm');
    const formData = new FormData(form);
    const taskId = document.getElementById('editTaskId').value;
    
    // Get submit button
    const submitBtn = event ? event.target : document.querySelector('#editTaskModal .btn-primary');
    const originalHTML = submitBtn.innerHTML;
    submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Updating...';
    submitBtn.disabled = true;
    
    // Convert FormData to JSON
    const data = {};
    formData.forEach((value, key) => {
        if (key !== 'task_id') {
            data[key] = value;
        }
    });
    
    console.log('Updating task', taskId, 'with data:', data);
    
    // Send AJAX request
    fetch(`/task/edit/${taskId}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(data)
    })
    .then(response => response.json())
    .then(result => {
        console.log('Edit task response:', result);
        
        if (result.success) {
            showNotification('Task updated successfully! ✓', 'success');
            
            // Close modal
            const modal = bootstrap.Modal.getInstance(document.getElementById('editTaskModal'));
            modal.hide();
            
            // Reload page to show updated task
            setTimeout(() => {
                window.location.reload();
            }, 1000);
        } else {
            showNotification(result.message || 'Failed to update task', 'danger');
            submitBtn.innerHTML = originalHTML;
            submitBtn.disabled = false;
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showNotification('Failed to update task. Please try again.', 'danger');
        submitBtn.innerHTML = originalHTML;
        submitBtn.disabled = false;
    });
}
