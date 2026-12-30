from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit
import threading
import uuid
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY')
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')

HOST_PASSWORD = os.environ.get('HOST_PASSWORD')
if not HOST_PASSWORD or not app.config['SECRET_KEY']:
    raise RuntimeError('Set both HOST_PASSWORD and SECRET_KEY before starting Svoyak Online.')

ROUNDS = [
    {
        "name": "Тур 1 — Калибровочный",
        "questions": [
            ("Угадайте кол-во просушиваний исполнителя: Меладзе", "6095843"),
            ("Угадайте кол-во просушиваний исполнителя: Комсомольск", "420423"),
            ("Угадайте кол-во просушиваний исполнителя: Stromae", "2610546"),
            ("Угадайте кол-во просушиваний исполнителя: The Prodigy", "2404408"),
            ("Угадайте кол-во просушиваний исполнителя: Руки Вверх!", "9565956"),
            ("Угадайте кол-во просушиваний исполнителя: Eminem", "7243642"),
            ("Угадайте кол-во просушиваний исполнителя: Баста", "15892756"),
            ("Угадайте кол-во просушиваний исполнителя: Глюк'oZa", "5885147"),
            ("Угадайте кол-во просушиваний исполнителя: Gorillaz", "2182401"),
            ("Угадайте кол-во просушиваний исполнителя: Rammstein", "3572918"),
        ],
    },
    {
        "name": "Тур 2 — Нью вейв и уже классика",
        "questions": [
            ("Угадайте кол-во просушиваний исполнителя: Дора", "366"),
            ("Угадайте кол-во просушиваний исполнителя: Пошлая Молли", "6"),
            ("Угадайте кол-во просушиваний исполнителя: Фараон", "90"),
            ("Угадайте кол-во просушиваний исполнителя: Лёша Свик", "32"),
            ("Угадайте кол-во просушиваний исполнителя: Мари Краймбрери", "6"),
            ("Угадайте кол-во просушиваний исполнителя: Клава Кока", "52"),
            ("Угадайте кол-во просушиваний исполнителя: Jony", "100"),
            ("Угадайте кол-во просушиваний исполнителя: Zivert", "60"),
            ("Угадайте кол-во просушиваний исполнителя: Artik & Asti", "4"),
            ("Угадайте кол-во просушиваний исполнителя: HammAli & Navai", "4"),
        ],
    },
    {
        "name": "Тур 3 — Я наверно это где-то слышал",
        "questions": [
            ("Угадайте кол-во просушиваний исполнителя: Miyagi & Andy Panda", "6"),
            ("Угадайте кол-во просушиваний исполнителя: Тима Белорусских", "5"),
            ("Угадайте кол-во просушиваний исполнителя: NILETTO", "5"),
            ("Угадайте кол-во просушиваний исполнителя: Валентин Стрыкало", "11"),
            ("Угадайте кол-во просушиваний исполнителя: Нервы", "5"),
            ("Угадайте кол-во просушиваний исполнителя: Потап и Настя", "8"),
            ("Угадайте кол-во просушиваний исполнителя: Руки Вверх", "16"),
            ("Угадайте кол-во просушиваний исполнителя: Дима Билан", "3"),
            ("Угадайте кол-во просушиваний исполнителя: Сергей Лазарев", "6"),
            ("Угадайте кол-во просушиваний исполнителя: Полина Гагарина", "4"),
        ],
    },
    {
        "name": "Тур 4 — Финал: Как это отгадывать?",
        "questions": [
            ("Угадайте кол-во просушиваний исполнителя: Земфира", "8"),
            ("Угадайте кол-во просушиваний исполнителя: Сплин", "2"),
            ("Угадайте кол-во просушиваний исполнителя: Кино", "2"),
            ("Угадайте кол-во просушиваний исполнителя: ДДТ", "5"),
            ("Угадайте кол-во просушиваний исполнителя: Аквариум", "2"),
        ],
    },
]

game_state = {
    'current_round': 0,
    'used_cells': set(),
    'scores': {},
    'current_question': None,
    'players': [],
    'admin_connected': False,
    'pending_answers': [],
    'last_winner': None,
}

lock = threading.Lock()


@app.route('/')
def index():
    return render_template('index.html')


