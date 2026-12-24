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
    if (typeof setPickerTags === 'function') setPickerTags('create', []);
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
    if (typeof setPickerTags === 'function') setPickerTags('edit', []);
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
        button.dataset.taskTags || '',
        button.dataset.taskRecurrence || 'none'
    );
}

// Open edit modal with task data
function openEditModal(taskId, title, description, priority, deadline, tags, recurrence) {
    const idField = document.getElementById('editTaskId');
    const titleField = document.getElementById('editTitle');
    const descField = document.getElementById('editDescription');
    const priorityField = document.getElementById('editPriority');
    const deadlineField = document.getElementById('editDeadline');
    const tagsField = document.getElementById('editTags');
    const recurrenceField = document.getElementById('editRecurrence');
    if (!idField || !titleField) return;

    idField.value = taskId;
    titleField.value = title;
    if (descField) descField.value = description || '';
    if (priorityField) priorityField.value = priority || 'Medium';
    if (deadlineField) deadlineField.value = deadline || '';
    if (recurrenceField) recurrenceField.value = recurrence || 'none';
    if (tagsField) tagsField.value = tags || '';
    if (typeof setPickerTags === 'function') setPickerTags('edit', tags || '');
    openEditTaskModal();
}

// Keyboard shortcuts: Ctrl+K palette, Esc closes modals, N new task, / search, ? help
document.addEventListener('keydown', function(e) {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        openCommandPalette();
        return;
    }

    if (e.key === 'Escape') {
        closeCreateTaskModal();
        closeEditTaskModal();
        closeCommandPalette();
        closeShortcutsModal();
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
    } else if (e.key === '?') {
        e.preventDefault();
        openShortcutsModal();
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

function parseJsonResponse(response) {
    const contentType = response.headers.get('content-type') || '';
    if (!contentType.includes('application/json')) {
        if (response.status === 429) {
            throw new Error('Too many requests. Please slow down and try again.');
        }
        if (response.status === 401 || response.redirected) {
            throw new Error('Session expired. Please log in again.');
        }
        throw new Error(`Request failed (${response.status}). Please refresh and try again.`);
    }
    return response.json();
}

function ensureEmptyStateIfNeeded() {
    const grid = document.getElementById('tasksGrid');
    if (!grid || grid.querySelector('[data-task-id]')) return;
    const empty = document.createElement('div');
    empty.id = 'emptyState';
    empty.className = 'bg-white dark:bg-slate-800 rounded-xl shadow-sm border border-slate-200 dark:border-slate-700 p-12 text-center';
    empty.innerHTML = `
        <div class="w-20 h-20 bg-slate-100 dark:bg-slate-700 rounded-full flex items-center justify-center mx-auto mb-4">
            <svg class="w-10 h-10 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M20 13V6a2 2 0 00-2-2H6a2 2 0 00-2 2v7m16 0v5a2 2 0 01-2 2H6a2 2 0 01-2-2v-5m16 0h-2.586a1 1 0 00-.707.293l-2.414 2.414a1 1 0 01-.707.293h-3.172a1 1 0 01-.707-.293l-2.414-2.414A1 1 0 006.586 13H4"/>
            </svg>
        </div>
        <h3 class="text-2xl font-bold text-slate-800 dark:text-slate-100 mb-2">No tasks found</h3>
        <p class="text-slate-600 dark:text-slate-400 mb-6">Try adjusting your filters or create a new task</p>
        <button type="button" onclick="openCreateTaskModal()"
                class="inline-flex items-center space-x-2 px-6 py-3 bg-blue-600 text-white font-medium rounded-xl hover:bg-blue-700 shadow-lg">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/>
            </svg>
            <span>Create Task</span>
        </button>
    `;
    grid.replaceWith(empty);
}

function addTagsToFilterBar(tags) {
    if (!tags || !tags.length) return;
    const bar = document.getElementById('tagFilterBar');
    if (!bar) return;
    const existing = new Set(
        Array.from(bar.querySelectorAll('a')).map(a => a.textContent.replace(/^#/, '').trim().toLowerCase())
    );
    tags.forEach(tag => {
        const lower = String(tag).trim().toLowerCase();
        if (!lower) return;
        if (typeof _availableTags !== 'undefined') _availableTags.add(lower);
        if (existing.has(lower)) return;
        existing.add(lower);
        const link = document.createElement('a');
        link.href = `/dashboard?tag=${encodeURIComponent(lower)}`;
        link.className = 'px-2.5 py-1 rounded-full text-xs font-medium bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-600';
        link.textContent = `#${lower}`;
        bar.appendChild(link);
    });
}

function adjustStat(id, delta) {
    const el = document.getElementById(id);
    if (!el || !delta) return;
    const current = parseInt(el.textContent, 10) || 0;
    el.textContent = String(Math.max(0, current + delta));
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = String(text ?? '');
    return div.innerHTML;
}

function priorityBadgeClasses(priority) {
    if (priority === 'High') return 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300';
    if (priority === 'Medium') return 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/40 dark:text-yellow-300';
    return 'bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-300';
}

function isDeadlineOverdue(deadlineIso) {
    if (!deadlineIso) return false;
    const todayIso = new Date().toISOString().slice(0, 10);
    return deadlineIso < todayIso;
}

function buildTaskCard(task) {
    const card = document.createElement('div');
    const overdue = !task.completed && isDeadlineOverdue(task.deadline);
    card.dataset.taskId = task.id;
    card.dataset.overdue = overdue ? 'true' : 'false';
    card.className = `bg-white dark:bg-slate-800 rounded-xl shadow-sm border border-slate-200 dark:border-slate-700 p-5 sm:p-6 hover:shadow-md transition${task.completed ? ' opacity-75' : ''}`;

    const tagsHtml = (task.tags && task.tags.length)
        ? `<div class="task-tags flex flex-wrap gap-1.5 mb-3">${task.tags.map(t =>
            `<a href="/dashboard?tag=${encodeURIComponent(t)}" class="px-2 py-0.5 rounded-full text-xs font-medium bg-blue-50 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300">#${escapeHtml(t)}</a>`
          ).join('')}</div>`
        : '';

    const deadlineHtml = task.deadline
        ? `<div class="task-deadline flex items-center space-x-2 text-sm mb-4 ${overdue ? 'text-red-600 dark:text-red-400' : 'text-slate-500 dark:text-slate-400'}">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z"/></svg>
            <span>${escapeHtml(task.deadline_label || task.deadline)}</span>
            ${overdue ? '<span class="px-2 py-0.5 bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300 rounded-full text-xs font-semibold">Overdue</span>' : ''}
           </div>`
        : '';

    const descHtml = task.description
        ? `<p class="text-sm text-slate-600 dark:text-slate-300 line-clamp-2">${escapeHtml(task.description)}</p>`
        : '';

    const safeId = escapeHtml(task.id);
    const csrf = escapeHtml(getCsrfToken());

    card.innerHTML = `
        <div class="flex items-start justify-between mb-3">
            <div class="flex items-center gap-2.5">
                <input type="checkbox" class="task-select h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                       value="${safeId}" onchange="updateBulkSelection()" aria-label="Select task">
                <span class="priority-badge px-3 py-1 rounded-lg text-xs font-semibold ${priorityBadgeClasses(task.priority)}">${escapeHtml(task.priority)}</span>
            </div>
            <div class="relative">
                <button type="button" onclick="toggleDropdown('${safeId}')" class="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-700" aria-label="Task options">
                    <svg class="w-5 h-5 text-slate-400" fill="currentColor" viewBox="0 0 20 20"><path d="M10 6a2 2 0 110-4 2 2 0 010 4zM10 12a2 2 0 110-4 2 2 0 010 4zM10 18a2 2 0 110-4 2 2 0 010 4z"/></svg>
                </button>
                <div id="dropdown-${safeId}" class="hidden absolute right-0 mt-2 w-48 bg-white dark:bg-slate-800 rounded-xl shadow-lg border border-slate-200 dark:border-slate-700 py-2 z-10">
                    <button type="button"
                            data-task-id="${safeId}"
                            data-task-title="${escapeHtml(task.title)}"
                            data-task-description="${escapeHtml(task.description || '')}"
                            data-task-priority="${escapeHtml(task.priority)}"
                            data-task-deadline="${escapeHtml(task.deadline || '')}"
                            data-task-tags="${escapeHtml((task.tags || []).join(', '))}"
                            onclick="openEditModalFromButton(this)"
                            class="w-full flex items-center space-x-2 px-4 py-2 text-sm text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-700">
                        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"/></svg>
                        <span>Edit</span>
                    </button>
                    <form method="POST" action="/task/delete/${encodeURIComponent(task.id)}" onsubmit="return deleteTaskAjax(event, '${safeId}');">
                        <input type="hidden" name="csrf_token" value="${csrf}">
                        <button type="submit" class="flex items-center space-x-2 w-full px-4 py-2 text-sm text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/30">
                            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
                            <span>Delete</span>
                        </button>
                    </form>
                </div>
            </div>
        </div>
        <div class="mb-3">
            <h3 class="text-lg font-semibold text-slate-800 dark:text-slate-100 mb-1.5${task.completed ? ' line-through text-slate-500 dark:text-slate-400' : ''}">${escapeHtml(task.title)}</h3>
            ${descHtml}
        </div>
        ${tagsHtml}
        ${deadlineHtml}
        <div class="flex items-center space-x-2">
            ${task.completed
                ? `<button type="button" onclick="toggleTask('${safeId}')" class="flex-1 flex items-center justify-center space-x-2 px-4 py-2.5 bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-200 font-medium rounded-xl hover:bg-slate-200 dark:hover:bg-slate-600"><svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg><span>Undo</span></button>`
                : `<button type="button" onclick="toggleTask('${safeId}')" class="flex-1 flex items-center justify-center space-x-2 px-4 py-2.5 bg-green-600 text-white font-medium rounded-xl hover:bg-green-700 shadow-sm"><svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg><span>Complete</span></button>`
            }
        </div>
    `;
    return card;
}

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
        tags: formData.get('tags') || '',
        recurrence: formData.get('recurrence') || 'none'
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
    .then(parseJsonResponse)
    .then(result => {
        if (!result.success) {
            throw new Error(result.message || 'Failed to create task');
        }
        closeCreateTaskModal();
        if (submitBtn) submitBtn.disabled = false;

        if (result.task) {
            let grid = document.getElementById('tasksGrid');
            const emptyState = document.getElementById('emptyState');
            if (!grid && emptyState) {
                grid = document.createElement('div');
                grid.id = 'tasksGrid';
                grid.className = 'grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4';
                emptyState.replaceWith(grid);
            }
            if (grid) {
                grid.prepend(buildTaskCard(result.task));
            }
            addTagsToFilterBar(result.task.tags);
            adjustStat('stat-total', 1);
            adjustStat('stat-pending', 1);
            if (isDeadlineOverdue(result.task.deadline)) adjustStat('stat-overdue', 1);
            showToast('Task created!', 'success');
        } else {
            window.location.reload();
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
        tags: formData.get('tags') || '',
        recurrence: formData.get('recurrence') || 'none'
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
    .then(parseJsonResponse)
    .then(result => {
        if (!result.success) {
            throw new Error(result.message || 'Failed to update task');
        }
        closeEditTaskModal();
        if (submitBtn) submitBtn.disabled = false;

        if (result.task) {
            const oldCard = document.querySelector(`[data-task-id="${taskId}"]`);
            if (oldCard) {
                const wasOverdue = oldCard.dataset.overdue === 'true';
                const nowOverdue = !result.task.completed && isDeadlineOverdue(result.task.deadline);
                oldCard.replaceWith(buildTaskCard(result.task));
                if (wasOverdue !== nowOverdue) {
                    adjustStat('stat-overdue', nowOverdue ? 1 : -1);
                }
            }
            addTagsToFilterBar(result.task.tags);
            showToast('Task updated!', 'success');
        } else {
            window.location.reload();
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showToast(error.message || 'Failed to update task', 'error');
        if (submitBtn) submitBtn.disabled = false;
    });
}

const _pendingDeletes = new Map();

function showUndoToast(message, onUndo, onCommit, delayMs = 5000) {
    const toast = document.createElement('div');
    toast.className = 'fixed bottom-4 right-4 z-50 max-w-md animate-slide-up';
    toast.innerHTML = `
        <div class="bg-slate-900 dark:bg-slate-700 text-white px-5 py-3.5 rounded-xl shadow-2xl flex items-center gap-4">
            <span class="text-sm font-medium">${escapeHtml(message)}</span>
            <button type="button" class="undo-btn text-xs font-bold uppercase tracking-wide text-amber-300 hover:text-amber-200">Undo</button>
        </div>
    `;
    document.body.appendChild(toast);

    let undone = false;
    const timer = setTimeout(() => {
        if (!undone) onCommit();
        toast.remove();
    }, delayMs);

    toast.querySelector('.undo-btn').addEventListener('click', () => {
        undone = true;
        clearTimeout(timer);
        toast.remove();
        onUndo();
    });
}

function deleteTaskAjax(event, taskId) {
    event.preventDefault();
    const card = document.querySelector(`[data-task-id="${taskId}"]`);
    if (!card) return false;
    const wasOverdue = card.dataset.overdue === 'true';
    const wasCompleted = card.classList.contains('opacity-75');

    // Optimistically hide card immediately (no blocking confirm popup!)
    card.style.display = 'none';
    adjustStat('stat-total', -1);
    if (wasCompleted) adjustStat('stat-completed', -1);
    else {
        adjustStat('stat-pending', -1);
        if (wasOverdue) adjustStat('stat-overdue', -1);
    }

    showUndoToast(
        'Task deleted',
        () => {
            card.style.display = '';
            adjustStat('stat-total', 1);
            if (wasCompleted) adjustStat('stat-completed', 1);
            else {
                adjustStat('stat-pending', 1);
                if (wasOverdue) adjustStat('stat-overdue', 1);
            }
            showToast('Task restored', 'info');
        },
        () => {
            fetch(`/task/delete/${encodeURIComponent(taskId)}`, {
                method: 'POST',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'X-CSRFToken': getCsrfToken(),
                }
            })
            .then(parseJsonResponse)
            .then(result => {
                if (!result.success) throw new Error(result.message || 'Delete failed');
                card.remove();
                updateBulkSelection();
                ensureEmptyStateIfNeeded();
            })
            .catch(error => {
                card.style.display = '';
                adjustStat('stat-total', 1);
                if (wasCompleted) adjustStat('stat-completed', 1);
                else {
                    adjustStat('stat-pending', 1);
                    if (wasOverdue) adjustStat('stat-overdue', 1);
                }
                showToast(error.message || 'Failed to delete task', 'error');
            });
        }
    );
    return false;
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
    .then(parseJsonResponse)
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

        // If completing a recurring task created the next occurrence, show it immediately
        if (data.next_task) {
            const grid = document.getElementById('tasksGrid');
            if (grid) grid.prepend(buildTaskCard(data.next_task));
            adjustStat('stat-total', 1);
            adjustStat('stat-pending', 1);
            showToast(`Next recurring task scheduled (${data.next_task.deadline_label || 'soon'})`, 'info');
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
    .then(parseJsonResponse)
    .then(result => {
        if (!result.success) {
            throw new Error(result.message || 'Bulk action failed');
        }
        taskIds.forEach(id => {
            const card = document.querySelector(`[data-task-id="${id}"]`);
            if (!card) return;
            const wasCompleted = card.classList.contains('opacity-75');
            const wasOverdue = card.dataset.overdue === 'true';

            if (action === 'delete') {
                card.remove();
                adjustStat('stat-total', -1);
                if (wasCompleted) adjustStat('stat-completed', -1);
                else {
                    adjustStat('stat-pending', -1);
                    if (wasOverdue) adjustStat('stat-overdue', -1);
                }
            } else if (action === 'complete' && !wasCompleted) {
                card.classList.add('opacity-75');
                const titleEl = card.querySelector('h3');
                if (titleEl) titleEl.classList.add('line-through', 'text-slate-500', 'dark:text-slate-400');
                const btn = card.querySelector('.flex-1 button') || card.querySelector('button[onclick*="toggleTask"]');
                if (btn) {
                    btn.className = 'flex-1 flex items-center justify-center space-x-2 px-4 py-2.5 bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-200 font-medium rounded-xl hover:bg-slate-200 dark:hover:bg-slate-600';
                    btn.innerHTML = '<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg><span>Undo</span>';
                }
                adjustStat('stat-completed', 1);
                adjustStat('stat-pending', -1);
                if (wasOverdue) adjustStat('stat-overdue', -1);
            } else if (action === 'pending' && wasCompleted) {
                card.classList.remove('opacity-75');
                const titleEl = card.querySelector('h3');
                if (titleEl) titleEl.classList.remove('line-through', 'text-slate-500', 'dark:text-slate-400');
                const btn = card.querySelector('.flex-1 button') || card.querySelector('button[onclick*="toggleTask"]');
                if (btn) {
                    btn.className = 'flex-1 flex items-center justify-center space-x-2 px-4 py-2.5 bg-green-600 text-white font-medium rounded-xl hover:bg-green-700 shadow-sm';
                    btn.innerHTML = '<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg><span>Complete</span>';
                }
                adjustStat('stat-completed', -1);
                adjustStat('stat-pending', 1);
                if (wasOverdue) adjustStat('stat-overdue', 1);
            }
        });
        clearBulkSelection();
        ensureEmptyStateIfNeeded();
        showToast(result.message || 'Done!', 'success');
    })
    .catch(error => {
        console.error('Error:', error);
        showToast(error.message || 'Bulk action failed', 'error');
    });
}

// ============================================
// AJAX DASHBOARD NAVIGATION (ZERO FULL RELOAD)
// ============================================

let _dashboardAbort = null;
let _searchDebounceTimer = null;

function loadDashboardAjax(url, pushHistory = true) {
    const region = document.getElementById('dashboardDynamic');
    if (!region || !url) {
        if (url) window.location.href = url;
        return;
    }

    if (_dashboardAbort) _dashboardAbort.abort();
    _dashboardAbort = new AbortController();

    // Preserve search focus & caret position across swaps
    const activeSearch = document.getElementById('dashboardSearch');
    const hadSearchFocus = activeSearch && document.activeElement === activeSearch;
    const caretPos = hadSearchFocus ? activeSearch.selectionStart : null;

    region.style.opacity = '0.55';

    fetch(url, {
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
        signal: _dashboardAbort.signal
    })
    .then(response => {
        if (!response.ok) throw new Error(`Request failed (${response.status})`);
        return response.text();
    })
    .then(html => {
        const doc = new DOMParser().parseFromString(html, 'text/html');
        const nextRegion = doc.getElementById('dashboardDynamic');
        if (!nextRegion) {
            window.location.href = url;
            return;
        }
        region.innerHTML = nextRegion.innerHTML;
        region.style.opacity = '1';

        if (pushHistory && url !== window.location.href) {
            window.history.pushState({ dashboardAjax: true }, '', url);
        }

        if (hadSearchFocus) {
            const newSearch = document.getElementById('dashboardSearch');
            if (newSearch) {
                newSearch.focus();
                if (typeof caretPos === 'number') {
                    newSearch.setSelectionRange(caretPos, caretPos);
                }
            }
        }
    })
    .catch(err => {
        if (err && err.name === 'AbortError') return;
        region.style.opacity = '1';
        window.location.href = url;
    });
}

// Intercept clicks on all /dashboard filter/view/tag/stat/pagination links
document.addEventListener('click', function(e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const link = e.target.closest('#dashboardDynamic a[href]');
    if (!link) return;
    const href = link.getAttribute('href') || '';
    if (!href.startsWith('/dashboard')) return;
    e.preventDefault();
    loadDashboardAjax(href, true);
});

// Intercept search form submit inside dashboard
document.addEventListener('submit', function(e) {
    const form = e.target;
    if (!form.closest('#dashboardDynamic') || !form.querySelector('#dashboardSearch')) return;
    e.preventDefault();
    const params = new URLSearchParams(new FormData(form));
    loadDashboardAjax(`${form.getAttribute('action') || '/dashboard'}?${params.toString()}`, true);
});

// Debounced live search typing (zero page reload)
document.addEventListener('input', function(e) {
    if (e.target.id !== 'dashboardSearch') return;
    const form = e.target.closest('form');
    if (!form) return;
    clearTimeout(_searchDebounceTimer);
    _searchDebounceTimer = setTimeout(() => {
        const params = new URLSearchParams(new FormData(form));
        loadDashboardAjax(`${form.getAttribute('action') || '/dashboard'}?${params.toString()}`, false);
    }, 280);
});

// Handle browser back/forward buttons seamlessly
window.addEventListener('popstate', function() {
    if (document.getElementById('dashboardDynamic')) {
        loadDashboardAjax(window.location.href, false);
    }
});

// ============================================
// TAG PICKER DROPDOWN (SELECT OR CREATE)
// ============================================

const MAX_TAGS_PER_TASK = 8;
const MAX_TAG_LENGTH = 24;
const _tagPickerState = {};
let _availableTags = new Set();

function _normalizeTag(raw) {
    return String(raw || '').trim().toLowerCase().replace(/^#+/, '').slice(0, MAX_TAG_LENGTH);
}

function _loadAvailableTags() {
    const region = document.getElementById('dashboardDynamic');
    if (!region) return;
    const raw = region.dataset.availableTags || '';
    raw.split(',').forEach(t => {
        const clean = _normalizeTag(t);
        if (clean) _availableTags.add(clean);
    });
}

function _syncPickerHiddenAndChips(prefix) {
    const state = _tagPickerState[prefix];
    const hidden = document.getElementById(`${prefix}Tags`);
    const chips = document.getElementById(`${prefix}TagChips`);
    if (!state || !hidden || !chips) return;

    hidden.value = state.selected.join(', ');
    chips.innerHTML = '';

    state.selected.forEach(tag => {
        const chip = document.createElement('span');
        chip.className = 'inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-700 dark:bg-blue-900/50 dark:text-blue-300';

        const label = document.createElement('span');
        label.textContent = `#${tag}`;

        const removeBtn = document.createElement('button');
        removeBtn.type = 'button';
        removeBtn.className = 'hover:text-blue-900 dark:hover:text-white leading-none';
        removeBtn.setAttribute('aria-label', `Remove tag ${tag}`);
        removeBtn.textContent = '×';
        removeBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            state.selected = state.selected.filter(t => t !== tag);
            _syncPickerHiddenAndChips(prefix);
            _renderTagDropdown(prefix);
        });

        chip.appendChild(label);
        chip.appendChild(removeBtn);
        chips.appendChild(chip);
    });
}

