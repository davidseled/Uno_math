# tests/test_core.py
"""
Tests unitaires pour game/core.py
Utilise pytest + monkeypatch pour mocker les fonctions externes.
"""

import pytest
from unittest.mock import patch
from game.core import (
    UnoGame, UnoCard, UnoPlayer, CardFactory,
    generate_math_challenge, ReversibleCycle
)


# ======================
# FIXTURES
# ======================

@pytest.fixture
def game_2_players():
    """Jeu avec 2 joueurs, deck non aléatoire pour reproductibilité"""
    return UnoGame(num_players=2, random=False)


@pytest.fixture
def mock_math_challenge(monkeypatch):
    """Mock de generate_math_challenge"""
    mock = {
        'question': '5 + 3 = ?',
        'answer': 8,
        'timeout': 15
    }
    monkeypatch.setattr('game.core.generate_math_challenge', lambda *args, **kwargs: mock)
    return mock


# ======================
# TESTS : CRÉATION
# ======================

def test_game_creation():
    game = UnoGame(2, random=False)
    assert len(game.players) == 2
    assert len(game.deck) == 108 - 14  # 108 - 7x2
    assert len(game.discard_pile) == 1
    assert game.current_player in game.players


def test_player_hand():
    game = UnoGame(2, random=False)
    for player in game.players:
        assert len(player.hand) == 7
        assert all(isinstance(c, UnoCard) for c in player.hand)


def test_deck_composition():
    game = UnoGame(2, random=False)
    # Vérifier une carte de chaque type
    colors = ['red', 'yellow', 'green', 'blue']
    for color in colors:
        assert any(c.color == color and c.card_type == 0 for c in game.deck)
        assert any(c.color == color and c.card_type == 'skip' for c in game.deck)
    assert any(c.color == 'black' and c.card_type == 'wildcard' for c in game.deck)
    assert any(c.color == 'black' and c.card_type == '+4' for c in game.deck)


# ======================
# TESTS : JOUER UNE CARTE
# ======================

def test_play_number_card(game_2_players):
    game = game_2_players
    player = game.current_player
    # Trouver une carte jouable (même couleur que top_card)
    top = game.top_card
    playable = [i for i, c in enumerate(player.hand) if c.color == top.color or c.card_type == top.card_type]
    assert playable, "Aucune carte jouable"

    result = game.play_card(0, playable[0])
    assert 'played' in result
    assert len(player.hand) == 6


def test_cannot_play_invalid_card(game_2_players):
    game = game_2_players
    player = game.current_player
    top = game.top_card
    invalid = [i for i, c in enumerate(player.hand)
               if c.color != top.effective_color and c.card_type != top.card_type and c.color != 'black']
    if invalid:
        with pytest.raises(ValueError, match="non jouable"):
            game.play_card(0, invalid[0])


def test_draw_card(game_2_players):
    game = game_2_players
    old_hand_size = len(game.current_player.hand)
    result = game.play_card(0, None)
    assert result == {'action': 'draw'}
    assert len(game.current_player.hand) == old_hand_size + 1


# ======================
# TESTS : EFFETS SPÉCIAUX
# ======================

def test_skip_card(game_2_players):
    game = game_2_players
    player = game.current_player
    skip_idx = next((i for i, c in enumerate(player.hand) if c.card_type == 'skip'), None)
    if skip_idx is not None:
        result = game.play_card(0, skip_idx)
        assert result['skip'] == True
        assert game.current_player != player


def test_reverse_card(game_2_players):
    game = UnoGame(3, random=False)
    player0 = game.players[0]
    reverse_idx = next((i for i, c in enumerate(player0.hand) if c.card_type == 'reverse'), None)
    if reverse_idx is not None:
        old_order = [p.player_id for p in game.players]
        game.play_card(0, reverse_idx)
        new_order = [p.player_id for p in game.players]
        assert new_order != old_order  # Ordre changé


def test_plus2_card(game_2_players):
    game = game_2_players
    player = game.current_player
    plus2_idx = next((i for i, c in enumerate(player.hand) if c.card_type == '+2'), None)
    if plus2_idx is not None:
        next_player_old_size = len(game.players[1].hand)
        game.play_card(0, plus2_idx)
        assert len(game.players[1].hand) == next_player_old_size + 2


