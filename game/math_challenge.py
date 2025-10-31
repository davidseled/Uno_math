# game/math_challenge.py
"""
Module indépendant pour générer et valider les défis mathématiques.
Low Coupling : aucune dépendance à UnoGame, Flask, ou autre.
High Cohesion : une seule responsabilité - les calculs.
"""

from random import randint, choice
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime, timedelta
import json
import logging


# ======================
# CONSTANTES
# ======================

class Difficulty:
    EASY = 1
    MEDIUM = 2
    HARD = 3


class Operation:
    ADD = '+'
    SUB = '-'
    MUL = '×'
    DIV = '÷'


OPERATIONS_BY_DIFFICULTY = {
    Difficulty.EASY: [Operation.ADD, Operation.SUB],
    Difficulty.MEDIUM: [Operation.ADD, Operation.SUB, Operation.MUL],
    Difficulty.HARD: [Operation.ADD, Operation.SUB, Operation.MUL, Operation.DIV]
}

TIMEOUTS = {
    Difficulty.EASY: 15,
    Difficulty.MEDIUM: 10,
    Difficulty.HARD: 8
}

RANGES = {
    Difficulty.EASY: (1, 10),
    Difficulty.MEDIUM: (1, 12),
    Difficulty.HARD: (1, 15)
}


# ======================
# GÉNÉRATEUR DE DÉFIS
# ======================

