# game/core.py
"""
Module principal du jeu UnoMath.
Implémente GRASP + GoF : Information Expert, Creator, Factory, State, Low Coupling.
"""

from random import shuffle, choice, randint
from itertools import product, chain
from typing import List, Optional, Dict, Any
from dataclasses import dataclass
from datetime import datetime
import json

# ======================
# CONSTANTES
# ======================

COLORS = ['red', 'yellow', 'green', 'blue']
ALL_COLORS = COLORS + ['black']
NUMBERS = list(range(10)) + list(range(1, 10))
SPECIAL_TYPES = ['skip', 'reverse', '+2', 'challenge']  # ← CARTE DÉFI
COLOR_CARD_TYPES = NUMBERS + [t for t in SPECIAL_TYPES for _ in range(2)]
BLACK_CARD_TYPES = ['wildcard', '+4']


# ======================
# FACTORY METHOD (GoF) : Création de cartes
# ======================

class CardFactory:
    @staticmethod
    def create(color: str, card_type: str | int) -> 'UnoCard':
        """Factory Method : crée une carte selon le type"""
        return UnoCard(color, card_type)


# ======================
# CARTE (High Cohesion + Low Coupling)
# ======================

@dataclass
class UnoCard:
    color: str
    card_type: str | int
    temp_color: Optional[str] = None

    def __post_init__(self):
        self._validate()

    def _validate(self):
        if self.color not in ALL_COLORS:
            raise ValueError(f"Couleur invalide : {self.color}")
        if self.color == 'black' and self.card_type not in BLACK_CARD_TYPES:
            raise ValueError(f"Type noir invalide : {self.card_type}")
        if self.color != 'black' and self.card_type not in COLOR_CARD_TYPES:
            raise ValueError(f"Type couleur invalide : {self.card_type}")

    @property
    def is_challenge(self) -> bool:
        return self.card_type == 'challenge'

    @property
    def effective_color(self) -> str:
        return self.temp_color if self.temp_color else self.color

    def playable_on(self, other: 'UnoCard') -> bool:
        return (
            self.effective_color == other.color or
            self.card_type == other.card_type or
            other.color == 'black'
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            'color': self.color,
            'type': self._to_filename_type(self.card_type),
            'temp_color': self.temp_color
        }

    @staticmethod
    def _to_filename_type(card_type: str | int) -> str:
        """Mappe le type interne → nom de fichier PNG"""
        mapping = {
            'skip': 'skip',
            'reverse': 'reverse',
            '+2': '+2',
            'wildcard': 'wildcard',
            '+4': '+4',
            'challenge': 'challenge'
        }
        return mapping.get(card_type, str(card_type))

    @staticmethod
    def to_filename(color: str, card_type: str | int) -> str:
        """Nom du fichier image (ex: red_0.png)"""
        return f"{color}_{UnoCard._to_filename_type(card_type)}.png"

    def __repr__(self) -> str:
        temp = f"->{self.temp_color}" if self.temp_color else ""
        return f"{self.color} {self.card_type}{temp}"


# ======================
# JOUEUR
# ======================

class UnoPlayer:
    def __init__(self, hand: List[UnoCard], player_id: str):
        if len(hand) != 7:
            raise ValueError("7 cartes requises")
        self.hand = hand
        self.player_id = player_id
        self.has_said_uno = False

    def can_play(self, top_card: UnoCard) -> bool:
        return any(top_card.playable_on(c) for c in self.hand)

    def say_uno(self):
        self.has_said_uno = True

    def to_dict(self, full_hand: bool = False) -> Dict[str, Any]:
        return {
            'id': self.player_id,
            'hand': [c.to_dict() for c in self.hand] if full_hand else [],
            'hand_size': len(self.hand),
            'has_said_uno': self.has_said_uno
        }


# ======================
# DÉFI MATHÉMATIQUE (Low Coupling)
# ======================

def generate_math_challenge(difficulty: int = 1) -> Dict[str, Any]:
    ops = ['+', '-', '×']
    if difficulty == 1:
        a, b = randint(1, 10), randint(1, 10)
        op = choice(['+', '-'])
    elif difficulty == 2:
        a, b = randint(1, 10), randint(1, 10)
        op = '×'
    else:
        a, b = randint(1, 15), randint(1, 15)
        op = choice(ops)

    result = a + b if op == '+' else a - b if op == '-' else a * b
    if op == '-' and a < b:
        a, b = b, a
        result = a - b

    return {
        'question': f"{a} {op} {b} = ?",
        'answer': result,
        'timeout': 15
    }


# ======================
# CYCLE RÉVERSIBLE
# ======================

class ReversibleCycle:
    def __init__(self, items):
        self._items = list(items)
        self._pos = 0
        self._direction = 1

    def __next__(self):
        item = self._items[self._pos]
        self._pos = (self._pos + self._direction) % len(self._items)
        return item

    def reverse(self):
        self._direction *= -1
        self._pos = (self._pos - self._direction) % len(self._items)


# ======================
# ÉTATS DU JEU (GoF State)
# ======================

from abc import ABC, abstractmethod

class GameState(ABC):
    @abstractmethod
    def handle(self, game: 'UnoGame'): ...

class PlayingState(GameState):
    def handle(self, game): pass

class PausedState(GameState):
    def handle(self, game):
        from .db import save_game
        save_game(game.game_id, game)

class ChallengeState(GameState):
    def handle(self, game):
        pass  # Attente réponse


# ======================
# JEU PRINCIPAL (Information Expert + Creator)
# ======================

