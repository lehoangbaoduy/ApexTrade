class InvalidTransition(ValueError):
    pass


class StateMachine:
    """A named set of allowed (from -> to) transitions for an entity lifecycle."""

    def __init__(self, name: str, transitions: dict[str, set[str]]):
        self.name = name
        self._transitions = transitions

    def is_valid(self, current: str, target: str) -> bool:
        return target in self._transitions.get(current, set())

    def transition(self, current: str, target: str) -> str:
        if not self.is_valid(current, target):
            raise InvalidTransition(f"{self.name}: {current} -> {target} is not allowed")
        return target


REFRESH_TOKEN_LIFECYCLE = StateMachine(
    "RefreshTokenLifecycle",
    {
        "active": {"rotated", "revoked", "expired"},
        "rotated": {"revoked"},
        "revoked": set(),
        "expired": set(),
    },
)

PASSWORD_RESET_TOKEN_LIFECYCLE = StateMachine(
    "PasswordResetTokenLifecycle",
    {
        "issued": {"used", "expired"},
        "used": set(),
        "expired": set(),
    },
)
