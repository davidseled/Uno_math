# test/test_math.py
from unittest.mock import patch
from game.math_challenge import (
    MathChallengeGenerator, Difficulty, validate_answer, create_training_session
)

def test_generate_easy():
    with patch('random.randint', side_effect=[5, 3]), \
         patch('random.choice', return_value='+'):
        challenge = MathChallengeGenerator.generate(Difficulty.EASY)
        assert challenge['question'] == "5 + 3 = ?"
        assert challenge['answer'] == 8

def test_generate_medium():
    with patch('random.randint', side_effect=[15, 7]), \
         patch('random.choice', return_value='×'):
        challenge = MathChallengeGenerator.generate(Difficulty.MEDIUM)
        assert challenge['question'] == "15 × 7 = ?"
        assert challenge['answer'] == 105

def test_generate_hard():
    with patch('random.randint', side_effect=[12, 4]), \
         patch('random.choice', return_value='÷'):
        challenge = MathChallengeGenerator.generate(Difficulty.HARD)
        assert challenge['question'] == "12 ÷ 4 = ?"
        assert challenge['answer'] == 3

def test_generate_division_integer_result():
    with patch('random.randint', side_effect=[6, 3]), \
         patch('random.choice', return_value='÷'):
        challenge = MathChallengeGenerator.generate(Difficulty.HARD)
        assert '÷' in challenge['question']
        assert challenge['answer'] == 2

def test_generate_invalid_difficulty():
    with patch('random.randint', side_effect=[1, 1]), \
         patch('random.choice', return_value='+'):
        challenge = MathChallengeGenerator.generate(Difficulty.HARD)
        assert challenge['difficulty'] == 3

fixed_challenge = {
    'question': '7 × 6 = ?',
    'answer': 42,
    'difficulty': 2,
    'timeout': 15,
    'max_score': 75,
    'operation': '×',
    'numbers': [7, 6]
}

def test_validate_correct_fast():
    result = validate_answer(fixed_challenge, 42, response_time=2.0)
    assert result['correct'] is True
    assert result['score'] >= 60

def test_validate_correct_slow():
    result = validate_answer(fixed_challenge, 42, response_time=14.0)
    assert result['correct'] is True
    assert result['score'] <= 10

def test_validate_correct_exact_timeout():
    result = validate_answer(fixed_challenge, 42, response_time=15.0)
    assert result['correct'] is True
    assert result['score'] == 0
    assert result['timeout'] is False

def test_validate_wrong():
    result = validate_answer(fixed_challenge, 40, response_time=1.0)
    assert result['correct'] is False
    assert result['score'] == 0

def test_validate_timeout():
    result = validate_answer(fixed_challenge, None, response_time=20.0)
    assert result['timeout'] is True

def test_training_session_initial_state():
    session = create_training_session("player123")
    assert session.current_challenge == 0
    assert session.target_challenges == 10

def test_training_session_progression():
    session = create_training_session("player123", target_challenges=6)
    assert session.target_challenges == 6

def test_training_session_next_challenge():
    session = create_training_session("player123", target_challenges=1)
    with patch('random.randint', side_effect=[1, 1]), \
         patch('random.choice', return_value='+'):
        challenge = session.next_challenge()
        assert challenge['question'] == "1 + 1 = ?"
        assert session.current_challenge == 1

def test_training_session_submit_answer():
    session = create_training_session("player123", target_challenges=1)
    with patch('random.randint', side_effect=[1, 1]), \
         patch('random.choice', return_value='+'):
        challenge = session.next_challenge()
        result = session.submit_answer(2, 1.0)
        assert result['correct'] is True

def test_training_session_get_progress():
    session = create_training_session("player123", target_challenges=3)
    with patch('random.randint', side_effect=[1, 1]), \
         patch('random.choice', return_value='+'):
        session.next_challenge()
        progress = session.get_progress()
        assert progress['current'] == 1
        assert progress['target'] == 3

def test_create_training_session():
    session = create_training_session("test")
    assert session.player_id == "test"