function _addTagToPicker(prefix, rawTag) {
    const state = _tagPickerState[prefix];
    const input = document.getElementById(`${prefix}TagInput`);
    if (!state) return;

    const tag = _normalizeTag(rawTag);
    if (!tag) return;

    if (state.selected.length >= MAX_TAGS_PER_TASK) {
        showToast(`Maximum ${MAX_TAGS_PER_TASK} tags per task`, 'warning');
        return;
    }

    if (!state.selected.includes(tag)) {
        state.selected.push(tag);
        _availableTags.add(tag);
    }

    if (input) input.value = '';
    _syncPickerHiddenAndChips(prefix);
    _renderTagDropdown(prefix);
}

function _renderTagDropdown(prefix) {
    const state = _tagPickerState[prefix];
    const input = document.getElementById(`${prefix}TagInput`);
    const dropdown = document.getElementById(`${prefix}TagDropdown`);
    if (!state || !input || !dropdown) return;

    const query = _normalizeTag(input.value);
    const allTags = Array.from(_availableTags).sort();
    const matches = allTags.filter(t => !state.selected.includes(t) && (!query || t.includes(query)));
    const exactExists = query && (allTags.includes(query) || state.selected.includes(query));

    dropdown.innerHTML = '';

    matches.forEach(tag => {
        const option = document.createElement('button');
        option.type = 'button';
        option.className = 'w-full text-left px-3.5 py-2 text-sm text-slate-700 dark:text-slate-200 hover:bg-blue-50 dark:hover:bg-slate-700 flex items-center justify-between';
        option.innerHTML = `<span>#${escapeHtml(tag)}</span>`;
        option.addEventListener('mousedown', (e) => {
            e.preventDefault();
            _addTagToPicker(prefix, tag);
        });
        dropdown.appendChild(option);
    });

    // If typed tag is not available, always show "+ Create tag" as the LAST option
    if (query && !exactExists) {
        const createBtn = document.createElement('button');
        createBtn.type = 'button';
        createBtn.className = `w-full text-left px-3.5 py-2 text-sm font-semibold text-blue-600 dark:text-blue-400 hover:bg-blue-50 dark:hover:bg-slate-700 flex items-center gap-2${matches.length ? ' border-t border-slate-100 dark:border-slate-700 mt-1 pt-2' : ''}`;
        createBtn.innerHTML = `<span>+ Create tag</span><span class="px-2 py-0.5 rounded-full bg-blue-100 dark:bg-blue-900/40 text-xs">#${escapeHtml(query)}</span>`;
        createBtn.addEventListener('mousedown', (e) => {
            e.preventDefault();
            _addTagToPicker(prefix, query);
        });
        dropdown.appendChild(createBtn);
    } else if (!matches.length) {
        const empty = document.createElement('div');
        empty.className = 'px-3.5 py-2 text-xs text-slate-400';
        empty.textContent = query ? 'Tag already added' : 'Type a name to create a tag';
        dropdown.appendChild(empty);
    }
}

