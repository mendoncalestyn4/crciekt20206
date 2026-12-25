"""What was asked for isn't in this career: a player, a team, a match, a competition or a career by that name (an old link, another career's player).

Its own kind of error, never a plain KeyError (25 December): the pages used to take any KeyError for "That team hasn't played in this career", so a fault inside the working
out of a page looked like a wrong address: nothing in Problems, nothing in the log, and no check saw it. A fault inside a page is an error like any other now
(tests/test_absent.py holds the rule for every page)."""


class Absent(LookupError):
    """A name that was asked for and isn't there."""


class NotYet(ValueError):
    """There isn't enough in the career for this part of a page yet; the words are shown in its place. Any other ValueError is a fault, and said and noted as one."""


class BadAsk(ValueError):
    """An address or a button asked for something that can't be; the words are the answer."""
