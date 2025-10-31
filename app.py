# app.py
from flask import Flask, render_template, request, redirect, url_for, session
from flask_socketio import SocketIO, emit, join_room, leave_room, rooms
import random
import string
import uuid
import time
from threading import Lock

app = Flask(__name__)
app.config['SECRET_KEY'] = 'unomath_secret_2025'
socketio = SocketIO(app, cors_allowed_origins="*")

# === ÉTAT GLOBAL ===
games = {}  # {game_id: Game}
games_lock = Lock()

# === CLASSES ===
class Card:
    def __init__(self, color, type):
        self.color = color  # 'red', 'yellow', 'green', 'blue', 'black'
        self.type = type   # '0'-'9', 'skip', 'reverse', '+2', 'wild', '+4'

    def to_dict(self):
        return {'color': self.color, 'type': self.type}

    def __str__(self):
        return f"{self.color}_{self.type}"

class Player:
    def __init__(self, sid, name, is_ai=False):
        self.sid = sid
        self.name = name
        self.hand = []
        self.is_ai = is_ai
        self.has_said_uno = False

    def to_dict(self):
        return {
            'id': self.name,
            'hand_size': len(self.hand),
            'has_said_uno': self.has_said_uno,
            'is_ai': self.is_ai
        }

class Game:
    def __init__(self, game_id, max_players=4, ai_difficulty=0):
        self.game_id = game_id
        self.max_players = max_players
        self.ai_difficulty = ai_difficulty
        self.players = []  # [Player]
        self.host_sid = None
        self.deck = []
        self.discard_pile = []
        self.current_player_idx = 0
        self.direction = 1  # 1 = clockwise, -1 = counterclockwise
        self.is_paused = False
        self.current_challenge = None
        self.winner = None
        self.create_deck()
        self.shuffle_deck()

    def create_deck(self):
        colors = ['red', 'yellow', 'green', 'blue']
        numbers = ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9']
        actions = ['skip', 'reverse', '+2']
        specials = ['wild', '+4']

        self.deck = []

        # Cartes numérotées
        for color in colors:
            self.deck.append(Card(color, '0'))
            for num in numbers[1:]:
                self.deck.extend([Card(color, num)] * 2)
            for action in actions:
                self.deck.extend([Card(color, action)] * 2)
            for special in specials:
                self.deck.extend([Card('black', special)] * 4)

    def shuffle_deck(self):
        random.shuffle(self.deck)

    def draw_card(self, player, count=1):
        for _ in range(count):
            if not self.deck:
                self.refill_deck()
            if self.deck:
                player.hand.append(self.deck.pop(0))

    def refill_deck(self):
        if len(self.discard_pile) > 1:
            top_card = self.discard_pile.pop()
            self.deck = self.discard_pile
            self.discard_pile = [top_card]
            self.shuffle_deck()

    def start(self):
        if len(self.players) < 2:
            return False
        # Ajouter IA si besoin
        while len(self.players) < self.max_players and self.ai_difficulty > 0:
            ai_name = f"IA {len(self.players) + 1}"
            ai_player = Player(f"ai_{uuid.uuid4()}", ai_name, is_ai=True)
            self.players.append(ai_player)
        # Distribuer 7 cartes
        for player in self.players:
            self.draw_card(player, 7)
        # Première carte
        while True:
            card = self.deck.pop(0)
            if card.color != 'black':
                self.discard_pile.append(card)
                break
            self.deck.append(card)
        self.current_player_idx = 0
        return True

    def play_card(self, player_idx, card_idx, new_color=None):
        player = self.players[player_idx]
        card = player.hand[card_idx]

        # Vérifier si jouable
        top_card = self.discard_pile[-1]
        if card.color != 'black' and card.color != top_card.color and card.type != top_card.type:
            return False, "Carte non jouable"

        # Jouer la carte
        played_card = player.hand.pop(card_idx)
        self.discard_pile.append(played_card)

        # Effets
        next_idx = (player_idx + self.direction) % len(self.players)

        if card.type == '+2':
            self.draw_card(self.players[next_idx], 2)
            next_idx = (next_idx + self.direction) % len(self.players)
        elif card.type == 'skip':
            next_idx = (next_idx + self.direction) % len(self.players)
        elif card.type == 'reverse':
            self.direction *= -1
            if len(self.players) == 2:
                next_idx = player_idx
            else:
                next_idx = (player_idx + self.direction) % len(self.players)
        elif card.type in ['wild', '+4']:
            played_card.color = new_color or 'black'
            if card.type == '+4':
                self.draw_card(self.players[next_idx], 4)
                next_idx = (next_idx + self.direction) % len(self.players)

        # Défi math si +2 ou +4
        if card.type in ['+2', '+4']:
            self.current_challenge = {
                'player_idx': next_idx,
                'question': self.generate_math_question(),
                'timeout': 15,
                'start_time': time.time()
            }

        self.current_player_idx = next_idx
        self.check_winner()
        return True, "OK"

    def generate_math_question(self):
        a = random.randint(1, 10)
        b = random.randint(1, 10)
        op = random.choice(['+', '-', '*'])
        if op == '+': ans = a + b
        elif op == '-': ans = a - b if a >= b else b - a
        else: ans = a * b
        return {
            'question': f"{a} {op} {b} = ?",
            'answer': ans
        }

    def answer_challenge(self, player_idx, answer):
        if not self.current_challenge or self.current_challenge['player_idx'] != player_idx:
            return False
        correct = self.current_challenge['question']['answer']
        if answer == correct:
            # Bonus : pioche 1 carte à l'adversaire
            prev_idx = (player_idx - self.direction) % len(self.players)
            self.draw_card(self.players[prev_idx], 1)
            self.current_challenge = None
            return True
        else:
            # Malus : pioche 2 cartes
            self.draw_card(self.players[player_idx], 2)
            self.current_challenge = None
            return False

    def check_winner(self):
        for i, player in enumerate(self.players):
            if len(player.hand) == 0:
                self.winner = player.name
                return True
        return False

    def to_dict(self):
        return {
            'game_id': self.game_id,
            'players': [p.to_dict() for p in self.players],
            'deck_size': len(self.deck),
            'discard_pile': [c.to_dict() for c in self.discard_pile[-5:]],  # 5 dernières
            'current_player_idx': self.current_player_idx,
            'current_player': self.players[self.current_player_idx].name if self.players else None,
            'direction': self.direction,
            'is_paused': self.is_paused,
            'current_challenge': self.current_challenge,
            'winner': self.winner
        }