def test_wildcard_color_change(game_2_players):
    game = game_2_players
    player = game.current_player
    wild_idx = next((i for i, c in enumerate(player.hand) if c.card_type == 'wildcard'), None)
    if wild_idx is not None:
        result = game.play_card(0, wild_idx, new_color='red')
        played_card = game.discard_pile[-1]
        assert played_card.temp_color == 'red'


def test_plus4_card(game_2_players):
    game = game_2_players
    player = game.current_player
    plus4_idx = next((i for i, c in enumerate(player.hand) if c.card_type == '+4'), None)
    if plus4_idx is not None:
        next_player_old_size = len(game.players[1].hand)
        game.play_card(0, plus4_idx, new_color='blue')
        assert len(game.players[1].hand) == next_player_old_size + 4
        assert game.discard_pile[-1].temp_color == 'blue'


# ======================
# TESTS : DÉFI MATHÉMATIQUE
# ======================

def test_challenge_card_triggers_math(mock_math_challenge, game_2_players):
    game = game_2_players
    player = game.current_player
    # Forcer une carte challenge dans la main
    challenge_card = CardFactory.create('red', 'challenge')
    player.hand.append(challenge_card)

    result = game.play_card(0, len(player.hand) - 1)
    assert 'challenge' in result
    assert result['challenge']['question'] == '5 + 3 = ?'
    assert game.current_challenge is not None


def test_challenge_correct_answer(mock_math_challenge, game_2_players):
    game = game_2_players
    player = game.current_player
    challenge_card = CardFactory.create('red', 'challenge')
    player.hand.append(challenge_card)

    # Jouer la carte
    game.play_card(0, len(player.hand) - 1)

    # Répondre correctement
    old_hand_size = len(player.hand)
    result = game.play_card(0, None, answer=8)
    assert result['challenge'] == 'correct'
    assert len(player.hand) == old_hand_size + 1  # Joker ajouté
    assert 'wildcard' in [c.card_type for c in player.hand]


def test_challenge_wrong_answer(mock_math_challenge, game_2_players):
    game = game_2_players
    player = game.current_player
    challenge_card = CardFactory.create('red', 'challenge')
    player.hand.append(challenge_card)

    game.play_card(0, len(player.hand) - 1)

    old_hand_size = len(player.hand)
    result = game.play_card(0, None, answer=999)
    assert result['challenge'] == 'wrong'
    assert len(player.hand) == old_hand_size + 2  # +2 cartes


# ======================
# TESTS : UNO & VICTOIRE
# ======================

def test_uno_penalty(game_2_players):
    game = game_2_players
    player = game.current_player
    # Vider la main sauf 1 carte
    player.hand = player.hand[:1]
    assert len(player.hand) == 1

    # Jouer la dernière carte sans dire UNO
    card_idx = 0
    with patch.object(game.top_card, 'playable_on', return_value=True):
        result = game.play_card(0, card_idx)
        assert result['penalty'] == 'uno'
        assert len(player.hand) == 3  # +2 pénalité


def test_say_uno(game_2_players):
    game = game_2_players
    player = game.current_player
    player.hand = player.hand[:1]  # 1 carte
    game.say_uno(0)
    assert player.has_said_uno == True


def test_victory(game_2_players):
    game = game_2_players
    player = game.current_player
    player.hand = []  # Vide
    with patch.object(game.top_card, 'playable_on', return_value=True):
        # Simuler jouer la dernière carte
        result = game.play_card(0, None)  # Piocher pour forcer next_turn
        # Forcer victoire
        game.winner = player
        assert game.winner == player
        assert not game.is_active


# ======================
# TESTS : PAUSE / REPRISE
# ======================

def test_pause_resume(game_2_players):
    game = game_2_players
    game.pause()
    assert game.is_paused == True
    assert game.paused_at is not None

    game.resume()
    assert game.is_paused == False
    assert game.paused_at is None


# ======================
# TESTS : SÉRIALISATION
# ======================

def test_to_dict_serialization(game_2_players):
    game = game_2_players
    data = game.to_dict()
    assert 'players' in data
    assert 'discard_pile' in data
    assert 'deck_size' in data
    assert len(data['players']) == 2
    # Main du joueur 0 cachée
    assert len(data['players'][0]['hand']) == 0
    assert data['players'][0]['hand_size'] == 7


# ======================
# EXÉCUTION
# ======================