def compute_points_for_answers(pending, correct_answer):
    try:
        correct_num = float(str(correct_answer).replace(',', '.'))
    except (ValueError, TypeError):
        return []

    scored = []
    for a in pending:
        try:
            player_num = float(str(a['answer']).replace(',', '.'))
            diff = abs(player_num - correct_num)
            scored.append({**a, 'diff': diff, 'is_num': True})
        except (ValueError, TypeError):
            scored.append({**a, 'diff': float('inf'), 'is_num': False})

    scored.sort(key=lambda x: x['diff'])

    result = []
    if len(scored) == 1:
        pt = 7 if scored[0]['is_num'] else 3
        result.append({'id': scored[0]['id'], 'player': scored[0]['player'], 'points': pt})
    elif len(scored) == 2:
        pt0 = 7 if scored[0]['is_num'] else 3
        pt1 = 5 if scored[1]['is_num'] else 3
        result.append({'id': scored[0]['id'], 'player': scored[0]['player'], 'points': pt0})
        result.append({'id': scored[1]['id'], 'player': scored[1]['player'], 'points': pt1})
    else:
        result.append({'id': scored[0]['id'], 'player': scored[0]['player'],
                       'points': 7 if scored[0]['is_num'] else 3})
        result.append({'id': scored[1]['id'], 'player': scored[1]['player'],
                       'points': 5 if scored[1]['is_num'] else 3})
        result.append({'id': scored[2]['id'], 'player': scored[2]['player'],
                       'points': 3})
        for extra in scored[3:]:
            result.append({'id': extra['id'], 'player': extra['player'], 'points': 3})

    return result


def round_is_finished():
    r_idx = game_state['current_round']
    total = len(ROUNDS[r_idx]['questions'])
    return len(game_state['used_cells']) >= total


def build_round_summary():
    r_idx = game_state['current_round']
    sorted_scores = sorted(game_state['scores'].items(), key=lambda x: x[1], reverse=True)
    top3 = [{'name': n, 'score': s} for n, s in sorted_scores[:3]]
    return {
        'round': r_idx,
        'round_name': ROUNDS[r_idx]['name'],
        'top3': top3,
        'is_last_round': r_idx + 1 >= len(ROUNDS),
    }


def broadcast_chooser():
    emit('chooser_changed', {'chooser': game_state['last_winner']}, broadcast=True)


def finish_question():
    with lock:
        if not game_state['current_question']:
            return
        correct_answer = game_state['current_question']['correct_answer']
        pending = list(game_state['pending_answers'])
        results = compute_points_for_answers(pending, correct_answer)

        winner = None
        if results:
            best = max(results, key=lambda r: r['points'])
            winner = best['player']

        for r in results:
            if r['player'] in game_state['scores']:
                game_state['scores'][r['player']] += r['points']

        game_state['current_question'] = None
        game_state['pending_answers'] = []
        game_state['last_winner'] = winner
        scores = dict(game_state['scores'])
        round_done = round_is_finished()
        summary = build_round_summary() if round_done else None

    emit('update_scores', scores, broadcast=True)
    emit('question_results', {'results': results, 'winner': winner}, broadcast=True)
    emit('question_finished', {}, broadcast=True)
    broadcast_chooser()

    if round_done and summary:
        emit('round_finished', summary, broadcast=True)


@socketio.on('join')
def handle_join(data):
    player_name = data.get('name', 'Аноним')
    is_admin = data.get('is_admin', False)
    password = data.get('password', '')

    with lock:
        if is_admin:
            if password == HOST_PASSWORD:
                game_state['admin_connected'] = True
                r_idx = game_state['current_round']
                emit('admin_joined', {
                    'round': r_idx,
                    'round_count': len(ROUNDS[r_idx]['questions']),
                    'round_name': ROUNDS[r_idx]['name'],
                    'scores': game_state['scores'],
                    'pending_answers': game_state['pending_answers'],
                    'current_question': game_state['current_question'],
                    'used_cells': list(game_state['used_cells']),
                    'chooser': game_state['last_winner'],
                    'players': list(game_state['players']),
                }, to=request.sid)
                return
            else:
                emit('error', {'message': 'Неверный пароль администратора'}, to=request.sid)
                return

        if player_name not in game_state['players']:
            game_state['players'].append(player_name)
        if player_name not in game_state['scores']:
            game_state['scores'][player_name] = 0

        r_idx = game_state['current_round']
        emit('joined', {
            'name': player_name,
            'scores': game_state['scores'],
            'used_cells': list(game_state['used_cells']),
            'current_question': game_state['current_question'],
            'round': r_idx,
            'round_count': len(ROUNDS[r_idx]['questions']),
            'round_name': ROUNDS[r_idx]['name'],
            'chooser': game_state['last_winner'],
        }, to=request.sid)

    emit('player_joined', {'name': player_name}, broadcast=True)


@socketio.on('select_cell')
def handle_select_cell(data):
    cell_num = data.get('cell_num')
    player_name = data.get('player_name')
    is_admin = data.get('is_admin', False)

    with lock:
        if cell_num in game_state['used_cells']:
            emit('error', {'message': 'Ячейка уже использована'}, to=request.sid)
            return

        if game_state['current_question'] is not None:
            emit('error', {'message': 'Дождитесь завершения текущего вопроса'}, to=request.sid)
            return

        chooser = game_state['last_winner']
        if chooser is not None and not is_admin and player_name != chooser:
            emit('error', {'message': f'Сейчас выбирает {chooser}'}, to=request.sid)
            return

        r_idx = game_state['current_round']
        round_qs = ROUNDS[r_idx]['questions']

        if cell_num < 1 or cell_num > len(round_qs):
            emit('error', {'message': f'В этом туре только {len(round_qs)} ячеек'}, to=request.sid)
            return

        question, answer = round_qs[cell_num - 1]
        selected_by = player_name if player_name else 'Ведущий'

        game_state['used_cells'].add(cell_num)
        game_state['current_question'] = {
            'cell_num': cell_num,
            'question': question,
            'correct_answer': answer,
            'selected_by': selected_by,
            'round': r_idx,
        }
        game_state['pending_answers'] = []

        public_question = {
            'cell_num': cell_num,
            'question': question,
            'selected_by': selected_by,
            'round': r_idx,
        }
        current_q = game_state['current_question']

    emit('new_question', public_question, broadcast=True)
    if game_state['admin_connected']:
        emit('admin_new_question', current_q, broadcast=True)


