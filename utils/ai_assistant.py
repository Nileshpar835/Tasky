"""
Gemini API Function-Calling Assistant for Tasky
Zero extra dependencies (uses Python stdlib urllib.request) to stay lightweight on Render.
All tool calls are strictly scoped to the authenticated user_id.
"""
import json
import urllib.error
import urllib.request
from datetime import datetime, timezone

from utils.db import TaskModel

GEMINI_BASE_URL = 'https://generativelanguage.googleapis.com/v1beta/models'
MAX_TOOL_ROUNDS = 3
MAX_MESSAGE_LENGTH = 500

VALID_PRIORITIES = {'Low', 'Medium', 'High'}
VALID_RECURRENCES = {'none', 'daily', 'weekdays', 'weekly', 'monthly'}
VALID_VIEWS = {'all', 'today', 'upcoming', 'overdue'}
VALID_SORTS = {'newest', 'deadline', 'priority'}

TOOL_DECLARATIONS = [
    {
        'name': 'create_task',
        'description': 'Create a new task for the user.',
        'parameters': {
            'type': 'OBJECT',
            'properties': {
                'title': {'type': 'STRING', 'description': 'Concise task title.'},
                'description': {'type': 'STRING', 'description': 'Optional task details.'},
                'priority': {'type': 'STRING', 'enum': ['Low', 'Medium', 'High']},
                'deadline': {'type': 'STRING', 'description': 'Optional due date in YYYY-MM-DD format.'},
                'tags': {
                    'type': 'ARRAY',
                    'items': {'type': 'STRING'},
                    'description': 'Optional lowercase tags without #.'
                },
                'recurrence': {'type': 'STRING', 'enum': ['none', 'daily', 'weekdays', 'weekly', 'monthly']},
            },
            'required': ['title'],
        },
    },
    {
        'name': 'list_tasks',
        'description': 'Search or filter the user tasks. Also navigates the dashboard to show matching tasks.',
        'parameters': {
            'type': 'OBJECT',
            'properties': {
                'view': {'type': 'STRING', 'enum': ['all', 'today', 'upcoming', 'overdue']},
                'status': {'type': 'STRING', 'enum': ['all', 'pending', 'completed']},
                'priority': {'type': 'STRING', 'enum': ['all', 'Low', 'Medium', 'High']},
                'tag': {'type': 'STRING', 'description': 'Filter by a single tag without #.'},
                'search': {'type': 'STRING', 'description': 'Keyword to search in title, description, or tags.'},
                'sort_by': {'type': 'STRING', 'enum': ['newest', 'deadline', 'priority']},
            },
        },
    },
    {
        'name': 'complete_task',
        'description': 'Mark a task as completed or pending by title match or ID.',
        'parameters': {
            'type': 'OBJECT',
            'properties': {
                'task_query': {'type': 'STRING', 'description': 'Task title keywords or exact ID.'},
                'completed': {'type': 'BOOLEAN', 'description': 'True to complete, false to reopen.'},
            },
            'required': ['task_query'],
        },
    },
    {
        'name': 'pin_task',
        'description': 'Pin or unpin a task so it stays at the top of the dashboard.',
        'parameters': {
            'type': 'OBJECT',
            'properties': {
                'task_query': {'type': 'STRING', 'description': 'Task title keywords or exact ID.'},
                'pinned': {'type': 'BOOLEAN', 'description': 'True to pin, false to unpin.'},
            },
            'required': ['task_query'],
        },
    },
    {
        'name': 'add_subtask',
        'description': 'Add a checklist subtask to an existing task.',
        'parameters': {
            'type': 'OBJECT',
            'properties': {
                'task_query': {'type': 'STRING', 'description': 'Parent task title keywords or exact ID.'},
                'subtask_title': {'type': 'STRING', 'description': 'Short subtask item text.'},
            },
            'required': ['task_query', 'subtask_title'],
        },
    },
    {
        'name': 'get_insights',
        'description': 'Get task statistics and weekly productivity insights for the user.',
        'parameters': {'type': 'OBJECT', 'properties': {}},
    },
    {
        'name': 'request_delete_task',
        'description': 'Locate a task to delete and ask the user for explicit confirmation before deleting.',
        'parameters': {
            'type': 'OBJECT',
            'properties': {
                'task_query': {'type': 'STRING', 'description': 'Task title keywords or exact ID.'},
            },
            'required': ['task_query'],
        },
    },
]


def _resolve_user_task(user_id, query):
    """Find a single task belonging strictly to user_id by ID or title match."""
    raw = str(query or '').strip()
    if not raw:
        return None

    direct = TaskModel.find_by_id(raw)
    if direct and str(direct.get('user_id')) == str(user_id):
        return direct

    data = TaskModel.find_by_user(user_id, filters={'search': raw}, page=1, per_page=5)
    tasks = data.get('tasks') or []
    if not tasks:
        return None

    lower_q = raw.lower()
    exact = next((t for t in tasks if t.get('title', '').strip().lower() == lower_q), None)
    return exact or tasks[0]


