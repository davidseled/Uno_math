# game/ai.py
"""
IA pour UnoMath avec 3 niveaux de difficulté.
Utilise le patron Strategy (GoF) pour changer de comportement.
Low Coupling : ne dépend que de UnoGame et UnoCard.
"""

from typing import List, Optional, Dict, Any
from random import choice, shuffle
from collections import Counter
from .core import UnoGame, UnoCard, UnoPlayer


class AIPlayer:
    """
    IA qui remplace un joueur humain.
    Niveau 1 : aléatoire
    Niveau 2 : priorise les cartes spéciales
    Niveau 3 : joue la couleur dominante + anticipe
    """
    def __init__(self, difficulty: int = 1):
        if difficulty not in [1, 2, 3]:
            raise ValueError("Difficulté : 1, 2 ou 3")
        self.difficulty = difficulty

    def choose_action(self, game: UnoGame, player: UnoPlayer) -> Dict[str, Any]:
        """
        Retourne l'action à jouer :
        {'type': 'play' | 'draw', 'card_idx': int, 'new_color': str}
        """
        top_card = game.top_card
        hand = player.hand
        valid_cards = [i for i, c in enumerate(hand) if top_card.playable_on(c)]

        # === NIVEAU 1 : Aléatoire ===
        if self.difficulty == 1:
            if valid_cards:
                idx = choice(valid_cards)
                return self._play_card(game, player, idx)
            else:
                return {'type': 'draw'}

        # === NIVEAU 2 : Priorise +2, +4, skip, reverse, challenge ===
        elif self.difficulty == 2:
            if valid_cards:
                # Priorité : +4 > +2 > challenge > skip > reverse > wildcard > nombre
                priority = {'+4': 6, '+2': 5, 'challenge': 4, 'skip': 3, 'reverse': 2, 'wildcard': 1}
                scored = [(i, priority.get(hand[i].card_type, 0)) for i in valid_cards]
                best_idx = max(scored, key=lambda x: x[1])[0]
                return self._play_card(game, player, best_idx)
            else:
                return {'type': 'draw'}

        # === NIVEAU 3 : Expert (couleur dominante + anticipation) ===
        elif self.difficulty == 3:
            if valid_cards:
                # 1. Couleur la plus jouée dans la main
                color_count = Counter(c.color for c in hand if c.color != 'black')
                dominant_color = color_count.most_common(1)[0][0] if color_count else None

                # 2. Prioriser carte de la couleur dominante
                dominant_cards = [i for i in valid_cards if hand[i].color == dominant_color]
                if dominant_cards:
                    idx = choice(dominant_cards)
                    return self._play_card(game, player, idx)

                # 3. Sinon, carte spéciale prioritaire
                priority_order = ['+4', '+2', 'challenge', 'skip', 'reverse', 'wildcard']
                for card_type in priority_order:
                    candidates = [i for i in valid_cards if hand[i].card_type == card_type]
                    if candidates:
                        idx = choice(candidates)
                        return self._play_card(game, player, idx)

                # 4. Sinon, carte jouable aléatoire
                idx = choice(valid_cards)
                return self._play_card(game, player, idx)
            else:
                return {'type': 'draw'}

    def _play_card(self, game: UnoGame, player: UnoPlayer, card_idx: int) -> Dict[str, Any]:
        """Prépare l'action de jouer une carte"""
        card = player.hand[card_idx]
        action = {'type': 'play', 'card_idx': card_idx}

        # Choisir une couleur pour les cartes noires
        if card.color == 'black':
            # IA choisit la couleur la plus présente dans sa main
            color_count = Counter(c.color for c in player.hand if c.color in COLORS)
            new_color = color_count.most_common(1)[0][0] if color_count else choice(COLORS)
            action['new_color'] = new_color

        # Dire "Uno" si dernière carte
        if len(player.hand) == 1:
            action['say_uno'] = True

        return action


# ======================
# STRATÉGIES (GoF Strategy Pattern)
# ======================

from abc import ABC, abstractmethod

class AIStrategy(ABC):
    @abstractmethod
    def choose_action(self, game: UnoGame, player: UnoPlayer) -> Dict[str, Any]: ...

class RandomStrategy(AIStrategy):
    def choose_action(self, game, player):
        return AIPlayer(1).choose_action(game, player)

class AggressiveStrategy(AIStrategy):
    def choose_action(self, game, player):
        return AIPlayer(2).choose_action(game, player)

class ExpertStrategy(AIStrategy):
    def choose_action(self, game, player):
        return AIPlayer(3).choose_action(game, player)


# ======================
# IA FACTORY
# ======================

class AIFactory:
    @staticmethod
    def create(difficulty: int) -> AIStrategy:
        strategies = {
            1: RandomStrategy(),
            2: AggressiveStrategy(),
            3: ExpertStrategy()
        }
        return strategies.get(difficulty, RandomStrategy())