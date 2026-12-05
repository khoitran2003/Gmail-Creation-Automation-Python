import random
import re
import secrets
import string
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Tuple

from faker import Faker
from unidecode import unidecode

_PASSWORD_SYMBOLS = "!@#$%^&*_-"
_GENDERS = ("male", "female", "other")


@dataclass(frozen=True)
class AccountProfile:
    first_name: str
    last_name: str
    birth_day: int
    birth_month: int
    birth_year: int
    gender: str
    username: str
    password: str

    @property
    def email(self) -> str:
        return f"{self.username}@gmail.com"


def _sanitize_ascii_token(value: str) -> str:
    """Convert text to lowercase ASCII alphanumeric characters only."""
    ascii_text = unidecode(value).lower()
    return re.sub(r"[^a-z0-9]", "", ascii_text)


def generate_birthday(min_age: int = 18, max_age: int = 35) -> Tuple[int, int, int]:
    """Generate a valid (day, month, year) ensuring age is within [min_age, max_age]."""
    if min_age < 18:
        raise ValueError("min_age must be at least 18")
    if max_age < min_age:
        raise ValueError("max_age must be >= min_age")

    today = date.today()
    latest_dob = date(today.year - min_age, today.month, min(today.day, 28))
    earliest_dob = date(today.year - max_age, 1, 1)

    total_days = (latest_dob - earliest_dob).days
    dob = earliest_dob + timedelta(days=random.randint(0, max(total_days, 1)))
    return dob.day, dob.month, dob.year


def generate_username(first_name: str, last_name: str) -> str:
    """Generate a Gmail-compliant ASCII username (6-30 chars, a-z, 0-9, single dots)."""
    first_clean = _sanitize_ascii_token(first_name) or "user"
    last_clean = _sanitize_ascii_token(last_name) or "acct"
    suffix = str(random.randint(1000, 99999))

    base = f"{first_clean}.{last_clean}".strip(".")
    max_base_len = 30 - len(suffix)
    if len(base) > max_base_len:
        base = base[:max_base_len].rstrip(".")

    username = f"{base}{suffix}"
    if len(username) < 6:
        username = f"user.{username}"[:30]
    return username


def generate_password(length: int = 14) -> str:
    """Generate a strong random password with upper, lower, digit, and symbol."""
    if length < 12:
        raise ValueError("Password length must be at least 12")

    required_chars = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice(_PASSWORD_SYMBOLS),
    ]
    pool = string.ascii_letters + string.digits + _PASSWORD_SYMBOLS
    rest = [secrets.choice(pool) for _ in range(length - len(required_chars))]

    chars = required_chars + rest
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def generate_profile(
    min_age: int = 18,
    max_age: int = 35,
    locale: str = "en_US",
) -> AccountProfile:
    """Generate a complete, valid AccountProfile for signup flow testing."""
    fake = Faker(locale)
    first_name = fake.first_name()
    last_name = fake.last_name()
    day, month, year = generate_birthday(min_age=min_age, max_age=max_age)
    gender = random.choice(_GENDERS)
    username = generate_username(first_name, last_name)
    password = generate_password(length=random.randint(13, 16))

    return AccountProfile(
        first_name=first_name,
        last_name=last_name,
        birth_day=day,
        birth_month=month,
        birth_year=year,
        gender=gender,
        username=username,
        password=password,
    )