if __name__ == "__main__":
    pytest.main(["-v"])# tests/test_core.py
"""
Tests unitaires pour game/core.py
Utilise pytest + monkeypatch pour mocker les fonctions externes.
"""

import pytest
from unittest.mock import patch
from game.core import (
    UnoGame, UnoCard, UnoPlayer, CardFactory,
    generate_math_challenge, ReversibleCycle
)

# ======================
# FIXTURES
# ======================

@pytest.fixture
def game_2_players():
    """Jeu avec 2 joueurs, deck non aléatoire pour reproductibilité"""
    return UnoGame(num_players=2, random=False)

@pytest.fixture
def mock_math_challenge(monkeypatch):
    """Mock de generate_math_challenge"""
    mock = {
        'question': '5 + 3 = ?',
        'answer': 8,
        'timeout': 15
    }
    monkeypatch.setattr('game.core.generate_math_challenge', lambda *args, **kwargs: mock)
    return mock


# ======================
# TESTS : CRÉATION
# ======================

def test_game_creation():
    game = UnoGame(2, random=False)
    assert len(game.players) == 2
    assert len(game.deck) == 108 - 14  # 108 - 7x2
    assert len(game.discard_pile) == 1
    assert game.current_player in game.players

def test_player_hand():
    game = UnoGame(2, random=False)
    for player in game.players:
        assert len(player.hand) == 7
        assert all(isinstance(c, UnoCard) for c in player.hand)

def test_deck_composition():
    game = UnoGame(2, random=False)
    # Vérifier une carte de chaque type
    colors = ['red', 'yellow', 'green', 'blue']
    for color in colors:
        assert any(c.color == color and c.card_type == 0 for c in game.deck)
        assert any(c.color == color and c.card_type == 'skip' for c in game.deck)
    assert any(c.color == 'black' and c.card_type == 'wildcard' for c in game.deck)
    assert any(c.color == 'black' and c.card_type == '+4' for c in game.deck)


# ======================
# TESTS : JOUER UNE CARTE
# ======================

def test_play_number_card(game_2_players):
    game = game_2_players
    player = game.current_player
    # Trouver une carte jouable (même couleur que top_card)
    top = game.top_card
    playable = [i for i, c in enumerate(player.hand) if c.color == top.color or c.card_type == top.card_type]
    assert playable, "Aucune carte jouable"

    result = game.play_card(0, playable[0])
    assert 'played' in result
    assert len(player.hand) == 6

def test_cannot_play_invalid_card(game_2_players):
    game = game_2_players
    player = game.current_player
    top = game.top_card
    invalid = [i for i, c in enumerate(player.hand)
               if c.color != top.effective_color and c.card_type != top.card_type and c.color != 'black']
    if invalid:
        with pytest.raises(ValueError, match="non jouable"):
            game.play_card(0, invalid[0])

def test_draw_card(game_2_players):
    game = game_2_players
    old_hand_size = len(game.current_player.hand)
    result = game.play_card(0, None)
    assert result == {'action': 'draw'}
    assert len(game.current_player.hand) == old_hand_size + 1


# ======================
# TESTS : EFFETS SPÉCIAUX
# ======================

def test_skip_card(game_2_players):
    game = game_2_players
    player = game.current_player
    skip_idx = next((i for i, c in enumerate(player.hand) if c.card_type == 'skip'), None)
    if skip_idx is not None:
        result = game.play_card(0, skip_idx)
        assert result['skip'] == True
        assert game.current_player != player

def test_reverse_card(game_2_players):
    game = UnoGame(3, random=False)
    player0 = game.players[0]
    reverse_idx = next((i for i, c in enumerate(player0.hand) if c.card_type == 'reverse'), None)
    if reverse_idx is not None:
        old_order = [p.player_id for p in game.players]
        game.play_card(0, reverse_idx)
        new_order = [p.player_id for p in game.players]
        assert new_order != old_order  # Ordre changé

def test_plus2_card(game_2_players):
    game = game_2_players
    player = game.current_player
    plus2_idx = next((i for i, c in enumerate(player.hand) if c.card_type == '+2'), None)
    if plus2_idx is not None:
        next_player_old_size = len(game.players[1].hand)
        game.play_card(0, plus2_idx)
        assert len(game.players[1].hand) == next_player_old_size + 2

