# docs/formula/compiler.md
import operator
from collections.abc import Callable, Collection

import polars as pl

from workflow.engine.messages import EngineError
from workflow.formula.functions import FUNCTIONS, Argument
from workflow.formula.parser import Binary, Call, Conditional, Expression, FieldRef, Literal, Unary, parse

Resolve = Callable[[str], pl.Expr | None]

BINARY_OPERATORS: dict[str, Callable[[pl.Expr, pl.Expr], pl.Expr]] = {
    "or": operator.or_,
    "and": operator.and_,
    "eq": operator.eq,
    "ne": operator.ne,
    "lt": operator.lt,
    "le": operator.le,
    "gt": operator.gt,
    "ge": operator.ge,
    "add": operator.add,
    "sub": operator.sub,
    "mul": operator.mul,
    "div": operator.truediv,
    "mod": operator.mod,
}


class Compiler:
    def __init__(self, columns: Collection[str] | None, resolve: Resolve | None = None) -> None:
        self.columns = None if columns is None else set(columns)
        self.resolve = resolve

    def compile(self, node: Expression) -> pl.Expr:
        match node:
            case Literal(value):
                return pl.lit(value)
            case FieldRef(name, position):
                resolved = self.resolve(name) if self.resolve is not None else None
                if resolved is not None:
                    return resolved
                if self.columns is not None and name not in self.columns:
                    raise EngineError("formula_unknown_field", field=name, position=position)
                return pl.col(name)
            case Unary("neg", operand):
                return -self.compile(operand)
            case Unary(_, operand):
                return ~self.compile(operand)
            case Binary(name, left, right):
                return BINARY_OPERATORS[name](self.compile(left), self.compile(right))
            case Conditional(branches, otherwise):
                return self.conditional(branches, otherwise)
            case Call(name, arguments, _):
                return self.call(name, arguments)
        raise TypeError(type(node).__name__)

    def conditional(
        self, branches: tuple[tuple[Expression, Expression], ...], otherwise: Expression | None
    ) -> pl.Expr:
        first_condition, first_value = branches[0]
        chain = pl.when(self.compile(first_condition)).then(self.compile(first_value))
        for condition, value in branches[1:]:
            chain = chain.when(self.compile(condition)).then(self.compile(value))
        return chain.otherwise(pl.lit(None) if otherwise is None else self.compile(otherwise))

    def call(self, name: str, arguments: tuple[Expression, ...]) -> pl.Expr:
        function = FUNCTIONS.get(name.lower())
        if function is None:
            raise EngineError("formula_unknown_function", function=name)
        if not function.minimum <= len(arguments) <= function.maximum:
            raise EngineError(
                "formula_argument_count",
                function=function.name,
                minimum=function.minimum,
                maximum=function.maximum,
                given=len(arguments),
            )
        compiled = [
            Argument(
                self.compile(argument),
                function.name,
                index,
                argument.value if isinstance(argument, Literal) else None,
                isinstance(argument, Literal),
            )
            for index, argument in enumerate(arguments)
        ]
        return function.build(compiled)


def compile_expression(
    source: str, columns: Collection[str] | None = None, resolve: Resolve | None = None
) -> pl.Expr:
    return Compiler(columns, resolve).compile(parse(source))
