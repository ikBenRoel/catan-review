"""A fixed move order for the Python engine, used only as the reference for Rust.

Catanatron lists some moves by walking a set. For sets holding strings or
colors that order differs between Python processes, and the value bot takes the
first of equally good moves. ``apply()`` sorts those lists, so that Rust and
Python can be compared move by move. Which of two equal moves comes first changes
win chances a lot, so neither the review nor the Rust playouts use this order
(see rust/src/pyorder.rs).

The order, which the Rust engine must follow:
  - road edges: by (lowest node, highest node)
  - bank trades: by (given, received), resources in RESOURCES order
  - Year of Plenty: by the cards taken, in RESOURCES order
  - robber: tiles in map order, victims in seating order
"""

from catanatron.models import actions as A
from catanatron.models.board import Board
from catanatron.models.enums import RESOURCES

_done = False


def _cards(values):
    return tuple(RESOURCES.index(v) if v is not None else -1 for v in values)


def apply():
    global _done
    if _done:
        return
    _done = True

    edges = Board.buildable_edges
    plenty = A.year_of_plenty_possibilities
    maritime = A.maritime_trade_possibilities
    robber = A._robber_possibilities_without_friendly_robber

    def buildable_edges(self, color):
        return sorted(edges(self, color))

    def year_of_plenty(color, freqdeck):
        return sorted(plenty(color, freqdeck), key=lambda a: _cards(a.value))

    def maritime_trades(state, color):
        return sorted(maritime(state, color), key=lambda a: _cards(a.value))

    def robber_moves(state, color):
        tiles = list(state.board.map.land_tiles)
        return sorted(
            robber(state, color),
            key=lambda a: (
                tiles.index(a.value[0]),
                -1 if a.value[1] is None else state.color_to_index[a.value[1]],
            ),
        )

    Board.buildable_edges = buildable_edges
    A.year_of_plenty_possibilities = year_of_plenty
    A.maritime_trade_possibilities = maritime_trades
    A._robber_possibilities_without_friendly_robber = robber_moves
