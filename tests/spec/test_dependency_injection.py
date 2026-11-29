"""Unit tests for ``omnigent.spec.dependency_injection``."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from omnigent.spec.dependency_injection import dependencies, inject


@dataclass(frozen=True)
class Config:
    name: str


class Other:
    pass


@inject(Config)
def read_name(config: Config, suffix: str) -> str:
    return config.name + suffix


@inject("Config")
def read_name_by_string(config: Config) -> str:
    return config.name


class _SubConfig(Config):
    pass


def test_injects_class_dependency_without_argument() -> None:
    with dependencies(Config("alpha")):
        assert read_name(suffix="-x") == "alpha-x"


def test_injects_string_dependency_matched_by_mro_name() -> None:
    with dependencies(_SubConfig("beta")):
        assert read_name_by_string() == "beta"


def test_explicit_positional_argument_is_not_overridden() -> None:
    with dependencies(Config("alpha")):
        assert read_name(Config("given"), "!") == "given!"


def test_explicit_keyword_argument_is_not_overridden() -> None:
    with dependencies(Config("alpha")):
        assert read_name(suffix="?", config=Config("given")) == "given?"


def test_missing_dependency_raises_naming_the_type() -> None:
    with pytest.raises(LookupError, match="'Config'"):
        read_name(suffix="-x")


def test_innermost_scope_wins() -> None:
    with dependencies(Config("outer")):
        with dependencies(Config("inner")):
            assert read_name(suffix="") == "inner"
        assert read_name(suffix="") == "outer"


def test_scope_is_restored_after_exit() -> None:
    with dependencies(Config("alpha")):
        pass
    with pytest.raises(LookupError):
        read_name(suffix="")


def test_unrelated_instance_is_not_injected() -> None:
    with dependencies(Other()):
        with pytest.raises(LookupError):
            read_name(suffix="")


def test_decorator_rejects_missing_annotation() -> None:
    with pytest.raises(TypeError, match="exactly one parameter"):

        @inject(Config)
        def no_annotation(config, suffix: str) -> None:  # type: ignore[no-untyped-def]
            return None