def test_wildcard_color_change(game_2_players):
    game = game_2_players
    player = game.current_player
    wild_idx = next((i for i, c in enumerate(player.hand) if c.card_type == 'wildcard'), None)
    if wild_idx is not None:
        result = game.play_card(0, wild_idx, new_color='red')
        played_card = game.discard_pile[-1]
        assert played_card.temp_color == 'red'

def test_plus4_card(game_2_players):
    game = game_2_players
    player = game.current_player
    plus4_idx = next((i for i, c in enumerate(player.hand) if c.card_type == '+4'), None)
    if plus4_idx is not None:
        next_player_old_size = len(game.players[1].hand)
        game.play_card(0, plus4_idx, new_color='blue')
        assert len(game.players[1].hand) == next_player_old_size + 4
        assert game.discard_pile[-1].temp_color == 'blue'


# ======================
# TESTS : DÉFI MATHÉMATIQUE
# ======================

def test_challenge_card_triggers_math(mock_math_challenge, game_2_players):
    game = game_2_players
    player = game.current_player
    # Forcer une carte challenge dans la main
    challenge_card = CardFactory.create('red', 'challenge')
    player.hand.append(challenge_card)

    result = game.play_card(0, len(player.hand) - 1)
    assert 'challenge' in result
    assert result['challenge']['question'] == '5 + 3 = ?'
    assert game.current_challenge is not None

def test_challenge_correct_answer(mock_math_challenge, game_2_players):
    game = game_2_players
    player = game.current_player
    challenge_card = CardFactory.create('red', 'challenge')
    player.hand.append(challenge_card)

    # Jouer la carte
    game.play_card(0, len(player.hand) - 1)

    # Répondre correctement
    old_hand_size = len(player.hand)
    result = game.play_card(0, None, answer=8)
    assert result['challenge'] == 'correct'
    assert len(player.hand) == old_hand_size + 1  # Joker ajouté
    assert 'wildcard' in [c.card_type for c in player.hand]

def test_challenge_wrong_answer(mock_math_challenge, game_2_players):
    game = game_2_players
    player = game.current_player
    challenge_card = CardFactory.create('red', 'challenge')
    player.hand.append(challenge_card)

    game.play_card(0, len(player.hand) - 1)

    old_hand_size = len(player.hand)
    result = game.play_card(0, None, answer=999)
    assert result['challenge'] == 'wrong'
    assert len(player.hand) == old_hand_size + 2  # +2 cartes


# ======================
# TESTS : UNO & VICTOIRE
# ======================

def test_uno_penalty(game_2_players):
    game = game_2_players
    player = game.current_player
    # Vider la main sauf 1 carte
    player.hand = player.hand[:1]
    assert len(player.hand) == 1

    # Jouer la dernière carte sans dire UNO
    card_idx = 0
    with patch.object(game.top_card, 'playable_on', return_value=True):
        result = game.play_card(0, card_idx)
        assert result['penalty'] == 'uno'
        assert len(player.hand) == 3  # +2 pénalité

def test_say_uno(game_2_players):
    game = game_2_players
    player = game.current_player
    player.hand = player.hand[:1]  # 1 carte
    game.say_uno(0)
    assert player.has_said_uno == True

def test_victory(game_2_players):
    game = game_2_players
    player = game.current_player
    player.hand = []  # Vide
    with patch.object(game.top_card, 'playable_on', return_value=True):
        # Simuler jouer la dernière carte
        result = game.play_card(0, None)  # Piocher pour forcer next_turn
        # Forcer victoire
        game.winner = player
        assert game.winner == player
        assert not game.is_active


# ======================
# TESTS : PAUSE / REPRISE
# ======================

def test_pause_resume(game_2_players):
    game = game_2_players
    game.pause()
    assert game.is_paused == True
    assert game.paused_at is not None

    game.resume()
    assert game.is_paused == False
    assert game.paused_at is None


# ======================
# TESTS : SÉRIALISATION
# ======================

def test_to_dict_serialization(game_2_players):
    game = game_2_players
    data = game.to_dict()
    assert 'players' in data
    assert 'discard_pile' in data
    assert 'deck_size' in data
    assert len(data['players']) == 2
    # Main du joueur 0 cachée
    assert len(data['players'][0]['hand']) == 0
    assert data['players'][0]['hand_size'] == 7


# ======================
# EXÉCUTION
# ======================

if __name__ == "__main__":
    pytest.main(["-v"])