def _parse_deadline(raw):
    if not raw or not isinstance(raw, str):
        return None
    try:
        return datetime.strptime(raw.strip()[:10], '%Y-%m-%d').replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _clean_tags(raw_tags):
    if not isinstance(raw_tags, list):
        return []
    seen = set()
    cleaned = []
    for item in raw_tags:
        tag = str(item).strip().lower().lstrip('#')[:24]
        if tag and tag not in seen:
            seen.add(tag)
            cleaned.append(tag)
            if len(cleaned) >= 8:
                break
    return cleaned


def _execute_tool(name, args, user_id, state):
    """Execute one Gemini function call strictly scoped to user_id."""
    args = args or {}

    if name == 'create_task':
        title = str(args.get('title', '')).strip()[:200]
        if not title:
            return {'ok': False, 'error': 'Task title is required.'}
        description = str(args.get('description', '')).strip()
        priority = args.get('priority', 'Medium')
        if priority not in VALID_PRIORITIES:
            priority = 'Medium'
        recurrence = str(args.get('recurrence', 'none')).strip().lower()
        if recurrence not in VALID_RECURRENCES:
            recurrence = 'none'
        deadline = _parse_deadline(args.get('deadline'))
        tags = _clean_tags(args.get('tags'))

        task = TaskModel.create_task(
            user_id, title, description, priority, deadline,
            tags=tags, recurrence=recurrence, return_doc=True,
        )
        state['mutated'] = True
        state['actions'].append(f"Created task: {title}")
        return {
            'ok': True,
            'task': {
                'id': str(task['_id']),
                'title': task['title'],
                'priority': task['priority'],
                'deadline': deadline.strftime('%Y-%m-%d') if deadline else None,
                'tags': tags,
                'recurrence': recurrence,
            },
        }

    if name == 'list_tasks':
        view = str(args.get('view', 'all')).lower()
        if view not in VALID_VIEWS:
            view = 'all'
        status = str(args.get('status', 'all')).lower()
        priority = str(args.get('priority', 'all'))
        tag = str(args.get('tag', '')).strip().lower().lstrip('#')
        search = str(args.get('search', '')).strip()
        sort_by = str(args.get('sort_by', 'newest')).lower()
        if sort_by not in VALID_SORTS:
            sort_by = 'newest'

        filters = {}
        if status == 'completed':
            filters['completed'] = True
        elif status == 'pending':
            filters['completed'] = False
        if priority.capitalize() in VALID_PRIORITIES:
            filters['priority'] = priority.capitalize()
        if view != 'all':
            filters['view'] = view
        if tag:
            filters['tag'] = tag
        if search:
            filters['search'] = search

        data = TaskModel.find_by_user(user_id, filters=filters, page=1, per_page=10, sort_by=sort_by)
        tasks_summary = [
            {
                'id': str(t['_id']),
                'title': t.get('title', ''),
                'priority': t.get('priority', 'Medium'),
                'completed': bool(t.get('completed', False)),
                'pinned': bool(t.get('pinned', False)),
                'deadline': t['deadline'].strftime('%Y-%m-%d') if t.get('deadline') else None,
                'tags': t.get('tags') or [],
            }
            for t in (data.get('tasks') or [])
        ]

        # Build matching dashboard URL so UI can auto-filter with zero reload
        from urllib.parse import urlencode
        params = {
            'view': view,
            'status': status if status in ('all', 'pending', 'completed') else 'all',
            'priority': priority.lower() if priority.capitalize() in VALID_PRIORITIES else 'all',
            'sort': sort_by,
        }
        if tag:
            params['tag'] = tag
        if search:
            params['search'] = search
        state['filter_url'] = f"/dashboard?{urlencode(params)}"
        state['actions'].append(f"Filtered tasks ({len(tasks_summary)} shown)")
        return {'ok': True, 'total': data.get('total', 0), 'tasks': tasks_summary}

    if name == 'complete_task':
        task = _resolve_user_task(user_id, args.get('task_query'))
        if not task:
            return {'ok': False, 'error': 'No matching task found.'}
        target_completed = bool(args.get('completed', True))
        if bool(task.get('completed', False)) != target_completed:
            TaskModel.toggle_complete(task['_id'], current_completed=not target_completed)
        state['mutated'] = True
        label = 'Completed' if target_completed else 'Reopened'
        state['actions'].append(f"{label}: {task['title']}")
        return {'ok': True, 'title': task['title'], 'completed': target_completed}

    if name == 'pin_task':
        task = _resolve_user_task(user_id, args.get('task_query'))
        if not task:
            return {'ok': False, 'error': 'No matching task found.'}
        target_pinned = bool(args.get('pinned', True))
        TaskModel.toggle_pin(task['_id'], current_pinned=not target_pinned)
        state['mutated'] = True
        label = 'Pinned' if target_pinned else 'Unpinned'
        state['actions'].append(f"{label}: {task['title']}")
        return {'ok': True, 'title': task['title'], 'pinned': target_pinned}

    if name == 'add_subtask':
        import secrets
        task = _resolve_user_task(user_id, args.get('task_query'))
        if not task:
            return {'ok': False, 'error': 'No matching parent task found.'}
        sub_title = str(args.get('subtask_title', '')).strip()[:120]
        if not sub_title:
            return {'ok': False, 'error': 'Subtask title is required.'}
        TaskModel.add_subtask(task['_id'], secrets.token_hex(6), sub_title)
        state['mutated'] = True
        state['actions'].append(f"Added subtask to {task['title']}")
        return {'ok': True, 'task_title': task['title'], 'subtask_title': sub_title}

    if name == 'get_insights':
        insights = TaskModel.get_analytics(user_id)
        return {'ok': True, 'insights': insights}

    if name == 'request_delete_task':
        task = _resolve_user_task(user_id, args.get('task_query'))
        if not task:
            return {'ok': False, 'error': 'No matching task found.'}
        state['confirm_delete'] = {
            'id': str(task['_id']),
            'title': task.get('title', 'Task'),
        }
        return {
            'ok': True,
            'requires_confirmation': True,
            'task_title': task.get('title', 'Task'),
            'message': 'Asked user to confirm deletion before removing the task.',
        }

    return {'ok': False, 'error': f'Unknown tool: {name}'}


