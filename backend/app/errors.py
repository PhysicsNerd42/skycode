"""Translate Python errors into plain-English explanations for a beginner."""

import re


def explain(err: dict | None) -> dict | None:
    if not err:
        return None
    etype = err.get("type", "")
    msg = err.get("message", "") or ""
    line = err.get("line")
    where = f"on line {line}" if line else ""

    title, text = _lookup(etype, msg)
    return {
        **err,
        "title": title,
        "explanation": text,
        "where": where,
    }


def _lit(text: str) -> str:
    """Show a raw Python message as literal code text (it may contain anything, even data from the web)."""
    text = str(text).replace("`", "'").replace("\n", " ")
    return f"`{text[:300]}`"


def _lookup(etype: str, msg: str) -> tuple[str, str]:
    if etype in ("SyntaxError", "IndentationError", "TabError"):
        return _syntax(etype, msg)

    if etype == "NameError":
        m = re.search(r"name '(\w+)' is not defined", msg)
        name = m.group(1) if m else "that name"
        hint = ""
        s = re.search(r"Did you mean: '(\w+)'", msg)
        if s:
            hint = f" Did you mean **`{s.group(1)}`**?"
        elif name in ("true", "false", "none"):
            hint = f" Python spells it with a capital letter: `{name.capitalize()}`."
        elif name == "math":
            hint = " Add `import math` at the top of your code."
        return (
            "Python doesn't know that name",
            f"You used **`{name}`**, but Python hasn't seen a variable or function with that name yet. "
            "Check the spelling and capitalization (`Temp` and `temp` are different), and make sure "
            f"you created it *before* this line.{hint}",
        )

    if etype == "TypeError":
        if "can only concatenate str" in msg or "unsupported operand type(s) for +: 'int' and 'str'" in msg \
                or "unsupported operand type(s) for +: 'float' and 'str'" in msg:
            return (
                "Mixing text and numbers",
                "You tried to `+` a piece of text and a number together. Python won't guess what you mean. "
                "Either separate them with a comma in `print(...)`, use an f-string like "
                "`f\"Temp: {temp}\"`, or convert the number with `str(temp)`.",
            )
        if "unsupported operand type(s) for ^" in msg:
            return (
                "`^` is not \"to the power of\" in Python",
                "In math class `x^2` means x squared, but in Python `^` is a different operation (bitwise XOR). "
                "For exponents use `**`, like `wind ** 0.16` or `x ** 2`.",
            )
        if "missing" in msg and "required positional argument" in msg:
            return (
                "A function needs more inputs",
                f"A function was called without all the values it needs. ({_lit(msg)}) "
                "Look at its `def` line to see how many parameters it expects.",
            )
        if "takes" in msg and "positional argument" in msg:
            return (
                "Too many inputs for a function",
                f"A function got more values than its `def` line has parameters. ({_lit(msg)})",
            )
        if "object is not callable" in msg:
            return (
                "Something isn't a function",
                "You put `( )` after something that isn't a function. A common cause: you used a variable "
                "name that is the same as a function name (like naming a variable `round` or `print`).",
            )
        return ("Wrong type of value", f"An operation got a kind of value it can't work with: {_lit(msg)}")

    if etype == "ZeroDivisionError":
        return ("Division by zero", "Somewhere a number was divided by 0, which has no answer. Check your denominator.")

    if etype == "ValueError":
        if "math domain error" in msg:
            return (
                "Math domain error",
                "A math function got an input outside its domain, like `math.log(0)`, `math.log(-5)`, or "
                "`math.sqrt(-1)`. Check the value going in. (Is a humidity of 0 sneaking in?)",
            )
        return ("Bad value", f"A function got a value of the right type but it doesn't make sense: {_lit(msg)}")

    if etype == "AttributeError":
        return ("That doesn't have that ability", f"{_lit(msg)}. Check the spelling after the dot.")

    if etype in ("ModuleNotFoundError", "ImportError"):
        return (
            "Module not found",
            f"{_lit(msg)}. Check the spelling. Available extras include `math`, `numpy`, `pandas`, "
            "`matplotlib`, `requests`, and `metpy`.",
        )

    if etype == "EOFError":
        return (
            "input() isn't supported here",
            "SkyCode can't type answers into your program while it runs. Put the value in a variable instead, "
            "like `temp_f = 72`.",
        )

    if etype == "IndexError":
        return ("Index out of range", f"You asked for a position in a list that doesn't exist. ({_lit(msg)})")

    if etype == "KeyError":
        return ("Key not found", f"That key isn't in the dictionary: {_lit(msg)}. Check spelling and capitalization.")

    if etype == "Timeout":
        return (
            "Your code took too long",
            msg + " This usually means a loop that never ends. Check that your loop's condition eventually becomes False.",
        )

    if etype == "ResourceLimit":
        return ("Out of resources", msg)

    if etype == "RunnerUnavailable":
        return ("Code runner is offline", "The part of SkyCode that runs Python isn't responding. Ask whoever runs this SkyCode server to check it.")

    if etype == "OSError" and "Read-only file system" in msg:
        return (
            "Can't save files here",
            "For safety, code in SkyCode can't write files to disk. Keep your data in variables instead.",
        )

    return (etype or "Error", msg)


def _syntax(etype: str, msg: str) -> tuple[str, str]:
    if etype == "IndentationError" or "indent" in msg:
        if "expected an indented block" in msg:
            return (
                "Missing indentation",
                "After a line that ends in `:` (like `def ...:`), the next lines must be indented. "
                "Tap **Tab** (or add 4 spaces) at the start of those lines.",
            )
        if "unexpected indent" in msg:
            return (
                "Unexpected indentation",
                "This line has spaces at the start but it shouldn't. In Python, indentation means "
                "\"this line belongs inside the block above.\" Remove the extra spaces.",
            )
        return (
            "Indentation doesn't line up",
            "The lines in a block must all be indented by the same amount. Use 4 spaces per level.",
        )
    if "unterminated string" in msg or "EOL while scanning" in msg:
        return (
            "Missing a closing quote",
            "A piece of text starts with a quote mark but never ends. Every `\"` needs a partner `\"`.",
        )
    if "was never closed" in msg or "unexpected EOF" in msg:
        return (
            "Something was opened but never closed",
            "A `(`, `[`, or `{` is missing its partner. Count your parentheses. Each `(` needs a `)`.",
        )
    if "unmatched" in msg:
        return ("Extra closing bracket", "There's a `)`, `]`, or `}` without a matching opening one.")
    if "expected ':'" in msg:
        return ("Missing a colon", "Lines that start a block, like `def ...`, `if ...`, or `for ...`, must end with `:`.")
    if "invalid syntax. Perhaps you forgot a comma" in msg:
        return ("Missing a comma?", "Python found two things side by side with nothing between them. Did you forget a comma or a `+`?")
    if "invalid decimal literal" in msg:
        return (
            "Names can't start with a number",
            "Variable names can contain numbers, but can't *start* with one. Try `reading_2` instead of `2nd_reading`.",
        )
    if "cannot assign to" in msg:
        return (
            "Can't store a value there",
            "The left side of `=` must be a plain variable name. Remember: `=` means \"store into\", not \"equals\". "
            "Names can't have spaces or dashes (use `_`).",
        )
    if "'(' was never closed" in msg:
        return ("Missing `)`", "A `(` was opened but never closed.")
    return (
        "Python couldn't read this line",
        f"Python's message: {_lit(msg)}. Look closely at quotes, parentheses, colons, and spelling on this line.",
    )