# === ROUTES ===
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/create')
def create_game():
    game_id = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    player_name = request.args.get('player', 'Joueur')
    with games_lock:
        games[game_id] = Game(game_id)
        games[game_id].host_sid = 'temp'
    return redirect(url_for('lobby', game=game_id, player=player_name))

@app.route('/lobby')
def lobby():
    game_id = request.args.get('game')
    player_name = request.args.get('player')
    if not game_id or not player_name:
        return redirect('/')
    return render_template('lobby.html')

@app.route('/game')
def game():
    game_id = request.args.get('game')
    player_name = request.args.get('player')
    if not game_id or not player_name:
        return redirect('/')
    return render_template('game.html')

# === SOCKETIO EVENTS ===
@socketio.on('join_lobby')
def handle_join_lobby(data):
    game_id = data['game_id']
    player_name = data['player_name']
    sid = request.sid

    with games_lock:
        if game_id not in games:
            emit('error', 'Partie introuvable')
            return
        game = games[game_id]
        if len(game.players) >= game.max_players:
            emit('error', 'Partie pleine')
            return
        if any(p.name == player_name for p in game.players):
            emit('error', 'Nom déjà pris')
            return

        player = Player(sid, player_name)
        game.players.append(player)
        if game.host_sid == 'temp' or not any(p.sid == game.host_sid for p in game.players):
            game.host_sid = sid

        join_room(game_id)
        update_lobby(game_id)