class MathChallengeGenerator:
    """
    Génère des défis mathématiques selon la difficulté.
    Exemples :
    - Facile : 3 + 7 = ? (15s)
    - Moyen : 8 × 4 = ? (10s)
    - Difficile : 24 ÷ 3 = ? (8s)
    """

    @staticmethod
    def generate(difficulty: int = Difficulty.EASY) -> Dict[str, Any]:
        """Génère un défi mathématique"""
        if difficulty not in [Difficulty.EASY, Difficulty.MEDIUM, Difficulty.HARD]:
            raise ValueError("Difficulté invalide")

        ops = OPERATIONS_BY_DIFFICULTY[difficulty]
        min_val, max_val = RANGES[difficulty]
        timeout = TIMEOUTS[difficulty]

        # Choisir opération et nombres
        op = choice(ops)
        if op == Operation.DIV:
            # Division : assure résultat entier
            a, b = MathChallengeGenerator._generate_division(min_val, max_val)
        else:
            a, b = randint(min_val, max_val), randint(min_val, max_val)
            if op == Operation.SUB and a < b:
                a, b = b, a  # Éviter nombres négatifs

        # Calculer résultat
        result = MathChallengeGenerator._calculate(a, b, op)

        challenge = {
            'id': MathChallengeGenerator._generate_id(),
            'question': f"{a} {op} {b} = ?",
            'answer': result,
            'operation': op,
            'numbers': [a, b],
            'difficulty': difficulty,
            'timeout': timeout,
            'created_at': datetime.now().isoformat(),
            'max_score': 100  # Points max
        }

        return challenge

    @staticmethod
    def _generate_id() -> str:
        """Génère un ID unique pour le défi"""
        return f"challenge_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"

    @staticmethod
    def _generate_division(min_val: int, max_val: int) -> Tuple[int, int]:
        """Génère une division avec résultat entier"""
        result = randint(2, max_val // 2)
        divisor = randint(2, min(max_val // result, 8))
        dividend = result * divisor
        return dividend, divisor

    @staticmethod
    def _calculate(a: int, b: int, op: str) -> int:
        """Calcule le résultat selon l'opération"""
        if op == Operation.ADD:
            return a + b
        elif op == Operation.SUB:
            return a - b
        elif op == Operation.MUL:
            return a * b
        elif op == Operation.DIV:
            return a // b
        else:
            raise ValueError(f"Opération inconnue : {op}")


# ======================
# VALIDATION SÉCURISÉE
# ======================

class MathChallengeValidator:
    """
    Valide les réponses côté serveur (sécurité).
    Calcule le score selon la rapidité.
    """

    @staticmethod
    def validate(challenge: Dict[str, Any], user_answer: Optional[int],
                 response_time: float) -> Dict[str, Any]:
        """
        Valide la réponse et retourne le score.

        Args:
            challenge: Dict généré par MathChallengeGenerator
            user_answer: Réponse de l'utilisateur (int ou None)
            response_time: Temps de réponse en secondes

        Returns:
            Dict avec 'correct', 'score', 'explanation'
        """
        if user_answer is None:
            return {
                'correct': False,
                'score': 0,
                'explanation': 'Aucune réponse fournie',
                'timeout': True
            }

        # Validation
        correct = user_answer == challenge['answer']
        max_time = challenge['timeout']

        # Score basé sur la rapidité
        if correct:
            # Score = 100 * (1 - temps/max_temps)
            time_ratio = min(response_time / max_time, 1.0)
            score = max(0, int(100 * (1 - time_ratio)))

            explanation = f"Correct ! ({challenge['numbers'][0]} {challenge['operation']} {challenge['numbers'][1]} = {challenge['answer']})"
        else:
            score = 0
            explanation = f"Incorrect. La bonne réponse était : {challenge['answer']}"

        return {
            'correct': correct,
            'score': score,
            'max_score': challenge['max_score'],
            'explanation': explanation,
            'response_time': response_time,
            'user_answer': user_answer
        }


# ======================
# STATISTIQUES & PROGRESSION
# ======================

class MathChallengeStats:
    """
    Suit les performances du joueur pour l'entraînement.
    Sauvegarde en SQLite (via db.py).
    """

    def __init__(self):
        self.challenges_solved = 0
        self.total_score = 0
        self.accuracy = 0.0
        self.streak = 0
        self.best_streak = 0
        self.stats_by_difficulty = {1: 0, 2: 0, 3: 0}

    def update(self, validation_result: Dict[str, Any], difficulty: int):
        """Met à jour les stats après un défi"""
        self.stats_by_difficulty[difficulty] += 1

        if validation_result['correct']:
            self.challenges_solved += 1
            self.total_score += validation_result['score']
            self.streak += 1
            self.best_streak = max(self.best_streak, self.streak)
        else:
            self.streak = 0

        self.accuracy = (self.challenges_solved /
                         sum(self.stats_by_difficulty.values())) * 100 if self.challenges_solved > 0 else 0

    def to_dict(self) -> Dict[str, Any]:
        """Sérialisation pour SQLite"""
        return {
            'challenges_solved': self.challenges_solved,
            'total_score': self.total_score,
            'accuracy': round(self.accuracy, 2),
            'streak': self.streak,
            'best_streak': self.best_streak,
            'stats_by_difficulty': self.stats_by_difficulty,
            'updated_at': datetime.now().isoformat()
        }

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> 'MathChallengeStats':
        """Désérialisation depuis SQLite"""
        stats = MathChallengeStats()
        stats.challenges_solved = data.get('challenges_solved', 0)
        stats.total_score = data.get('total_score', 0)
        stats.accuracy = data.get('accuracy', 0.0)
        stats.streak = data.get('streak', 0)
        stats.best_streak = data.get('best_streak', 0)
        stats.stats_by_difficulty = data.get('stats_by_difficulty', {1: 0, 2: 0, 3: 0})
        return stats


# ======================
# MODE ENTRAÎNEMENT
# ======================

class MathTrainingSession:
    """
    Gère une session d'entraînement avec progression.
    Exemple : 10 défis de niveau 1 → 10 niveau 2 → etc.
    """

    def __init__(self, player_id: str, target_challenges: int = 10):
        self.player_id = player_id
        self.target_challenges = target_challenges
        self.current_challenge = 0
        self.current_difficulty = Difficulty.EASY
        self.stats = MathChallengeStats()
        self.completed = False

    def next_challenge(self) -> Dict[str, Any]:
        """Génère le prochain défi selon la progression"""
        if self.completed:
            raise ValueError("Session terminée")

        # Progression : 1/3 facile, 1/3 moyen, 1/3 difficile
        if self.current_challenge < self.target_challenges // 3:
            difficulty = Difficulty.EASY
        elif self.current_challenge < (self.target_challenges * 2) // 3:
            difficulty = Difficulty.MEDIUM
        else:
            difficulty = Difficulty.HARD

        challenge = MathChallengeGenerator.generate(difficulty)
        self.current_challenge += 1
        self.current_difficulty = difficulty

        # Terminer si objectif atteint
        if self.current_challenge >= self.target_challenges:
            self.completed = True

        return challenge

    def submit_answer(self, answer: int) -> Dict[str, Any]:
        """Soumet une réponse et met à jour les stats"""
        challenge = MathChallengeGenerator.generate(self.current_difficulty)
        response_time = randint(1, 10)  # Simulé, normalement depuis JS
        validation = MathChallengeValidator.validate(challenge, answer, response_time)

        self.stats.update(validation, self.current_difficulty)
        return validation

    def get_progress(self) -> Dict[str, Any]:
        """Retourne le progrès de la session"""
        return {
            'current': self.current_challenge,
            'target': self.target_challenges,
            'difficulty': self.current_difficulty,
            'completed': self.completed,
            'stats': self.stats.to_dict()
        }


# ======================
# FONCTIONS UTILITAIRES (Low Coupling)
# ======================

def generate_challenge(difficulty: int = Difficulty.EASY) -> Dict[str, Any]:
    """
    Fonction principale : génère un défi.
    Utilisée par UnoGame et mode entraînement.
    """
    return MathChallengeGenerator.generate(difficulty)


def validate_answer(challenge: Dict[str, Any], answer: Optional[int],
                    response_time: float) -> Dict[str, Any]:
    """
    Fonction principale : valide une réponse.
    Côté serveur pour sécurité.
    """
    return MathChallengeValidator.validate(challenge, answer, response_time)


def create_training_session(player_id: str, target: int = 10) -> MathTrainingSession:
    """Crée une session d'entraînement"""
    return MathTrainingSession(player_id, target)


# ======================
# EXEMPLES D'UTILISATION
# ======================

if __name__ == "__main__":
    # Test rapide
    print("=== Test MathChallenge ===")

    # Niveau facile
    challenge_easy = generate_challenge(Difficulty.EASY)
    print(f"Facile : {challenge_easy['question']} (Réponse : {challenge_easy['answer']})")

    # Validation
    validation = validate_answer(challenge_easy, challenge_easy['answer'], 5.0)
    print(f"Validation : {validation['correct']} (Score : {validation['score']})")

    # Session d'entraînement
    session = create_training_session("TestPlayer", 3)
    first_challenge = session.next_challenge()
    print(f"Entraînement : {first_challenge['question']}")