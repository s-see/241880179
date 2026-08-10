from agentos.config import MAX_ITERATIONS, TIMEOUT_SECONDS, MAX_TOKENS_PER_CALL, DB_PATH

def test_config_constants_exist():
    assert MAX_ITERATIONS == 10
    assert TIMEOUT_SECONDS == 120
    assert MAX_TOKENS_PER_CALL == 4096
    assert DB_PATH.endswith("agentos.db")