def _call_gemini(api_key, model, payload):
    """Send a generateContent request to the Gemini REST API."""
    url = f"{GEMINI_BASE_URL}/{model}:generateContent"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Content-Type': 'application/json',
            'x-goog-api-key': api_key,
        },
        method='POST',
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode('utf-8'))


def run_assistant_query(user_id, message, api_key, model='gemini-2.5-flash'):
    """Run a natural-language user message through Gemini function calling."""
    text = str(message or '').strip()[:MAX_MESSAGE_LENGTH]
    if not text:
        return {'success': False, 'message': 'Please enter a message.'}, 400

    if not api_key:
        return {
            'success': False,
            'message': 'AI assistant is not configured yet. Add GEMINI_API_KEY in Render Environment settings.'
        }, 503

    today_str = datetime.now(timezone.utc).strftime('%Y-%m-%d (%A)')
    system_prompt = (
        f"You are Tasky AI, a concise and helpful task-manager assistant. "
        f"Today is {today_str} (UTC). "
        "Use the provided tools to create, filter, complete, pin, add subtasks, inspect analytics, "
        "or request deletion confirmation for the user's tasks. "
        "Never claim a task was deleted directly; always use request_delete_task so the user confirms. "
        "Keep answers short (1-3 sentences)."
    )

    contents = [{'role': 'user', 'parts': [{'text': text}]}]
    state = {'mutated': False, 'actions': [], 'confirm_delete': None, 'filter_url': None}

    try:
        for _ in range(MAX_TOOL_ROUNDS):
            payload = {
                'systemInstruction': {'parts': [{'text': system_prompt}]},
                'contents': contents,
                'tools': [{'functionDeclarations': TOOL_DECLARATIONS}],
                'generationConfig': {'temperature': 0.2, 'maxOutputTokens': 300},
            }
            data = _call_gemini(api_key, model, payload)
            candidates = data.get('candidates') or []
            if not candidates:
                break

            content = candidates[0].get('content') or {}
            parts = content.get('parts') or []
            function_calls = [p['functionCall'] for p in parts if 'functionCall' in p]

            if not function_calls:
                reply_text = ' '.join(p.get('text', '') for p in parts if 'text' in p).strip()
                return {
                    'success': True,
                    'reply': reply_text or 'Done!',
                    'actions': state['actions'],
                    'mutated': state['mutated'],
                    'confirm_delete': state['confirm_delete'],
                    'filter_url': state['filter_url'],
                }, 200

            contents.append({'role': 'model', 'parts': parts})
            response_parts = []
            for fc in function_calls:
                fc_name = fc.get('name', '')
                fc_args = fc.get('args') or {}
                tool_result = _execute_tool(fc_name, fc_args, user_id, state)
                response_parts.append({
                    'functionResponse': {
                        'name': fc_name,
                        'response': tool_result,
                    }
                })
            contents.append({'role': 'user', 'parts': response_parts})

        return {
            'success': True,
            'reply': 'Done! ' + ('; '.join(state['actions']) if state['actions'] else ''),
            'actions': state['actions'],
            'mutated': state['mutated'],
            'confirm_delete': state['confirm_delete'],
            'filter_url': state['filter_url'],
        }, 200

    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            return {'success': False, 'message': 'Invalid GEMINI_API_KEY configuration.'}, 502
        if e.code == 429:
            return {'success': False, 'message': 'AI rate limit reached. Please try again shortly.'}, 429
        return {'success': False, 'message': 'AI service temporarily unavailable.'}, 502
    except Exception:
        return {'success': False, 'message': 'AI assistant failed to respond. Please try again.'}, 500
