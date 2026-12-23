import pytest

from app.modules.participants.codes import (
    MAX_ATTEMPTS,
    CodeSpaceExhausted,
    generate_code,
    insert_with_code,
)


def test_code_is_six_digits_zero_padded():
    assert generate_code(lambda n: 42) == "000042"
    assert generate_code(lambda n: 0) == "000000"
    assert generate_code(lambda n: 999_999) == "999999"


def test_default_source_draws_from_the_whole_space():
    seen = {generate_code() for _ in range(50)}
    assert all(len(c) == 6 and c.isdigit() for c in seen)


class _Collision(Exception):
    pass


def _collide_with(session, fake_codes):
    """Run insert_with_code against a stubbed session whose inserts collide for given codes."""
    from sqlalchemy.exc import IntegrityError

    class Diag:
        constraint_name = "uq_participants_code"

    class Orig(Exception):
        diag = Diag()

    class Nested:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    class FakeSession:
        def __init__(self):
            self.calls = 0

        def begin_nested(self):
            return Nested()

        def execute(self, stmt):
            self.calls += 1
            code = stmt.compile().params["code"]
            if code in fake_codes:
                raise IntegrityError("insert", {}, Orig())

            class R:
                def scalar_one_or_none(self_inner):
                    return code

            return R()

    return FakeSession()


def test_forced_collision_succeeds_on_next_draw():
    draws = iter([5, 6])
    session = _collide_with(None, {"000005"})
    code = insert_with_code(session, _values(), lambda n: next(draws))
    assert code == "000006"
    assert session.calls == 2


def test_ten_collisions_raise_code_space_exhausted():
    session = _collide_with(None, {"000005"})
    with pytest.raises(CodeSpaceExhausted):
        insert_with_code(session, _values(), lambda n: 5)
    assert session.calls == MAX_ATTEMPTS


def test_other_integrity_errors_are_not_retried():
    from sqlalchemy.exc import IntegrityError

    class Diag:
        constraint_name = "ck_participants_code_format"

    class Orig(Exception):
        diag = Diag()

    class Nested:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    class S:
        def begin_nested(self):
            return Nested()

        def execute(self, stmt):
            raise IntegrityError("insert", {}, Orig())

    with pytest.raises(IntegrityError):
        insert_with_code(S(), _values(), lambda n: 1)


def _values():
    import uuid
    from datetime import UTC, datetime

    now = datetime(2026, 1, 1, tzinfo=UTC)
    return {
        "id": uuid.uuid4(),
        "experiment_id": uuid.uuid4(),
        "creation_request_id": uuid.uuid4(),
        "created_at": now,
        "updated_at": now,
    }
