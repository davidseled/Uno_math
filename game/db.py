# game/db.py
"""
Gestion de la persistance avec SQLite.
Sauvegarde : état du jeu, joueurs, défis, stats.
Low Coupling : ne dépend que de core.py et math_challenge.py.
Information Expert : sait tout sur la sauvegarde.
"""

import sqlite3
import json
from datetime import datetime
from typing import Dict, Any, Optional, List
from pathlib import Path

from .core import UnoGame, UnoCard, UnoPlayer
from .math_challenge import MathChallengeStats

# ======================
# CONFIGURATION
# ======================

DB_PATH = Path("data/unomath.db")
DB_PATH.parent.mkdir(exist_ok=True)

# Schéma SQL
INIT_SQL = """
           -- Jeux en cours
           CREATE TABLE IF NOT EXISTS games \
           ( \
               game_id \
               TEXT \
               PRIMARY \
               KEY, \
               state_json \
               TEXT \
               NOT \
               NULL, \
               created_at \
               TEXT \
               NOT \
               NULL, \
               updated_at \
               TEXT \
               NOT \
               NULL, \
               is_active \
               BOOLEAN \
               NOT \
               NULL \
               DEFAULT \
               1
           );

-- Statistiques joueurs
           CREATE TABLE IF NOT EXISTS player_stats \
           ( \
               player_id \
               TEXT \
               PRIMARY \
               KEY, \
               stats_json \
               TEXT \
               NOT \
               NULL, \
               updated_at \
               TEXT \
               NOT \
               NULL
           );

-- Historique des défis
           CREATE TABLE IF NOT EXISTS challenge_history \
           ( \
               id \
               INTEGER \
               PRIMARY \
               KEY \
               AUTOINCREMENT, \
               game_id \
               TEXT, \
               player_id \
               TEXT, \
               challenge_json \
               TEXT \
               NOT \
               NULL, \
               user_answer \
               INTEGER, \
               response_time \
               REAL, \
               score \
               INTEGER, \
               created_at \
               TEXT \
               NOT \
               NULL, \
               FOREIGN \
               KEY \
           ( \
               game_id \
           ) REFERENCES games \
           ( \
               game_id \
           )
               ); \
           """


# ======================
# CONNEXION SÉCURISÉE
# ======================

def get_db():
    """Connexion SQLite avec row factory"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Initialise la base"""
    with get_db() as conn:
        conn.executescript(INIT_SQL)
        conn.commit()


# ======================
# SAUVEGARDE DU JEU (Information Expert)
# ======================

def save_game(game_id: str, game: UnoGame):
    """
    Sauvegarde l'état complet du jeu.
    Utilisé lors de pause, fin de partie, ou crash.
    """
    state = game.to_dict(full=True)  # Toutes les mains
    state_json = json.dumps(state, ensure_ascii=False)

    now = datetime.now().isoformat()
    sql = """
          INSERT INTO games (game_id, state_json, created_at, updated_at, is_active)
          VALUES (?, ?, ?, ?, 1) ON CONFLICT(game_id) DO \
          UPDATE SET
              state_json = excluded.state_json, \
              updated_at = excluded.updated_at, \
              is_active = 1 \
          """

    with get_db() as conn:
        conn.execute(sql, (game_id, state_json, now, now))
        conn.commit()


def load_game(game_id: str) -> Optional[UnoGame]:
    """
    Charge un jeu sauvegardé.
    Retourne None si non trouvé ou inactif.
    """
    sql = "SELECT state_json FROM games WHERE game_id = ? AND is_active = 1"
    with get_db() as conn:
        row = conn.execute(sql, (game_id,)).fetchone()
        if not row:
            return None
        state = json.loads(row['state_json'])
        return reconstruct_game(state)


def end_game(game_id: str):
    """Marque un jeu comme terminé"""
    sql = "UPDATE games SET is_active = 0, updated_at = ? WHERE game_id = ?"
    with get_db() as conn:
        conn.execute(sql, (datetime.now().isoformat(), game_id))
        conn.commit()


# ======================
# RECONSTRUCTION DU JEU
# ======================