@socketio.on('start_game')
def handle_start_game(data):
    game_id = data['game_id']
    sid = request.sid

    with games_lock:
        if game_id not in games:
            return
        game = games[game_id]
        if game.host_sid != sid:
            emit('error', 'Seul l’hôte peut lancer')
            return
        if len(game.players) < 2:
            emit('error', 'Minimum 2 joueurs')
            return

        if game.start():
            emit('game_starting', room=game_id)
            time.sleep(5)
            update_game(game_id)

@socketio.on('join_game')
def handle_join_game(data):
    game_id = data['game_id']
    player_name = data['player_name']
    sid = request.sid

    with games_lock:
        if game_id not in games or games[game_id].winner:
            emit('error', 'Partie terminée ou introuvable')
            return
        join_room(game_id)
        update_game(game_id)

@socketio.on('play_card')
def handle_play_card(data):
    game_id = data['game_id']
    card_idx = data.get('card_idx')
    new_color = data.get('new_color')

    with games_lock:
        if game_id not in games:
            return
        game = games[game_id]
        if game.is_paused or game.winner:
            return

        player = next((p for p in game.players if p.sid == request.sid), None)
        if not player or game.players.index(player) != game.current_player_idx:
            return

        if card_idx is None:
            game.draw_card(player)
        else:
            success, msg = game.play_card(game.current_player_idx, card_idx, new_color)
            if not success:
                emit('error', msg)
                return

        update_game(game_id)

@socketio.on('say_uno')
def handle_say_uno(data):
    game_id = data['game_id']
    with games_lock:
        if game_id not in games:
            return
        game = games[game_id]
        player = next((p for p in game.players if p.sid == request.sid), None)
        if player and len(player.hand) == 1:
            player.has_said_uno = True
            update_game(game_id)

@socketio.on('challenge_answer')
def handle_challenge_answer(data):
    game_id = data['game_id']
    answer = data.get('answer')
    with games_lock:
        if game_id not in games:
            return
        game = games[game_id]
        if not game.current_challenge:
            return
        player_idx = game.current_challenge['player_idx']
        player = game.players[player_idx]
        if player.sid != request.sid and not player.is_ai:
            return
        correct = game.answer_challenge(player_idx, answer)
        emit('challenge_result', {'correct': correct}, room=game_id)
        update_game(game_id)

@socketio.on('pause_game')
def handle_pause_game(data):
    game_id = data['game_id']
    with games_lock:
        if game_id in games:
            game = games[game_id]
            if game.host_sid == request.sid:
                game.is_paused = True
                update_game(game_id)

@socketio.on('resume_game')
def handle_resume_game(data):
    game_id = data['game_id']
    with games_lock:
        if game_id in games:
            game = games[game_id]
            if game.host_sid == request.sid:
                game.is_paused = False
                update_game(game_id)

@socketio.on('chat_message')
def handle_chat_message(data):
    game_id = data['game_id']
    player_name = data['player_name']
    message = data['message']
    emit('chat_message', {
        'player_name': player_name,
        'message': message
    }, room=game_id)

@socketio.on('leave_lobby')
def handle_leave_lobby(data):
    game_id = data['game_id']
    sid = request.sid
    with games_lock:
        if game_id in games:
            game = games[game_id]
            game.players = [p for p in game.players if p.sid != sid]
            if game.host_sid == sid and game.players:
                game.host_sid = game.players[0].sid
            leave_room(game_id)
            if not game.players:
                del games[game_id]
            else:
                update_lobby(game_id)

# === FONCTIONS UTILITAIRES ===
def update_lobby(game_id):
    with games_lock:
        if game_id not in games:
            return
        game = games[game_id]
        emit('lobby_update', {
            'players': [p.to_dict() for p in game.players],
            'max_players': game.max_players,
            'is_host': game.host_sid == request.sid
        }, room=game_id)

def update_game(game_id):
    with games_lock:
        if game_id not in games:
            return
        game = games[game_id]
        state = game.to_dict()
        emit('game_update', state, room=game_id)
        if game.winner:
            time.sleep(3)
            del games[game_id]

# === LANCER LE SERVEUR SUR LE PORT 5001 ===
if __name__ == '__main__':
    socketio.run(app, debug=True, host='0.0.0.0', port=5001)