class UnoGame:
    def __init__(self, num_players: int = 2, game_id: str = "solo", random: bool = True):
        if not 2 <= num_players <= 4:
            raise ValueError("2 à 4 joueurs")
        self.game_id = game_id
        self.deck = self._create_deck(random)
        self.players = [UnoPlayer(self._deal_hand(), str(i)) for i in range(num_players)]
        self.cycle = ReversibleCycle(self.players)
        self.current_player = next(self.cycle)
        self.discard_pile = [self.deck.pop()]
        self.winner = None
        self.is_paused = False
        self.paused_at = None
        self.current_challenge = None
        self.state = PlayingState()
        self._check_first_card()

    # === Création (Creator) ===
    def _create_deck(self, random: bool) -> List[UnoCard]:
        color_cards = [(c, t) for c in COLORS for t in COLOR_CARD_TYPES]
        black_cards = [('black', t) for t in BLACK_CARD_TYPES for _ in range(4)]
        all_pairs = color_cards + black_cards
        deck = [CardFactory.create(c, t) for c, t in all_pairs]  # ← Factory
        if random:
            shuffle(deck)
        return deck

    def _deal_hand(self) -> List[UnoCard]:
        return [self.deck.pop() for _ in range(7)]

    def _check_first_card(self):
        if self.discard_pile[0].color == 'black':
            self.discard_pile[0].temp_color = choice(COLORS)

    # === Tour suivant ===
    def next_turn(self):
        if self.winner or self.is_paused:
            return
        self.current_player.has_said_uno = False
        self.current_player = next(self.cycle)
        self.state = PlayingState()

    # === Propriétés ===
    @property
    def top_card(self) -> UnoCard:
        return self.discard_pile[-1]

    @property
    def is_active(self) -> bool:
        return self.winner is None and not self.is_paused

    # === Jouer (Information Expert) ===
    def play_card(self, player_idx: int, card_idx: Optional[int], new_color: Optional[str] = None, answer: Optional[int] = None) -> Dict[str, Any]:
        if not self.is_active:
            raise ValueError("Jeu terminé")

        player = self.players[player_idx]
        if player != self.current_player:
            raise ValueError("Pas votre tour")

        # === Défi en cours ? ===
        if self.current_challenge:
            if answer is None:
                raise ValueError("Répondez au défi")
            correct = answer == self.current_challenge['answer']
            if correct:
                player.hand.append(CardFactory.create('black', 'wildcard'))
            else:
                self._draw_cards(player, 2)
            self.current_challenge = None
            self.next_turn()
            return {'challenge': 'correct' if correct else 'wrong'}

        # === Piocher ===
        if card_idx is None:
            self._draw_cards(player, 1)
            self.next_turn()
            return {'action': 'draw'}

        # === Jouer carte ===
        card = player.hand[card_idx]
        if not self.top_card.playable_on(card):
            raise ValueError("Carte non jouable")

        played_card = player.hand.pop(card_idx)
        self.discard_pile.append(played_card)

        # === UNO ? ===
        if len(player.hand) == 1 and not player.has_said_uno:
            self._draw_cards(player, 2)
            return {'penalty': 'uno'}

        # === Effets spéciaux ===
        effect = {}

        if card.color == 'black':
            if new_color not in COLORS:
                raise ValueError("Couleur invalide")
            played_card.temp_color = new_color
            if card.card_type == '+4':
                self.next_turn()
                self._draw_cards(self.current_player, 4)
                effect = {'draw': 4}
        elif card.card_type == '+2':
            self.next_turn()
            self._draw_cards(self.current_player, 2)
            effect = {'draw': 2}
        elif card.card_type == 'skip':
            self.next_turn()
            effect = {'skip': True}
        elif card.card_type == 'reverse':
            self.cycle.reverse()
            effect = {'reverse': True}
        elif card.card_type == 'challenge':
            self.current_challenge = {
                **generate_math_challenge(),
                'player': player.player_id
            }
            self.state = ChallengeState()
            return {'challenge': self.current_challenge}

        # === Victoire ? ===
        if len(player.hand) == 0:
            self.winner = player
            return {'winner': player.player_id}

        self.next_turn()
        return {**effect, 'played': str(card)}

    def _draw_cards(self, player: UnoPlayer, n: int):
        if len(self.deck) < n:
            top = self.discard_pile.pop()
            shuffle(self.discard_pile)
            self.deck.extend(self.discard_pile)
            self.discard_pile = [top]
        for _ in range(n):
            if self.deck:
                player.hand.append(self.deck.pop(0))

    def say_uno(self, player_idx: int):
        if len(self.players[player_idx].hand) == 1:
            self.players[player_idx].say_uno()

    def pause(self):
        self.is_paused = True
        self.paused_at = datetime.now().isoformat()
        self.state = PausedState()
        self.state.handle(self)

    def resume(self):
        self.is_paused = False
        self.paused_at = None
        self.state = PlayingState()

    # === Sérialisation (Observer) ===
    def to_dict(self, full: bool = False) -> Dict[str, Any]:
        return {
            'game_id': self.game_id,
            'players': [p.to_dict(full or p == self.current_player) for p in self.players],
            'discard_pile': [c.to_dict() for c in self.discard_pile[-5:]],
            'deck_size': len(self.deck),
            'current_player_idx': self.players.index(self.current_player),
            'winner': self.winner.player_id if self.winner else None,
            'is_paused': self.is_paused,
            'current_challenge': self.current_challenge
        }