def reconstruct_game(state: Dict[str, Any]) -> UnoGame:
    """
    Reconstruit un UnoGame à partir d'un dict JSON.
    """
    from .core import CardFactory

    # Créer les cartes
    def dict_to_card(card_data: Dict) -> UnoCard:
        card = CardFactory.create(card_data['color'], card_data['type'])
        if card_data.get('temp_color'):
            card.temp_color = card_data['temp_color']
        return card

    # Créer les joueurs
    players = []
    for p_data in state['players']:
        hand = [dict_to_card(c) for c in p_data.get('hand', [])]
        player = UnoPlayer(hand, p_data['id'])
        player.has_said_uno = p_data.get('has_said_uno', False)
        players.append(player)

    # Créer le jeu
    game = UnoGame(len(players), state['game_id'], random=False)
    game.players = players
    game.deck = [dict_to_card(c) for c in state.get('deck', [])]  # Si sauvegardé
    game.discard_pile = [dict_to_card(c) for c in state['discard_pile']]

    # Restaurer l'état
    current_idx = state['current_player_idx']
    game.current_player = game.players[current_idx]
    game.cycle = ReversibleCycle(game.players)
    # Avancer le cycle jusqu'au joueur courant
    for _ in range(current_idx):
        next(game.cycle)

    game.winner = next((p for p in players if p.player_id == state.get('winner')), None)
    game.is_paused = state.get('is_paused', False)
    game.paused_at = state.get('paused_at')
    game.current_challenge = state.get('current_challenge')

    return game


# ======================
# STATISTIQUES JOUEURS
# ======================

def save_player_stats(player_id: str, stats: MathChallengeStats):
    """Sauvegarde les stats d'un joueur"""
    stats_json = json.dumps(stats.to_dict(), ensure_ascii=False)
    now = datetime.now().isoformat()
    sql = """
          INSERT INTO player_stats (player_id, stats_json, updated_at)
          VALUES (?, ?, ?) ON CONFLICT(player_id) DO \
          UPDATE SET
              stats_json = excluded.stats_json, \
              updated_at = excluded.updated_at \
          """
    with get_db() as conn:
        conn.execute(sql, (player_id, stats_json, now))
        conn.commit()


def load_player_stats(player_id: str) -> MathChallengeStats:
    """Charge les stats d'un joueur"""
    sql = "SELECT stats_json FROM player_stats WHERE player_id = ?"
    with get_db() as conn:
        row = conn.execute(sql, (player_id,)).fetchone()
        if row:
            return MathChallengeStats.from_dict(json.loads(row['stats_json']))
        else:
            return MathChallengeStats()


# ======================
# HISTORIQUE DES DÉFIS
# ======================

def log_challenge(
        game_id: str,
        player_id: str,
        challenge: Dict,
        user_answer: Optional[int],
        response_time: float,
        score: int
):
    """Enregistre un défi dans l'historique"""
    challenge_json = json.dumps(challenge, ensure_ascii=False)
    now = datetime.now().isoformat()
    sql = """
          INSERT INTO challenge_history
          (game_id, player_id, challenge_json, user_answer, response_time, score, created_at)
          VALUES (?, ?, ?, ?, ?, ?, ?) \
          """
    with get_db() as conn:
        conn.execute(sql, (game_id, player_id, challenge_json, user_answer, response_time, score, now))
        conn.commit()


# ======================
# UTILITAIRES
# ======================

def get_active_games() -> List[Dict]:
    """Liste des jeux en cours"""
    sql = "SELECT game_id, updated_at FROM games WHERE is_active = 1 ORDER BY updated_at DESC"
    with get_db() as conn:
        rows = conn.execute(sql).fetchall()
        return [dict(row) for row in rows]


def cleanup_old_games(days: int = 7):
    """Supprime les jeux inactifs depuis X jours"""
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()
    sql = "DELETE FROM games WHERE updated_at < ? AND is_active = 0"
    with get_db() as conn:
        conn.execute(sql, (cutoff,))
        conn.commit()


# ======================
# INITIALISATION
# ======================

init_db()  # Crée la base au démarrage