function setPickerTags(prefix, tagsInput) {
    const state = _tagPickerState[prefix];
    if (!state) return;
    const list = Array.isArray(tagsInput)
        ? tagsInput
        : String(tagsInput || '').split(',');
    const seen = new Set();
    state.selected = [];
    list.forEach(item => {
        const clean = _normalizeTag(item);
        if (clean && !seen.has(clean) && state.selected.length < MAX_TAGS_PER_TASK) {
            seen.add(clean);
            state.selected.push(clean);
            _availableTags.add(clean);
        }
    });
    _syncPickerHiddenAndChips(prefix);
    const input = document.getElementById(`${prefix}TagInput`);
    if (input) input.value = '';
}

function initTagPicker(prefix) {
    const control = document.getElementById(`${prefix}TagControl`);
    const input = document.getElementById(`${prefix}TagInput`);
    const dropdown = document.getElementById(`${prefix}TagDropdown`);
    if (!control || !input || !dropdown) return;

    _tagPickerState[prefix] = { selected: [] };

    control.addEventListener('click', () => {
        input.focus();
        _renderTagDropdown(prefix);
        dropdown.classList.remove('hidden');
    });

    input.addEventListener('focus', () => {
        _renderTagDropdown(prefix);
        dropdown.classList.remove('hidden');
    });

    input.addEventListener('input', () => {
        _renderTagDropdown(prefix);
        dropdown.classList.remove('hidden');
    });

    input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ',') {
            e.preventDefault();
            if (input.value.trim()) _addTagToPicker(prefix, input.value);
        } else if (e.key === 'Backspace' && !input.value && _tagPickerState[prefix].selected.length) {
            _tagPickerState[prefix].selected.pop();
            _syncPickerHiddenAndChips(prefix);
            _renderTagDropdown(prefix);
        } else if (e.key === 'Escape') {
            dropdown.classList.add('hidden');
        }
    });

    document.addEventListener('click', (e) => {
        if (!e.target.closest(`#${prefix}TagPicker`)) {
            dropdown.classList.add('hidden');
        }
    });
}