@socketio.on('next_round')
def handle_next_round():
    with lock:
        if game_state['current_round'] + 1 >= len(ROUNDS):
            emit('error', {'message': 'Это был последний тур'}, to=request.sid)
            return
        game_state['current_round'] += 1
        game_state['used_cells'] = set()
        game_state['current_question'] = None
        game_state['pending_answers'] = []
        game_state['last_winner'] = None
        r_idx = game_state['current_round']
        info = {
            'round': r_idx,
            'name': ROUNDS[r_idx]['name'],
            'count': len(ROUNDS[r_idx]['questions']),
        }

    emit('round_changed', info, broadcast=True)
    emit('round_started', info, broadcast=True)
    broadcast_chooser()


@socketio.on('start_round')
def handle_start_round(data):
    target = data.get('round')
    if target is None or not (0 <= target < len(ROUNDS)):
        emit('error', {'message': 'Неверный номер тура'}, to=request.sid)
        return

    with lock:
        game_state['current_round'] = target
        game_state['used_cells'] = set()
        game_state['current_question'] = None
        game_state['pending_answers'] = []
        game_state['last_winner'] = None

        for p in game_state['scores']:
            game_state['scores'][p] = 0
        scores = dict(game_state['scores'])

        info = {
            'round': target,
            'name': ROUNDS[target]['name'],
            'count': len(ROUNDS[target]['questions']),
        }

    emit('update_scores', scores, broadcast=True)
    emit('round_changed', info, broadcast=True)
    emit('round_started', info, broadcast=True)
    broadcast_chooser()


@socketio.on('submit_answer')
def handle_submit_answer(data):
    answer = data.get('answer', '').strip()
    player_name = data.get('player_name')

    with lock:
        if not game_state['current_question']:
            emit('error', {'message': 'Сначала выберите вопрос'}, to=request.sid)
            return

        for a in game_state['pending_answers']:
            if a['player'] == player_name:
                emit('error', {'message': 'Вы уже ответили на этот вопрос'}, to=request.sid)
                return

        answer_id = str(uuid.uuid4())
        answer_record = {
            'id': answer_id,
            'player': player_name,
            'answer': answer,
            'cell_num': game_state['current_question']['cell_num']
        }
        game_state['pending_answers'].append(answer_record)
        total_players = len(game_state['players'])
        answered = len(game_state['pending_answers'])
        should_finish = total_players > 0 and answered >= total_players

    if game_state['admin_connected']:
        emit('admin_new_answer', answer_record, broadcast=True)
    emit('answer_submitted', {'player': player_name}, to=request.sid)

    if should_finish:
        finish_question()


@socketio.on('finish_question_now')
def handle_finish_question_now():
    finish_question()


@socketio.on('start_overlay_closed')
def handle_start_overlay_closed():
    emit('start_overlay_closed', {}, broadcast=True)


@socketio.on('admin_bonus')
def handle_admin_bonus(data):
    player_name = data.get('player')
    points = data.get('points', 0)
    try:
        points = int(points)
    except (ValueError, TypeError):
        return

    with lock:
        if player_name in game_state['scores']:
            game_state['scores'][player_name] += points
            scores = dict(game_state['scores'])
        else:
            emit('error', {'message': 'Команда не найдена'}, to=request.sid)
            return

    emit('update_scores', scores, broadcast=True)
    emit('admin_bonus_done', {'player': player_name, 'points': points}, broadcast=True)


@socketio.on('reset_game')
def handle_reset_game():
    with lock:
        game_state['used_cells'] = set()
        game_state['scores'] = {}
        game_state['current_round'] = 0
        game_state['current_question'] = None
        game_state['pending_answers'] = []
        game_state['last_winner'] = None
        scores = dict(game_state['scores'])
        r_idx = game_state['current_round']
        info = {
            'round': r_idx,
            'name': ROUNDS[r_idx]['name'],
            'count': len(ROUNDS[r_idx]['questions']),
        }

    emit('game_reset', {}, broadcast=True)
    emit('update_scores', scores, broadcast=True)
    emit('round_changed', info, broadcast=True)
    broadcast_chooser()


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    socketio.run(app, host='0.0.0.0', port=port, debug=False)