document.addEventListener('DOMContentLoaded', function() {
    _loadAvailableTags();
    initTagPicker('create');
    initTagPicker('edit');
});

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
    // Sync localStorage when user updates theme via /profile form
    const profileForm = document.querySelector('form[action$="/profile"]');
    if (profileForm) {
        profileForm.addEventListener('submit', function() {
            const themeSelect = document.getElementById('theme');
            if (themeSelect && (themeSelect.value === 'light' || themeSelect.value === 'dark')) {
                try { localStorage.setItem('tasky-theme', themeSelect.value); } catch (_) {}
            }
        });
    }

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

// ============================================
// PIN / STAR TASK
// ============================================

function togglePinTask(taskId, btn) {
    if (!taskId) return;
    fetch(`/task/pin/${encodeURIComponent(taskId)}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken(),
        }
    })
    .then(parseJsonResponse)
    .then(result => {
        if (!result.success) throw new Error(result.message || 'Failed to update pin');
        const pinned = Boolean(result.pinned);
        const svg = btn?.querySelector('svg');
        if (btn) {
            btn.classList.toggle('text-amber-500', pinned);
            btn.classList.toggle('text-slate-300', !pinned);
            btn.classList.toggle('dark:text-slate-600', !pinned);
            btn.title = pinned ? 'Unpin' : 'Pin to top';
        }
        if (svg) svg.setAttribute('fill', pinned ? 'currentColor' : 'none');

        const card = document.querySelector(`[data-task-id="${taskId}"]`);
        const grid = document.getElementById('tasksGrid');
        if (pinned && card && grid) {
            grid.prepend(card);
        }
        showToast(pinned ? 'Task pinned to top' : 'Task unpinned', 'info');
    })
    .catch(err => showToast(err.message || 'Failed to pin task', 'error'));
}

// ============================================
// SUBTASKS / CHECKLISTS (AJAX)
// ============================================

function toggleSubtasksPanel(taskId) {
    const panel = document.getElementById(`subtasks-${taskId}`);
    if (panel) panel.classList.toggle('hidden');
}

function _renderSubtasksBox(taskId, subtasks) {
    const box = document.querySelector(`[data-subtask-task="${taskId}"]`);
    if (!box) return;
    const list = subtasks || [];
    const done = list.filter(s => s.done).length;
    const pct = list.length ? Math.round((done / list.length) * 100) : 0;

    const summary = box.querySelector('.subtasks-summary');
    if (summary) summary.textContent = list.length ? `${done}/${list.length} subtasks done` : '+ Add checklist';

    let bar = box.querySelector('.subtasks-bar');
    if (list.length) {
        if (!bar) {
            bar = document.createElement('div');
            bar.className = 'subtasks-bar mt-1.5 h-1.5 bg-slate-100 dark:bg-slate-700 rounded-full overflow-hidden';
            bar.innerHTML = '<div class="h-full bg-blue-500 rounded-full transition-all"></div>';
            box.querySelector('button')?.after(bar);
        }
        const fill = bar.querySelector('div');
        if (fill) fill.style.width = `${pct}%`;
    } else if (bar) {
        bar.remove();
    }

    const listEl = box.querySelector('.subtasks-list');
    if (!listEl) return;
    listEl.innerHTML = list.map(s => `
        <div class="flex items-center justify-between gap-2 text-xs">
            <label class="flex items-center gap-2 min-w-0 cursor-pointer flex-1">
                <input type="checkbox" ${s.done ? 'checked' : ''} onchange="toggleSubtaskAjax('${escapeHtml(taskId)}', '${escapeHtml(s.id)}')" class="h-3.5 w-3.5 rounded border-slate-300 text-blue-600">
                <span class="truncate ${s.done ? 'line-through text-slate-400' : 'text-slate-700 dark:text-slate-200'}">${escapeHtml(s.title)}</span>
            </label>
            <button type="button" onclick="deleteSubtaskAjax('${escapeHtml(taskId)}', '${escapeHtml(s.id)}')" class="text-slate-300 hover:text-red-500 leading-none" aria-label="Remove subtask">×</button>
        </div>
    `).join('');
}

function addSubtaskAjax(event, taskId) {
    event.preventDefault();
    const input = event.target.querySelector('input');
    const title = (input?.value || '').trim();
    if (!title) return false;

    fetch(`/task/${encodeURIComponent(taskId)}/subtasks`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCsrfToken() },
        body: JSON.stringify({ title })
    })
    .then(parseJsonResponse)
    .then(res => {
        if (!res.success) throw new Error(res.message || 'Failed to add subtask');
        input.value = '';
        _renderSubtasksBox(taskId, res.subtasks);
    })
    .catch(err => showToast(err.message || 'Failed to add subtask', 'error'));
    return false;
}

function toggleSubtaskAjax(taskId, subId) {
    fetch(`/task/${encodeURIComponent(taskId)}/subtasks/${encodeURIComponent(subId)}/toggle`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCsrfToken() }
    })
    .then(parseJsonResponse)
    .then(res => {
        if (!res.success) throw new Error(res.message || 'Failed to toggle subtask');
        _renderSubtasksBox(taskId, res.subtasks);
    })
    .catch(err => showToast(err.message || 'Failed to toggle subtask', 'error'));
}

function deleteSubtaskAjax(taskId, subId) {
    fetch(`/task/${encodeURIComponent(taskId)}/subtasks/${encodeURIComponent(subId)}`, {
        method: 'DELETE',
        headers: { 'X-CSRFToken': getCsrfToken() }
    })
    .then(parseJsonResponse)
    .then(res => {
        if (!res.success) throw new Error(res.message || 'Failed to remove subtask');
        _renderSubtasksBox(taskId, res.subtasks);
    })
    .catch(err => showToast(err.message || 'Failed to remove subtask', 'error'));
}

// ============================================
// NATURAL-LANGUAGE QUICK-ADD BAR
// ============================================

function parseQuickAdd(raw) {
    let text = String(raw || '').trim();
    const tags = [];
    let priority = 'Medium';
    let deadline = '';

    // Extract #tags
    text = text.replace(/#([a-zA-Z0-9_-]{1,24})/g, (_, t) => {
        tags.push(t.toLowerCase());
        return '';
    });

    // Extract !priority
    text = text.replace(/!(high|medium|med|low)\b/gi, (_, p) => {
        const lower = p.toLowerCase();
        priority = lower === 'high' ? 'High' : (lower === 'low' ? 'Low' : 'Medium');
        return '';
    });

    // Extract dates: today, tomorrow, or YYYY-MM-DD
    const dateMatch = text.match(/\b(\d{4}-\d{2}-\d{2})\b/);
    if (dateMatch) {
        deadline = dateMatch[1];
        text = text.replace(dateMatch[0], '');
    } else if (/\btomorrow\b/i.test(text)) {
        const d = new Date();
        d.setDate(d.getDate() + 1);
        deadline = d.toISOString().slice(0, 10);
        text = text.replace(/\btomorrow\b/i, '');
    } else if (/\btoday\b/i.test(text)) {
        deadline = new Date().toISOString().slice(0, 10);
        text = text.replace(/\btoday\b/i, '');
    }

    return {
        title: text.replace(/\s+/g, ' ').trim(),
        description: '',
        priority,
        deadline,
        tags: tags.join(', '),
        recurrence: 'none',
    };
}

function submitQuickAdd(event) {
    event.preventDefault();
    const input = document.getElementById('quickAddInput');
    if (!input || !input.value.trim()) return false;

    const payload = parseQuickAdd(input.value);
    if (!payload.title) {
        showToast('Please include a task title', 'error');
        return false;
    }

    input.disabled = true;
    fetch('/task/create', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCsrfToken() },
        body: JSON.stringify(payload)
    })
    .then(parseJsonResponse)
    .then(result => {
        input.disabled = false;
        if (!result.success) throw new Error(result.message || 'Failed to add task');
        input.value = '';
        if (result.task) {
            let grid = document.getElementById('tasksGrid');
            const emptyState = document.getElementById('emptyState');
            if (!grid && emptyState) {
                grid = document.createElement('div');
                grid.id = 'tasksGrid';
                grid.className = _currentLayoutClass();
                emptyState.replaceWith(grid);
            }
            if (grid) grid.prepend(buildTaskCard(result.task));
            addTagsToFilterBar(result.task.tags);
            adjustStat('stat-total', 1);
            adjustStat('stat-pending', 1);
            if (isDeadlineOverdue(result.task.deadline)) adjustStat('stat-overdue', 1);
            showToast('Task added!', 'success');
        }
    })
    .catch(err => {
        input.disabled = false;
        showToast(err.message || 'Failed to add task', 'error');
    });
    return false;
}

// ============================================
// GRID / LIST LAYOUT TOGGLE
// ============================================

function _currentLayoutClass() {
    let layout = 'grid';
    try { layout = localStorage.getItem('tasky-layout') || 'grid'; } catch (_) {}
    return layout === 'list'
        ? 'grid grid-cols-1 gap-3'
        : 'grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4';
}

function setDashboardLayout(layout) {
    const mode = layout === 'list' ? 'list' : 'grid';
    try { localStorage.setItem('tasky-layout', mode); } catch (_) {}
    const grid = document.getElementById('tasksGrid');
    if (grid) grid.className = _currentLayoutClass();

    const gridBtn = document.getElementById('layoutGridBtn');
    const listBtn = document.getElementById('layoutListBtn');
    if (gridBtn && listBtn) {
        const active = 'px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-blue-600 text-white';
        const idle = 'px-2.5 py-1.5 rounded-lg text-xs font-medium text-slate-600 dark:text-slate-300';
        gridBtn.className = mode === 'grid' ? active : idle;
        listBtn.className = mode === 'list' ? active : idle;
    }
}

document.addEventListener('DOMContentLoaded', () => {
    let saved = 'grid';
    try { saved = localStorage.getItem('tasky-layout') || 'grid'; } catch (_) {}
    setDashboardLayout(saved);
});

// ============================================
// COMMAND PALETTE (Ctrl+K) & SHORTCUTS HELP (?)
// ============================================

const COMMAND_ITEMS = [
    { label: 'Ask Tasky AI (Natural Language)', hint: 'AI', run: () => toggleAiPanel(true) },
    { label: 'New Task', hint: 'N', run: () => handleNewTaskClick() },
    { label: 'Dashboard: All Tasks', hint: 'View', run: () => { window.location.href = '/dashboard?view=all'; } },
    { label: 'Dashboard: Today', hint: 'View', run: () => { window.location.href = '/dashboard?view=today'; } },
    { label: 'Dashboard: Upcoming 7 Days', hint: 'View', run: () => { window.location.href = '/dashboard?view=upcoming'; } },
    { label: 'Dashboard: Overdue', hint: 'View', run: () => { window.location.href = '/dashboard?view=overdue'; } },
    { label: 'Insights & Analytics', hint: 'Page', run: () => { window.location.href = '/analytics'; } },
    { label: 'Profile & Settings', hint: 'Page', run: () => { window.location.href = '/profile'; } },
    { label: 'Export CSV', hint: 'Download', run: () => { window.location.href = '/tasks/export'; } },
    { label: 'Backup JSON', hint: 'Download', run: () => { window.location.href = '/tasks/export.json'; } },
    { label: 'Toggle Light / Dark Theme', hint: 'Theme', run: () => toggleTheme() },
    { label: 'Switch to Grid View', hint: 'Layout', run: () => setDashboardLayout('grid') },
    { label: 'Switch to List View', hint: 'Layout', run: () => setDashboardLayout('list') },
    { label: 'Open Focus Timer (25m)', hint: 'Pomodoro', run: () => openFocusTimer('Focus Session') },
    { label: 'Keyboard Shortcuts', hint: '?', run: () => openShortcutsModal() },
];

function _renderCommandPalette(query) {
    const list = document.getElementById('commandPaletteList');
    if (!list) return;
    const q = String(query || '').trim().toLowerCase();
    const matches = COMMAND_ITEMS.filter(c => !q || c.label.toLowerCase().includes(q));
    list.innerHTML = '';
    if (!matches.length) {
        list.innerHTML = '<div class="px-4 py-3 text-sm text-slate-400">No matching commands</div>';
        return;
    }
    matches.forEach(item => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'w-full px-4 py-2.5 text-left text-sm text-slate-700 dark:text-slate-200 hover:bg-blue-50 dark:hover:bg-slate-700 flex items-center justify-between';
        btn.innerHTML = `<span>${escapeHtml(item.label)}</span><span class="text-xs text-slate-400 font-mono">${escapeHtml(item.hint)}</span>`;
        btn.addEventListener('click', () => {
            closeCommandPalette();
            item.run();
        });
        list.appendChild(btn);
    });
}

function openCommandPalette() {
    const modal = document.getElementById('commandPalette');
    const input = document.getElementById('commandPaletteInput');
    if (!modal || !input) return;
    modal.classList.remove('hidden');
    modal.classList.add('flex');
    input.value = '';
    _renderCommandPalette('');
    input.focus();
}

function closeCommandPalette() {
    const modal = document.getElementById('commandPalette');
    if (!modal) return;
    modal.classList.add('hidden');
    modal.classList.remove('flex');
}

function openShortcutsModal() {
    const modal = document.getElementById('shortcutsModal');
    if (!modal) return;
    modal.classList.remove('hidden');
    modal.classList.add('flex');
}

function closeShortcutsModal() {
    const modal = document.getElementById('shortcutsModal');
    if (!modal) return;
    modal.classList.add('hidden');
    modal.classList.remove('flex');
}

document.addEventListener('DOMContentLoaded', () => {
    const cpInput = document.getElementById('commandPaletteInput');
    if (cpInput) {
        cpInput.addEventListener('input', () => _renderCommandPalette(cpInput.value));
    }
    document.getElementById('commandPalette')?.addEventListener('click', function(e) {
        if (e.target === this) closeCommandPalette();
    });
    document.getElementById('shortcutsModal')?.addEventListener('click', function(e) {
        if (e.target === this) closeShortcutsModal();
    });
});

// ============================================
// FOCUS TIMER (POMODORO 25m / 5m)
// ============================================

let _focusRemaining = 25 * 60;
let _focusInterval = null;
let _focusEndAt = null;
let _focusCompleted = false;

function _postSwTimer(payload) {
    try {
        if (navigator.serviceWorker && navigator.serviceWorker.controller) {
            navigator.serviceWorker.controller.postMessage(payload);
        } else if (navigator.serviceWorker) {
            navigator.serviceWorker.ready
                .then(reg => reg.active && reg.active.postMessage(payload))
                .catch(() => {});
        }
    } catch (_) {}
}

function _finishFocusTimer() {
    if (_focusCompleted) return;
    _focusCompleted = true;
    if (_focusInterval) { clearInterval(_focusInterval); _focusInterval = null; }
    _focusEndAt = null;
    _focusRemaining = 0;
    _updateFocusDisplay();
    const btn = document.getElementById('focusTimerToggleBtn');
    if (btn) btn.textContent = 'Start';

    const label = document.getElementById('focusTimerLabel')?.textContent || 'Focus Timer';
    const taskName = document.getElementById('focusTimerTask')?.textContent || '';
    const body = taskName ? `${label} finished for: ${taskName}` : `${label} complete! Take a short break.`;

    _playTimerChime();
    showToast(body, 'success');
    if (typeof _showSystemNotification === 'function') {
        _showSystemNotification('Tasky Focus Timer', body);
    }
    const originalTitle = document.title;
    document.title = '⏰ Timer Done! - Tasky';
    setTimeout(() => { document.title = originalTitle; }, 6000);
}

function _syncFocusFromClock() {
    if (!_focusEndAt) return;
    const secsLeft = Math.ceil((_focusEndAt - Date.now()) / 1000);
    if (secsLeft <= 0) {
        _finishFocusTimer();
    } else {
        _focusRemaining = secsLeft;
        _updateFocusDisplay();
    }
}

document.addEventListener('visibilitychange', () => {
    if (!document.hidden && _focusEndAt) {
        _syncFocusFromClock();
    }
});

function _updateFocusDisplay() {
    const el = document.getElementById('focusTimerDisplay');
    if (!el) return;
    const m = String(Math.floor(_focusRemaining / 60)).padStart(2, '0');
    const s = String(_focusRemaining % 60).padStart(2, '0');
    el.textContent = `${m}:${s}`;
}

function openFocusTimer(taskTitle) {
    const widget = document.getElementById('focusTimerWidget');
    const titleEl = document.getElementById('focusTimerTask');
    if (!widget) return;
    if (titleEl) titleEl.textContent = taskTitle || 'Focus Session';
    widget.classList.remove('hidden');
    _updateFocusDisplay();
}

function closeFocusTimer() {
    if (_focusInterval) { clearInterval(_focusInterval); _focusInterval = null; }
    _focusEndAt = null;
    _postSwTimer({ type: 'CANCEL_TIMER' });
    const btn = document.getElementById('focusTimerToggleBtn');
    if (btn) btn.textContent = 'Start';
    document.getElementById('focusTimerWidget')?.classList.add('hidden');
}

function _playTimerChime() {
    try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) return;
        const ctx = new AudioCtx();
        [880, 1174.66].forEach((freq, idx) => {
            const osc = ctx.createOscillator();
            const gain = ctx.createGain();
            osc.type = 'sine';
            osc.frequency.value = freq;
            gain.gain.setValueAtTime(0.001, ctx.currentTime + idx * 0.18);
            gain.gain.exponentialRampToValueAtTime(0.2, ctx.currentTime + idx * 0.18 + 0.02);
            gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + idx * 0.18 + 0.45);
            osc.connect(gain);
            gain.connect(ctx.destination);
            osc.start(ctx.currentTime + idx * 0.18);
            osc.stop(ctx.currentTime + idx * 0.18 + 0.5);
        });
    } catch (_) {}
}

function toggleFocusTimer() {
    const btn = document.getElementById('focusTimerToggleBtn');
    if (_focusInterval) {
        _syncFocusFromClock();
        clearInterval(_focusInterval);
        _focusInterval = null;
        _focusEndAt = null;
        _postSwTimer({ type: 'CANCEL_TIMER' });
        if (btn) btn.textContent = 'Resume';
        return;
    }

    if (_focusRemaining <= 0) {
        _focusRemaining = 25 * 60;
    }
    _focusCompleted = false;
    _focusEndAt = Date.now() + _focusRemaining * 1000;

    // Request browser notification permission on user gesture when starting timer
    if ('Notification' in window && Notification.permission === 'default') {
        Notification.requestPermission().then(() => {
            if (typeof _updateNotifBadge === 'function') _updateNotifBadge();
        }).catch(() => {});
    }

    // Also schedule inside Service Worker so it fires reliably even in background tabs
    const label = document.getElementById('focusTimerLabel')?.textContent || 'Focus Timer';
    const taskName = document.getElementById('focusTimerTask')?.textContent || '';
    const body = taskName ? `${label} finished for: ${taskName}` : `${label} complete! Take a short break.`;
    _postSwTimer({ type: 'SCHEDULE_TIMER', endAt: _focusEndAt, title: 'Tasky Focus Timer', body });

    if (btn) btn.textContent = 'Pause';
    _focusInterval = setInterval(_syncFocusFromClock, 500);
}

function resetFocusTimer(minutes) {
    if (_focusInterval) { clearInterval(_focusInterval); _focusInterval = null; }
    _focusEndAt = null;
    _focusCompleted = false;
    _postSwTimer({ type: 'CANCEL_TIMER' });
    _focusRemaining = (minutes || 25) * 60;
    const label = document.getElementById('focusTimerLabel');
    if (label) label.textContent = minutes === 5 ? 'Short Break' : 'Focus Timer';
    const btn = document.getElementById('focusTimerToggleBtn');
    if (btn) btn.textContent = 'Start';
    _updateFocusDisplay();
}

// ============================================
// GEMINI AI ASSISTANT (FUNCTION CALLING)
// ============================================

function toggleAiPanel(forceState) {
    const panel = document.getElementById('aiAssistantPanel');
    if (!panel) return;
    const shouldOpen = typeof forceState === 'boolean'
        ? forceState
        : panel.classList.contains('hidden');
    if (shouldOpen) {
        panel.classList.remove('hidden');
        document.getElementById('aiInput')?.focus();
    } else {
        panel.classList.add('hidden');
    }
}

function _appendAiBubble(role, text, extraNode) {
    const container = document.getElementById('aiMessages');
    if (!container) return null;
    const bubble = document.createElement('div');
    bubble.className = role === 'user'
        ? 'ml-8 bg-blue-600 text-white rounded-xl px-3 py-2 text-xs'
        : 'mr-4 bg-slate-100 dark:bg-slate-700 text-slate-800 dark:text-slate-100 rounded-xl px-3 py-2 text-xs leading-relaxed';
    bubble.textContent = text;
    if (extraNode) bubble.appendChild(extraNode);
    container.appendChild(bubble);
    container.scrollTop = container.scrollHeight;
    return bubble;
}

function sendAiPrompt(text) {
    const input = document.getElementById('aiInput');
    if (!input) return;
    input.value = text;
    submitAiMessage({ preventDefault: () => {} });
}

function submitAiMessage(event) {
    if (event && event.preventDefault) event.preventDefault();
    const input = document.getElementById('aiInput');
    const sendBtn = document.getElementById('aiSendBtn');
    const message = (input?.value || '').trim();
    if (!message) return false;

    _appendAiBubble('user', message);
    input.value = '';
    if (sendBtn) sendBtn.disabled = true;

    const thinking = _appendAiBubble('assistant', 'Thinking...');

    fetch('/assistant', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken(),
        },
        body: JSON.stringify({ message })
    })
    .then(parseJsonResponse)
    .then(result => {
        if (thinking) thinking.remove();
        if (sendBtn) sendBtn.disabled = false;

        if (!result.success) {
            _appendAiBubble('assistant', result.message || 'Sorry, I could not complete that request.');
            return;
        }

        let extra = null;
        if (result.confirm_delete && result.confirm_delete.id) {
            extra = document.createElement('div');
            extra.className = 'mt-2 flex items-center gap-2';
            const delBtn = document.createElement('button');
            delBtn.type = 'button';
            delBtn.className = 'px-2.5 py-1 bg-red-600 hover:bg-red-700 text-white rounded-lg text-[11px] font-semibold';
            delBtn.textContent = `Confirm Delete`;
            delBtn.addEventListener('click', () => {
                fetch(`/task/delete/${encodeURIComponent(result.confirm_delete.id)}`, {
                    method: 'POST',
                    headers: {
                        'X-Requested-With': 'XMLHttpRequest',
                        'X-CSRFToken': getCsrfToken(),
                    }
                })
                .then(parseJsonResponse)
                .then(d => {
                    extra.remove();
                    _appendAiBubble('assistant', d.success ? `Deleted "${result.confirm_delete.title}".` : (d.message || 'Delete failed.'));
                    if (d.success && document.getElementById('dashboardDynamic')) {
                        loadDashboardAjax(window.location.href, false);
                    }
                })
                .catch(err => _appendAiBubble('assistant', err.message || 'Delete failed.'));
            });
            const cancelBtn = document.createElement('button');
            cancelBtn.type = 'button';
            cancelBtn.className = 'px-2.5 py-1 bg-slate-200 dark:bg-slate-600 text-slate-700 dark:text-slate-100 rounded-lg text-[11px] font-medium';
            cancelBtn.textContent = 'Cancel';
            cancelBtn.addEventListener('click', () => extra.remove());
            extra.appendChild(delBtn);
            extra.appendChild(cancelBtn);
        }

        _appendAiBubble('assistant', result.reply || 'Done!', extra);

        // Live-refresh dashboard with zero page reload when AI filtered or changed tasks
        if (document.getElementById('dashboardDynamic')) {
            if (result.filter_url) {
                loadDashboardAjax(result.filter_url, true);
            } else if (result.mutated) {
                loadDashboardAjax(window.location.href, false);
            }
        }
    })
    .catch(err => {
        if (thinking) thinking.remove();
        if (sendBtn) sendBtn.disabled = false;
        _appendAiBubble('assistant', err.message || 'AI assistant failed to respond.');
    });
    return false;
}

// ============================================
// BROWSER & EMAIL NOTIFICATIONS
// ============================================

function _updateNotifBadge() {
    const badge = document.getElementById('notifStatusBadge');
    if (!badge) return;
    if (!('Notification' in window)) {
        badge.textContent = 'Not supported';
        badge.className = 'text-xs font-medium px-2.5 py-1 rounded-full bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300';
        return;
    }
    if (Notification.permission === 'granted') {
        badge.textContent = 'Alerts Allowed';
        badge.className = 'text-xs font-medium px-2.5 py-1 rounded-full bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300';
    } else if (Notification.permission === 'denied') {
        badge.textContent = 'Blocked in Browser';
        badge.className = 'text-xs font-medium px-2.5 py-1 rounded-full bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300';
    } else {
        badge.textContent = 'Not Enabled';
        badge.className = 'text-xs font-medium px-2.5 py-1 rounded-full bg-yellow-100 text-yellow-700 dark:bg-yellow-900/40 dark:text-yellow-300';
    }
}

function _showSystemNotification(title, body) {
    if (!('Notification' in window) || Notification.permission !== 'granted') return false;
    const options = { body, icon: '/static/icons/icon.svg', badge: '/static/icons/icon.svg' };
    try {
        if (navigator.serviceWorker && navigator.serviceWorker.controller) {
            navigator.serviceWorker.ready
                .then(reg => reg.showNotification(title, options))
                .catch(() => new Notification(title, options));
        } else {
            new Notification(title, options);
        }
        return true;
    } catch (_) {
        return false;
    }
}

function enableBrowserNotifications() {
    if (!('Notification' in window)) {
        showToast('Your browser does not support notifications.', 'warning');
        return;
    }
    if (Notification.permission === 'granted') {
        _updateNotifBadge();
        showToast('Browser notifications are already enabled!', 'success');
        return;
    }
    if (Notification.permission === 'denied') {
        _updateNotifBadge();
        showToast('Notifications are blocked. Allow them in your browser site settings.', 'warning');
        return;
    }
    Notification.requestPermission().then(permission => {
        _updateNotifBadge();
        if (permission === 'granted') {
            _showSystemNotification('Tasky Notifications Enabled', 'You will now receive alerts for due and overdue tasks.');
            showToast('Browser notifications enabled!', 'success');
        } else {
            showToast('Notification permission was not granted.', 'warning');
        }
    });
}

function sendTestBrowserNotification() {
    if (!('Notification' in window)) {
        showToast('Your browser does not support notifications.', 'warning');
        return;
    }
    if (Notification.permission !== 'granted') {
        enableBrowserNotifications();
        return;
    }
    const ok = _showSystemNotification('Tasky Test Alert', 'Browser notifications are working on this device!');
    if (ok) showToast('Test browser alert sent!', 'success');
}

function sendTestEmailReminder(btn) {
    if (btn) btn.disabled = true;
    fetch('/notifications/test-email', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken(),
        }
    })
    .then(parseJsonResponse)
    .then(res => {
        if (btn) btn.disabled = false;
        showToast(res.message || (res.success ? 'Test email sent!' : 'Failed to send email.'), res.success ? 'success' : 'warning');
    })
    .catch(err => {
        if (btn) btn.disabled = false;
        showToast(err.message || 'Failed to send test email.', 'error');
    });
}

function checkDueTaskNotifications() {
    if (document.body.dataset.authenticated !== 'true') return;
    if (document.body.dataset.notifications !== 'true') return;
    if (!document.getElementById('dashboardDynamic')) return;

    // Show once per browser session so navigating/reloading never spams
    try {
        if (sessionStorage.getItem('tasky-due-notified') === '1') return;
    } catch (_) {}

    fetch('/notifications/due', { headers: { 'X-Requested-With': 'XMLHttpRequest' } })
        .then(parseJsonResponse)
        .then(data => {
            if (!data.enabled) return;
            const overdueCount = (data.overdue || []).length;
            const todayCount = (data.due_today || []).length;
            if (!overdueCount && !todayCount) return;

            const parts = [];
            if (overdueCount) parts.push(`${overdueCount} overdue`);
            if (todayCount) parts.push(`${todayCount} due today`);
            const summary = `You have ${parts.join(' and ')} task(s).`;

            _showSystemNotification('Tasky Reminder', summary);
            showToast(summary, overdueCount ? 'warning' : 'info');
            try { sessionStorage.setItem('tasky-due-notified', '1'); } catch (_) {}
        })
        .catch(() => {});
}

document.addEventListener('DOMContentLoaded', () => {
    _updateNotifBadge();
    setTimeout(checkDueTaskNotifications, 1200);
});
